"""Estimates added in the 28 November 2026 restructuring of Sections 4.4 and 5.

Section 4.4  Other governments' senior representation at the focal meeting.
Section 5    Later citations of resolutions adopted under senior chairs (corollary).

Sections 4.1-4.3 reuse the archived estimates reproduced by code/replicate_from_csv.py.
No model here absorbs the format of the meeting or of the adopting sitting: the Council
format is classified by who speaks, and a senior chair changes who speaks, so a format
effect would absorb part of the mechanism under study.

Run from revised_manuscript2:  python -B code/estimate_sections45.py
Inputs: data/ (release CSVs, with the 27 November speaker update applied) and
analysis2/data/part3 is not needed. Outputs go to results/.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pyhdfe
from scipy.stats import t
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "results"
estimates = []


def model(label, data, outcome, exposure, effects, cluster, controls=(), terms=None, contrast=None):
    """OLS after alternating projections; cluster-robust sandwich with t(G-1) intervals."""
    cols = list(dict.fromkeys([outcome, exposure, *effects, cluster, *controls]))
    d = data[cols].dropna()
    fe = np.column_stack([pd.factorize(d[v])[0] for v in effects])
    z = d[[outcome, exposure, *controls]].to_numpy(float)
    algo = pyhdfe.create(fe, drop_singletons=False, compute_degrees=False)
    z = algo.residualize(z)
    y, x = z[:, 0], z[:, 1:]
    variables = [exposure, *controls]
    active = np.linalg.norm(x, axis=0) > 1e-7
    variables = [s for s, keep in zip(variables, active) if keep]
    x = x[:, active]
    assert np.linalg.matrix_rank(x) == x.shape[1], (label, variables)
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    groups, unique = pd.factorize(d[cluster])
    scores = np.zeros((len(unique), x.shape[1]))
    np.add.at(scores, groups, x * (y - x @ beta)[:, None])
    bread = np.linalg.inv(x.T @ x)
    cov = bread @ (scores.T @ scores) @ bread * len(unique) / (len(unique) - 1)
    contrasts = {s: {s: 1} for s in (terms or [exposure])}
    contrasts.update(contrast or {})
    treated = int(d[exposure].gt(0).sum())
    for term, weights in contrasts.items():
        assert set(weights).issubset(variables), (label, weights, variables)
        w = np.array([weights.get(v, 0) for v in variables])
        b = w @ beta
        se = np.sqrt(w @ cov @ w)
        half = t.ppf(.975, len(unique) - 1) * se
        estimates.append(dict(model=label, outcome=outcome, term=term, estimate=b, lo=b - half, hi=b + half,
                              se=se, p=2 * t.sf(abs(b / se), len(unique) - 1), n=len(d), treated=treated,
                              clusters=len(unique), cluster=cluster, effects="+".join(effects)))


def norm_topic(series):
    return series.fillna("").str.lower().str.replace(r"[^a-z0-9]+", " ", regex=True).str.strip()


# ---------------------------------------------------------------- Section 4.4
def participation(f):
    """Senior officeholders of other states and nonmember speakers at the focal meeting."""
    records = pd.read_csv(DATA / "appendix/meeting_records.csv.gz", usecols=["record_id", "meeting_num"])
    dele = pd.read_csv(DATA / "appendix/delegation_attendance.csv.gz",
                       usecols=["record_id", "country", "any_gov", "council_member", "substantive", "non_member_state"],
                       dtype={"country": str}, low_memory=False)
    dele = dele.merge(records, on="record_id", how="inner", validate="many_to_one")
    dele = dele[dele.meeting_num.isin(f.meeting_num)]
    # States only (non_member_state is blank for organizations); all sittings of the numbered meeting.
    dele = dele[dele.non_member_state.notna()]
    per = dele.groupby(["meeting_num", "country"], as_index=False).agg(
        senior=("any_gov", "max"), member=("council_member", "max"))
    per = per.merge(f[["meeting_num", "pc"]], on="meeting_num", validate="many_to_one")
    other = per[per.country.ne(per.pc) & per.senior.eq(1)]
    counts = pd.DataFrame({
        "other_senior": other.groupby("meeting_num").size(),
        "other_senior_member": other.groupby("meeting_num").member.sum(),
        "nonmember_states": per[per.member.eq(0)].groupby("meeting_num").size(),
    }).reindex(f.meeting_num).fillna(0)
    g = f.merge(counts, left_on="meeting_num", right_index=True, how="left", validate="one_to_one").copy()
    g["other_senior_nonmember"] = g.other_senior - g.other_senior_member
    # Cross-check against the meeting file: countries with a senior record, presiding state included.
    total = per[per.senior.eq(1)].groupby("meeting_num").size().reindex(g.meeting_num, fill_value=0).to_numpy()
    agree = (total == g.n_gov_countries.to_numpy()).mean()
    print(f"senior-state counts agree with meetings.csv n_gov_countries for {agree:.1%} of meetings")
    g["any_other_senior"] = g.other_senior.gt(0).astype(int)
    g["log_other_senior"] = np.log1p(g.other_senior)
    g["log_nonmember_states"] = np.log1p(g.nonmember_states)
    print("nonmember states equal to released n_nonmember for", f"{(g.nonmember_states == g.n_nonmember).mean():.1%}",
          "of meetings (the released count does not always combine resumed sittings)")
    outcomes = ["other_senior", "other_senior_member", "other_senior_nonmember", "any_other_senior",
                "log_other_senior", "nonmember_states", "log_nonmember_states"]
    for effects, tag in [(["pcmon"], "participation_month"), (["pcmon", "agenda_adjusted"], "participation_agenda")]:
        for y in outcomes:
            model(tag, g, y, "gov_presided", effects, "pc")
    # Is the senior-chair difference larger where the Council adopts at the meeting?
    g["gov_product"] = g.gov_presided * g.product_here
    g["gov_noproduct"] = g.gov_presided * (1 - g.product_here)
    for y in ["other_senior", "nonmember_states"]:
        model("participation_by_adoption", g, y, "gov_product", ["pcmon", "agenda_adjusted"], "pc",
              ["gov_noproduct", "product_here"], ["gov_product", "gov_noproduct"],
              {"product_minus_none": {"gov_product": 1, "gov_noproduct": -1}})
    # Council members only: does a nonpresiding member send a senior officeholder when the chair is senior?
    panel = pd.read_csv(DATA / "member_attendance.csv.gz", usecols=["record_id", "country", "gov", "year", "presiding"],
                        dtype={"country": str}, low_memory=False)
    panel = panel.merge(records, on="record_id", validate="many_to_one")
    floor = panel[panel.meeting_num.isin(f.meeting_num)].groupby(["meeting_num", "country"], as_index=False).agg(
        senior=("gov", "max"), year=("year", "min"))
    floor = floor.merge(f[["meeting_num", "pc", "pcmon", "agenda_adjusted", "gov_presided"]], on="meeting_num",
                        validate="many_to_one")
    floor = floor[floor.country.ne(floor.pc)].copy()
    floor["cy"] = floor.country + "_" + floor.year.astype(str)
    floor["senior"] = floor.senior.astype(float)
    model("member_floor_month", floor, "senior", "gov_presided", ["cy", "pcmon"], "meeting_num")
    model("member_floor", floor, "senior", "gov_presided", ["cy", "pcmon", "agenda_adjusted"], "meeting_num")
    model("member_floor_country", floor, "senior", "gov_presided", ["cy", "pcmon", "agenda_adjusted"], "country")
    summary = g.groupby("gov_presided")[["other_senior", "other_senior_member", "other_senior_nonmember",
                                         "any_other_senior", "nonmember_states"]].agg(["size", "mean", "median"])
    summary.to_csv(OUT / "participation_counts.csv")
    floor.groupby("gov_presided").senior.agg(["size", "sum", "mean"]).to_csv(OUT / "member_floor_counts.csv")
    g[["meeting_num", "pc", "gov_presided", "product_here", "other_senior", "other_senior_member",
       "other_senior_nonmember", "nonmember_states", "n_nonmember"]].to_csv(OUT / "participation_meetings.csv", index=False)


# ---------------------------------------------------------------- Section 5
def reporting_clause(raw):
    """Numbered operative paragraph that asks for a report, briefing or update (revised_manuscript2 rule)."""
    paras = re.split(r"(?:^|\n)\s*\d{1,3}\s*\.\s+", raw)
    if len(paras) < 2:
        return None, ""
    for para in paras[1:]:
        flat = " ".join(para.split())
        clause = re.split(r";|\.(?:\s|$)", flat)[0]
        if (re.match(r"(?:(?:further|also|again) )?(?:requests|calls upon|invites|urges|directs|instructs)\b", clause, re.I)
                and re.search(r"\bto\s+(?:(?:also|regularly|periodically|promptly|further)\s+)?(?:report|brief|update)\b"
                              r"|\b(?:submit|provide|present|transmit|deliver|prepare|issue)\b[^;.]{0,85}"
                              r"\b(?:report(?:s)?|briefing(?:s)?|update(?:s)?)\b"
                              r"|\b(?:include|incorporate)\b[^;.]{0,80}\b(?:report(?:ing|s)?|briefing(?:s)?)\b",
                              clause, re.I)
                and re.search(r"\b(?:Secretary.General|Committee|Panel|Group of Experts|mission|Member States)\b", clause, re.I)):
            return 1, clause
    return 0, ""


LADDER = {"L0": ["one"], "L1": ["year"], "L2": ["pc", "year"], "L3": ["pc", "year", "key"]}


def citations(docs):
    r = docs.loc[docs.kind.eq("RES") & docs.avail1y.eq(1) & docs.adopted_gov.notna()].copy()
    r["key"] = norm_topic(r.topic)
    r["year"] = r.analysis_date.dt.year
    r["pc"] = r.pres_ccode.astype(int).astype(str)
    r["one"] = 1
    r["log_others"] = np.log1p(r.cite_countries1y)
    r["log_others3"] = np.log1p(r.cite_countries3y)
    r["log_nonown3"] = np.log1p(r.cite3y - r.cite_pc3y)
    r["log_own"] = np.log1p(r.cite_pc1y)
    r["log_own3"] = np.log1p(r.cite_pc3y)
    r["any_other"] = r.cite_countries1y.gt(0).astype(int)
    three = r[r.avail3y.eq(1)]
    for step, effects in LADDER.items():
        for y, sample in [("log_others", r), ("log_others3", three), ("log_nonown3", three),
                          ("log_own", r), ("log_own3", three), ("any_other", r)]:
            model("cite_" + step, sample, y, "adopted_gov", effects, "pc")
            model("cite_linked_" + step, sample, y, "linked_gov", effects, "pc")
    # Counts on the original scale in the narrowest comparison.
    for y, sample in [("cite_countries1y", r), ("cite_countries3y", three), ("cite_pc1y", r)]:
        model("cite_count_L3", sample, y, "adopted_gov", LADDER["L3"], "pc")
    # Agenda clustering for the narrowest comparison.
    for y, sample in [("log_others", r), ("log_others3", three), ("log_nonown3", three), ("log_own", r)]:
        model("cite_L3_agenda_cluster", sample, y, "adopted_gov", LADDER["L3"], "key")
    # Setting of adoption: who is in the room when the resolution is adopted (outcome, not a control).
    sitting = pd.read_csv(DATA / "appendix/meeting_records.csv.gz", usecols=["record_id", "n_nonmember", "format"])
    sitting = sitting.set_index("record_id")
    r["sitting_format"] = r.record_id.map(sitting.format)
    r["participatory"] = r.sitting_format.isin(["briefing", "debate", "open_debate", "party_debate"]).astype(int)
    r["sitting_nonmember"] = np.log1p(r.record_id.map(sitting.n_nonmember))
    for y in ["participatory", "sitting_nonmember"]:
        model("adoption_setting", r, y, "adopted_gov", LADDER["L3"], "pc")
    # Reporting directives in operative paragraphs.
    texts = pd.read_csv(DATA / "text/resolutions.csv.gz").set_index("res_no").text
    flags = [reporting_clause(texts.loc[n]) for n in r.res_no]
    r[["report_flag", "matched_clause"]] = pd.DataFrame(flags, index=r.index)
    both = r.dropna(subset="report_flag").copy()
    both["report_flag"] = both.report_flag.astype(int)
    both["gov_report"] = both.adopted_gov * both.report_flag
    both["gov_noreport"] = both.adopted_gov * (1 - both.report_flag)
    for y in ["log_others", "log_others3"]:
        sample = both if y == "log_others" else both[both.avail3y.eq(1)]
        model("report_split", sample, y, "gov_report", LADDER["L3"], "pc", ["gov_noreport", "report_flag"],
              ["gov_report", "gov_noreport"], {"report_minus_none": {"gov_report": 1, "gov_noreport": -1}})
    r.groupby("adopted_gov").agg(n=("symbol", "size"), others1y=("cite_countries1y", "mean"),
                                 others3y=("cite_countries3y", "mean"), any_other=("any_other", "mean"),
                                 own1y=("cite_pc1y", "mean"), avail3y=("avail3y", "sum"),
                                 participatory=("participatory", "mean")).to_csv(OUT / "citation_counts.csv")
    three.assign(nonown3=three.cite3y - three.cite_pc3y).groupby("adopted_gov").agg(
        n=("symbol", "size"), others3y=("cite_countries3y", "mean"), nonown3=("nonown3", "mean"),
        own3y=("cite_pc3y", "mean")).to_csv(OUT / "citation_counts_3y.csv")
    r.groupby("linked_gov").size().to_csv(OUT / "citation_linked_counts.csv")
    both.groupby(["adopted_gov", "report_flag"]).agg(n=("symbol", "size"), others1y=("cite_countries1y", "mean")).to_csv(
        OUT / "citation_report_counts.csv")
    top = r[r.adopted_gov.eq(1)].groupby("key").size().sort_values(ascending=False).head(10)
    top.to_csv(OUT / "citation_senior_agendas.csv")
    r[["res_no", "symbol", "analysis_date", "pc", "key", "adopted_gov", "linked_gov", "sitting_format",
       "report_flag", "matched_clause", "cite_countries1y", "cite_countries3y", "cite_pc1y", "avail3y"]].to_csv(
        OUT / "resolution_followup.csv", index=False)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with threadpool_limits(limits=1):
        f = pd.read_csv(DATA / "meetings.csv", parse_dates=["date"], dtype={"pc": str})
        docs = pd.read_csv(DATA / "adoptions.csv", parse_dates=["analysis_date"])
        assert f.meeting_num.is_unique and len(f) == 3497 and f.gov_presided.sum() == 434
        assert docs.loc[docs.kind.eq("RES"), "res_no"].is_unique
        for fn, arg in [(participation, f), (citations, docs)]:
            print(fn.__name__, flush=True)
            fn(arg)
    est = pd.DataFrame(estimates)
    est.to_csv(OUT / "estimates.csv", index=False)
    print(len(est), "estimates ->", (OUT / "estimates.csv").relative_to(ROOT).as_posix())
