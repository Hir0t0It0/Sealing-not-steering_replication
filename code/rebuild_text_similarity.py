"""Rebuild the article's cosine similarities from the archived English text."""
import argparse
import gc
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer

from chair_classification.chair_roles import chair_role_combined
from chair_classification.speech_segments import national_statement


ROOT = Path(__file__).resolve().parents[1]
QUARTERS = list(range(-8, 0)) + list(range(1, 9))


def read_interventions(data, columns):
    return pd.read_csv(data / "text/interventions.csv.gz", usecols=columns,
                       dtype=str, keep_default_na=False)


def related_counts(matrix, focal_days, comparison_days):
    counts = np.empty((len(focal_days), len(QUARTERS)), dtype=int)
    for i, day in enumerate(focal_days):
        lag = comparison_days - day
        quarters = np.sign(lag) * np.ceil(np.abs(lag) / 91.3125)
        hits = quarters[matrix[i] >= .15]
        counts[i] = [(hits == q).sum() for q in QUARTERS]
    return counts


def trends(counts):
    q = np.log1p(counts)
    return q[:, 7] - q[:, :7].mean(axis=1), q[:, 8:].mean(axis=1) - q[:, 7]


def meeting_similarity(data, out):
    raw = read_interventions(data, ["meeting_num", "speech", "president", "procedural", "cow_ccode", "cow_state",
                                    "gov", "rep", "affiliation_std", "non_member_state", "un_official", "un_org"])
    raw["meeting_num"] = raw.meeting_num.astype(int)
    state = raw.cow_state.eq("1") | raw.rep.eq("1") | raw.gov.eq("1") | raw.non_member_state.isin(["0", "1"])
    country = raw.cow_ccode.where(~raw.cow_ccode.isin(["", "NULL"]), raw.affiliation_std.replace(
        {"Ukrainian SSR": "Ukrainian Soviet Socialist Republic"}))
    is_delegate = state & ~country.isin(["", "NULL"]) & raw.un_official.ne("1") & raw.un_org.ne("1")
    delegates = raw.loc[is_delegate, ["meeting_num"]].assign(country=country[is_delegate]).drop_duplicates()
    raw = raw.loc[raw.procedural.eq("False"), ["meeting_num", "speech", "president"]]
    full = raw.groupby("meeting_num").speech.agg(" ".join)
    f = pd.read_csv(data / "meetings.csv", usecols=["meeting_num", "avail24", "elected_term_year", "pc"],
                    dtype={"pc": str}).set_index("meeting_num")
    masked = raw.loc[raw.president.eq("False") & raw.meeting_num.isin(f.index[f.avail24.eq(1)])]
    masked = masked.groupby("meeting_num").speech.agg(" ".join)
    del raw
    model = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=3, max_df=.5,
                            sublinear_tf=True, max_features=200_000, token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]+\b")
    ids = full.index
    print(f"Fitting meeting TF-IDF on {len(ids):,} documents", flush=True)
    corpus = model.fit_transform(full)
    del full
    no_chair = model.transform(masked)
    usable = no_chair.getnnz(axis=1) > 0
    mask_ids = masked.index[usable]
    del masked, model
    gc.collect()
    records = pd.read_csv(data / "appendix/meeting_records.csv.gz",
                          usecols=["meeting_num", "record_id", "resumption", "date"], parse_dates=["date"])
    first = records.sort_values(["meeting_num", "resumption", "date", "record_id"]).drop_duplicates("meeting_num")
    days = first.set_index("meeting_num").date.loc[ids].to_numpy(dtype="datetime64[D]").astype(int)
    positions = ids.get_indexer(f.index)
    if (positions < 0).any():
        raise ValueError("A focal meeting has no text in the comparison corpus")
    transpose = corpus.T.tocsr()
    matrix = np.empty((len(ids), len(ids)), dtype=np.float32)
    for start in range(0, len(ids), 48):
        block = slice(start, start + 48)
        matrix[block] = (corpus[block] @ transpose).toarray()
    np.fill_diagonal(matrix, 0)
    np.savez_compressed(out / "meeting_cosines.npz", meeting_num=ids.to_numpy(), sim=matrix)
    counts = related_counts(matrix[positions], days[positions], days)
    quarters = pd.DataFrame(counts, index=f.index, columns=pd.Index(QUARTERS, name="rel_q"))
    quarters.stack().rename("related_meetings").to_csv(out / "meeting_quarters.csv")
    result = pd.DataFrame(index=f.index)
    result["rise"], result["post_peak"] = trends(counts)

    spoke = {c: ids.isin(g.meeting_num) for c, g in delegates.groupby("country")}
    for i, (number, row) in enumerate(f.iterrows()):
        pos = positions[i]
        lag = days - days[pos]
        for threshold, suffix in [(.15, ""), (.20, "_strict")]:
            hits = matrix[pos] >= threshold
            for sign, side in [(-1, "pre"), (1, "post")]:
                distance = sign * lag
                for months, window in [(12, 365), (24, 730)]:
                    selected = hits & (distance > 0) & (distance <= window)
                    result.loc[number, f"n_{side}{months}{suffix}"] = selected.sum()
                    if threshold == .15 and months == 12 and pd.notna(row.elected_term_year):
                        column = "own_before" if side == "pre" else "own_after"
                        result.loc[number, column] = (selected & spoke[row.pc]).sum()
                result.loc[number, f"routine_{side}{suffix}"] = all(
                    (hits & (distance > 365 * k) & (distance <= 365 * (k + 1))).any() for k in range(3))
    no_chair = no_chair[usable]
    masked_positions = ids.get_indexer(mask_ids)
    masked_counts = []
    for start in range(0, len(mask_ids), 48):
        block = slice(start, start + 48)
        anchor_days = days[masked_positions[block]]
        # Only lags of 1–730 days can enter the eight quarters on either side.
        near = (days >= anchor_days.min() - 730) & (days <= anchor_days.max() + 730)
        sims = (no_chair[block] @ corpus[near].T).toarray().astype(np.float32)
        masked_counts.append(related_counts(sims, anchor_days, days[near]))
    rise, post = trends(np.vstack(masked_counts))
    result.loc[mask_ids, "no_chair_rise"] = rise
    result.loc[mask_ids, "no_chair_post"] = post
    for c in ["routine_pre", "routine_post", "routine_pre_strict", "routine_post_strict"]:
        result[c] = result[c].astype(int)
    result.to_csv(out / "meeting_text_measures.csv")


def national_interventions(data):
    raw = read_interventions(data, None)
    rows = []
    for s in raw.itertuples(index=False):
        if int(s.year) < 1990 or s.cow_ccode in ("", "NULL") or "1" in (s.un_official, s.un_org):
            continue
        chair = s.president == "True"
        if chair:
            body, _ = national_statement(s.speech, topic=s.topic)
            if len(body.split()) < 50:
                continue
            role = chair_role_combined(s.speech, s.gov, s.rep, s.speaker_name, s.position, s.meeting_num)[0]
            if role not in ("minister", "diplomat"):
                continue
            gov, member = int(role == "minister"), 1
        else:
            if s.procedural == "True" or s.speaker_resolution != "single" or (s.gov, s.rep) not in {("1","0"), ("0","1")}:
                continue
            body = s.speech
            if len(body.split()) < 50:
                continue
            gov, member = int(s.gov), int("1" in (s.elected_member, s.permanent_member))
        rows.append((s.speech_id, s.record_id, int(s.meeting_num), s.cow_ccode, chair, gov, member, float(s.order or 0), body))
    return pd.DataFrame(rows, columns=["speech_id", "record_id", "meeting_num", "country", "chair", "gov",
                                       "member", "order", "text"])


def resolution_targets(data, resolution_numbers):
    docs = pd.read_csv(data / "adoptions.csv", usecols=["kind", "meeting_num", "record_id", "res_no"])
    docs = docs.loc[docs.kind.eq("RES") & docs.meeting_num.notna(), ["record_id", "res_no"]]
    docs = docs.assign(adopt=1, days_before=0)
    prior = pd.read_csv(data / "text/prior_resolution_links.csv.gz")
    prior = prior.loc[prior["use"].eq(1) & prior.days_before.between(0, 180)].assign(adopt=0)
    links = pd.concat([docs, prior]).sort_values(["record_id", "adopt", "days_before", "res_no"],
                                                ascending=[True, False, True, True]).drop_duplicates("record_id")
    links = links.loc[links.res_no.isin(resolution_numbers), ["record_id", "res_no", "adopt", "days_before"]]
    links["res_no"] = links.res_no.astype(int)
    return links.set_index("record_id")


def peer_scores(x, records, nonchair, tolerance):
    codes, groups = pd.factorize(records)
    weights = nonchair.astype(float)
    sums = sparse.csr_matrix((weights, (codes, np.arange(len(codes)))), shape=(len(groups), len(codes))) @ x
    scores = np.full(len(codes), np.nan)
    for start in range(0, len(codes), 128):
        block = slice(start, start + 128)
        own = x[block]
        peers = sums[codes[block]] - sparse.diags(weights[block]) @ own
        norm = np.sqrt(peers.multiply(peers).sum(axis=1).A1)
        np.divide(own.multiply(peers).sum(axis=1).A1, norm, out=scores[block], where=norm > tolerance)
    return scores


def speech_similarity(data, out):
    statements = national_interventions(data)
    base = statements.loc[~statements.chair]
    print(f"Fitting speech TF-IDF on {len(base):,} non-chair statements", flush=True)
    model = TfidfVectorizer(stop_words="english", min_df=20, max_df=.5, max_features=30000,
                            sublinear_tf=True, token_pattern=r"(?u)\b[A-Za-z][A-Za-z-]{2,}\b")
    x = model.fit_transform(base.text).tocsr()
    scores = peer_scores(x, base.record_id, np.ones(len(base)), 0)
    alone = base.groupby("record_id").speech_id.transform("size").eq(1)
    scores[alone] = np.nan
    base[["speech_id"]].assign(sim_meeting_tfidf=scores).to_csv(out / "speech_peers.csv.gz", index=False)
    del x, base
    resolutions = pd.read_csv(data / "text/resolutions.csv.gz").set_index("res_no")
    links = resolution_targets(data, resolutions.index)
    sample = statements.loc[statements.record_id.isin(links.index)].join(links, on="record_id")
    x = model.transform(sample.pop("text")).tocsr()
    body = resolutions.text.str.replace(r"\s+", " ", regex=True).map(
        lambda s: s[s.index("The Security Council"):] if "The Security Council" in s else s)
    vectors = model.transform(body)
    indices = resolutions.index.get_indexer(sample.res_no)
    sample["resolution_similarity"] = x.multiply(vectors[indices]).sum(axis=1).A1
    sample["peer_similarity"] = peer_scores(x, sample.record_id, (~sample.chair).to_numpy(), 1e-10)
    sample.to_csv(out / "speech_resolution.csv.gz", index=False)


def verify(data, out, stage):
    def compare(actual, expected, keys, columns):
        a, b = (t.set_index(keys).sort_index() for t in (actual, expected))
        pd.testing.assert_index_equal(a.index, b.index, exact=False)
        if not a.index.is_unique:
            raise ValueError(f"Duplicate keys in {keys}")
        np.testing.assert_allclose(a[columns].to_numpy(float), b[columns].to_numpy(float), atol=1e-10, rtol=0,
                                   equal_nan=True)
        print(f"Verified {len(a):,} rows on {', '.join(keys)}", flush=True)

    if stage == "meetings":
        measured = pd.read_csv(out / "meeting_text_measures.csv")
        compare(measured, pd.read_csv(data / "meetings.csv"), ["meeting_num"], measured.columns.drop("meeting_num"))
        compare(pd.read_csv(out / "meeting_quarters.csv"), pd.read_csv(data / "meeting_quarters.csv"),
                ["meeting_num", "rel_q"], ["related_meetings"])
    if stage == "speeches":
        modern = pd.read_csv(data / "appendix/speeches.csv.gz", usecols=["speech_id", "year", "sim_meeting_tfidf"])
        compare(pd.read_csv(out / "speech_peers.csv.gz"), modern[modern.year.ge(1990)],
                ["speech_id"], ["sim_meeting_tfidf"])
        actual = pd.read_csv(out / "speech_resolution.csv.gz")
        expected = pd.read_csv(data / "appendix/speech_resolution.csv.gz")
        keys = ["record_id", "meeting_num", "country", "chair", "gov", "member", "order", "res_no", "adopt", "days_before"]
        if "speech_id" in expected:
            keys.insert(0, "speech_id")
        compare(actual, expected, keys, ["resolution_similarity", "peer_similarity"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "text_results")
    parser.add_argument("--stage", choices=["all", "meetings", "speeches"], default="all")
    parser.add_argument("--no-check", action="store_true", help="Compute without reading the released reference values")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, fit in [("meetings", meeting_similarity), ("speeches", speech_similarity)]:
        if args.stage in ("all", name):
            with TemporaryDirectory(dir=args.output) as temp:
                folder = Path(temp)
                fit(args.data, folder)
                if not args.no_check:
                    verify(args.data, folder, name)
                for file in folder.iterdir():
                    file.replace(args.output / file.name)
