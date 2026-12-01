"""Rebuild the related-meeting measures of Section 4.1 from the released English text.

Fits the TF-IDF representation on all 4,907 meetings with substantive text, computes the cosine matrix, counts
related meetings (cosine >= 0.15) in the eight quarters before and after each focal meeting, the 12- and 24-month
counts at the 0.15 and 0.20 thresholds, and the counts with the chair's substantive interventions removed
(Appendix D.3). Unless --no-check is given, the results are checked against data/meetings.csv and
data/meeting_quarters.csv. Use the output with:  python code/replicate_from_csv.py --text-results text_results
Run from the package root:  python code/rebuild_text_similarity.py   (requires scikit-learn)
"""
import argparse
import gc
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer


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
    raw = read_interventions(data, ["meeting_num", "speech", "president", "procedural"])
    raw["meeting_num"] = raw.meeting_num.astype(int)
    raw = raw.loc[raw.procedural.eq("False"), ["meeting_num", "speech", "president"]]
    full = raw.groupby("meeting_num").speech.agg(" ".join)
    f = pd.read_csv(data / "meetings.csv", usecols=["meeting_num", "avail24"]).set_index("meeting_num")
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

    for i, number in enumerate(f.index):
        pos = positions[i]
        lag = days - days[pos]
        for threshold, suffix in [(.15, ""), (.20, "_strict")]:
            hits = matrix[pos] >= threshold
            for sign, side in [(-1, "pre"), (1, "post")]:
                distance = sign * lag
                for months, window in [(12, 365), (24, 730)]:
                    selected = hits & (distance > 0) & (distance <= window)
                    result.loc[number, f"n_{side}{months}{suffix}"] = selected.sum()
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


def verify(data, out):
    def compare(actual, expected, keys, columns):
        a, b = (t.set_index(keys).sort_index() for t in (actual, expected))
        pd.testing.assert_index_equal(a.index, b.index, exact=False)
        if not a.index.is_unique:
            raise ValueError(f"Duplicate keys in {keys}")
        np.testing.assert_allclose(a[columns].to_numpy(float), b[columns].to_numpy(float), atol=1e-10, rtol=0,
                                   equal_nan=True)
        print(f"Verified {len(a):,} rows on {', '.join(keys)}", flush=True)

    measured = pd.read_csv(out / "meeting_text_measures.csv")
    compare(measured, pd.read_csv(data / "meetings.csv"), ["meeting_num"], measured.columns.drop("meeting_num"))
    compare(pd.read_csv(out / "meeting_quarters.csv"), pd.read_csv(data / "meeting_quarters.csv"),
            ["meeting_num", "rel_q"], ["related_meetings"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "text_results")
    parser.add_argument("--no-check", action="store_true", help="Compute without reading the released reference values")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as temp:
        folder = Path(temp)
        meeting_similarity(args.data, folder)
        if not args.no_check:
            verify(args.data, folder)
        for file in folder.iterdir():
            file.replace(args.output / file.name)
