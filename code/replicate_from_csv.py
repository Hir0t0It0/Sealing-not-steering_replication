"""Estimate Sections 3.1 and 4.1-4.3 of the article and Appendices B.1 and C-E from the data in data/.

Run from the package root:  python code/replicate_from_csv.py
Requires numpy, pandas, scipy, statsmodels, linearmodels and threadpoolctl. The estimators are in
code/estimation.py. Output: one CSV per analysis in replication_results/ (listed in README).
With --text-results DIR, the related-meeting counts rebuilt by code/rebuild_text_similarity.py are used instead of
those in data/.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from linearmodels.iv.absorbing import AbsorbingLS
from threadpoolctl import threadpool_limits

import estimation as E


def attendance(data):
    """Section 3.1 and Appendix B.1 (Table S4): senior intervention by a Council member at a meeting."""
    panel = pd.read_csv(data / "member_attendance.csv.gz", dtype={"country": str}, low_memory=False)
    terms = """presiding party ga_debate ga_pre thematic cat_africa cat_mideast cat_europe
        cat_asia cat_americas decision vote non_unanimous failed_draft urgency_cue first_on_topic
        sg_report_item routine_item weekend log_nonmember fmt_open_debate fmt_debate fmt_briefing
        fmt_adoption fmt_party_debate resumption""".split()
    panel = panel.loc[panel.year.ge(1990)].dropna(subset=["gov", *terms])
    x = panel[terms]
    model = AbsorbingLS(panel.gov, x.loc[:, x.std().gt(0)],
                        absorb=panel[["cy"]].astype("category"), drop_absorbed=True)
    clusters = panel[["country", "ym"]].apply(lambda s: pd.factorize(s)[0])
    fit = model.fit(cov_type="clustered", clusters=clusters)
    margin = 1.96 * fit.std_errors
    return pd.DataFrame({"estimate": fit.params, "low": fit.params - margin, "high": fit.params + margin,
                         "n": fit.nobs}).rename_axis("term").reset_index()


def roles(d):
    """Fig. 2 and Appendix D.1 (Table S10): chairing, attending and resident chairs."""
    tests = {"chair-attendee": [1, -1], "chair-no record": [1, 0], "attendee-no record": [0, 1]}
    fe = ["format_theme", "topic"]
    outcomes = ["rise", "post_peak"]
    results = []
    for label, sub in [("all", d), ("no product", d[d.product_here.eq(0)]),
                       ("speech coverage", d[d.speech_coverage])]:
        results.append(E.compare(sub, ["chair", "attendee"], outcomes, tests, fe).assign(sample=label))
    groups = d.assign(member_attendee=d.attendee & d.member_minister,
                      invited_only=d.attendee & ~d.member_minister)
    results.append(E.compare(groups, ["chair", "member_attendee", "invited_only"], ["rise"],
                             {"chair-member": [1, -1, 0], "chair-invited": [1, 0, -1]}, fe).assign(sample="all"))
    verified = d[d.chair | d.confirmed_resident_chair.eq(1)]
    for label, sub in [("all", verified), ("no product", verified[verified.product_here.eq(0)])]:
        results.append(E.compare(sub, ["chair"], outcomes, {"chair-resident": [1]}, fe).assign(sample=label))
    return pd.concat(results, ignore_index=True)


def chair_text(d):
    """Appendix D.3 (Table S12): premeeting rise with the chair's substantive interventions removed."""
    d = d.dropna(subset=["no_chair_rise", "no_chair_post"]).assign(
        original_rise=lambda x: x.rise, original_post=lambda x: x.post_peak,
        rise_difference=lambda x: x.no_chair_rise - x.rise)
    outcomes = ["original_rise", "no_chair_rise", "rise_difference", "original_post", "no_chair_post"]
    rows = []
    for label, sub in [("all", d), ("no product", d[d.product_here.eq(0)])]:
        for xs, contrast in [(["chair", "attendee"], {"chair-attendee": [1, -1]}),
                             (["chair"], {"chair-other": [1]})]:
            rows.append(E.compare(sub, xs, outcomes, contrast, ["format_theme", "topic"]).assign(sample=label))
    return pd.concat(rows, ignore_index=True)


def activity(f):
    """Appendix D.4 (Tables S13-S14): related discussion, formal meeting days and consultation days."""
    d = f[f.product_here.eq(0) & f.paired_agenda.notna()].copy()
    d["agenda"] = d.paired_agenda
    d["formal"] = d.paired_formal_rise
    d["consult"] = d.paired_consultation_rise
    d["similar-formal"] = d.rise - d.formal
    d["formal-consult"] = d.formal - d.consult
    d["similar-consult"] = d.rise - d.consult
    outcomes = ["rise", "formal", "consult", "similar-formal", "formal-consult", "similar-consult"]
    clean = d.date.lt("2020-01-01") | (d.date - pd.Timedelta(days=730)).gt("2021-12-31")
    rows = []
    for label, sub in [("no product", d), ("no pandemic overlap", d[clean])]:
        for cluster in ["pc", "agenda"]:
            rows.append(E.compare(sub, ["gov_presided"], outcomes, {"chair-other": [1]},
                                  ["format_theme", "agenda"], cluster).assign(sample=label))
    return pd.concat(rows, ignore_index=True)


def decision_timing(data, d):
    """Section 4.2 and Appendix E.1 (Table S15): adoption at the meeting and on surrounding dates."""
    docs = pd.read_csv(data / "adoptions.csv", parse_dates=["analysis_date", "library_date"])
    d = d.copy()
    for frame in [d, docs]:
        frame["topic"] = frame.topic.str.replace(r"\s+", " ", regex=True).str.strip()
    rows = []
    for kind, expected in [("RES", d.n_res.gt(0)), ("PRST", d.prst.gt(0))]:
        selected = docs[docs.kind.eq(kind)]
        linked = selected[selected.meeting_num.notna()]
        focal = d.meeting_num.isin(linked.meeting_num)
        if not focal.eq(expected).all():
            raise ValueError(f"Focal meeting flags disagree with linked {kind} documents")
        outcomes = E.timing_series(d, linked, "analysis_date", focal)
        rows.extend(E.timing_contrasts(d, outcomes, kind, "numbered"))
        if kind == "RES":
            library = E.timing_series(d, linked, "library_date", focal)
            rows.extend(E.timing_contrasts(d, library, kind, "library_date"))
        unlinked = E.day_index(selected.loc[selected.meeting_num.isna(), "library_date"])
        safe = np.abs(E.day_index(d.date)[:, None] - unlinked).min(axis=1) > 31
        rows.extend(E.timing_contrasts(d[safe], outcomes[safe], kind, "no_unlinked_date_within_31d"))
    return pd.DataFrame(rows)


def consultations(f):
    """Section 4.2 and Appendix D.4: consultation days before adoption under senior and other chairs."""
    d = f[f.consultation_agenda.notna()].assign(
        consult=lambda x: x.consultation_rise, consult30=lambda x: x.consultation_change_30d,
        agenda_key=lambda x: x.consultation_agenda)
    fe = ["format_theme", "agenda_key"]
    for tag, sub, outcome in [("q", d, "consult"), ("30", d, "consult30"),
                              ("30_no5511", d[d.meeting_num.ne(5511)], "consult30")]:
        x = np.column_stack([sub.gov_presided, sub.resolution, sub.gov_presided * sub.resolution])
        fit = E.fit(sub, x, sub[outcome], fe)
        for name, contrast in [("other", [0, 1, 0]), ("senior", [0, 1, 1]), ("interaction", [0, 0, 1])]:
            E.estimate(f"consult_{tag}_{name}", sub, fit, contrast, [1])


def authorship(data, f):
    """Section 4.3 and Appendix E.2 (Table S16): draft submitters and UNSCRA negotiating leads."""
    r = pd.read_csv(data / "resolution_authorship.csv", dtype={"presiding_country": str},
                    parse_dates=["adoption_date"]).rename(columns={
                        "adoption_date": "adopt_date", "senior_chair": "g",
                        "presiding_country": "pres_cow", "issue_type": "doc_focus"})
    r["year"] = r.adopt_date.dt.year
    r["pres_cow"] = r.pres_cow.fillna("")
    for column, source in [("sponsor_codes", "undl_sponsors_cow"), ("leads", "unscra_negotiators_cow")]:
        r[column] = r[source].fillna("").map(lambda s: set(s.split(" | ")) - {""})
    focal = r[r.focal_meeting_num.notna()].merge(f[["meeting_num", "gov_presided"]],
            left_on="focal_meeting_num", right_on="meeting_num", validate="many_to_one")
    counts = focal.groupby("focal_meeting_num").size().reindex(f.meeting_num, fill_value=0)
    np.testing.assert_array_equal(counts, f.n_res)
    for name in ["sponsor_own", "lead_own"]:
        recorded = f.meeting_num.map(focal.groupby("focal_meeting_num")[name].max())
        for suffix, flags in [("yes", recorded.eq(1)), ("other", recorded.eq(0)),
                              ("unk", recorded.isna() & f.n_res.gt(0))]:
            np.testing.assert_array_equal(flags, f[f"{name}_{suffix}"])
    seats = pd.read_csv(data / "appendix/council_terms.csv", dtype={"country": str}, parse_dates=["start", "end"])
    return E.authorship_summaries(r, focal, seats)


def run(data, output, text_results=None):
    f = pd.read_csv(data / "meetings.csv", dtype={"pc": str}, parse_dates=["date"])
    counts_dir = data if text_results is None else text_results
    if text_results is not None:
        rebuilt = pd.read_csv(text_results / "meeting_text_measures.csv").set_index("meeting_num")
        if not rebuilt.index.is_unique or set(rebuilt.index) != set(f.meeting_num):
            raise ValueError("Reconstructed text measures do not cover the focal meetings")
        f = f.drop(columns=rebuilt.columns).join(rebuilt, on="meeting_num", validate="one_to_one")
    q = pd.read_csv(counts_dir / "meeting_quarters.csv").pivot(index="meeting_num", columns="rel_q", values="related_meetings")
    if set(q.index) != set(f.meeting_num) or q[E.Q].isna().any().any():
        raise ValueError("Quarterly counts do not cover all focal meetings")
    f = f.join(np.log1p(q[E.Q]), on="meeting_num", validate="one_to_one").copy()
    f = f.assign(fmt_t=f.format_theme, agenda_adj=f.agenda_adjusted, resolution=f.n_res.gt(0).astype(int),
                 statement=(f.n_res.eq(0) & f.n_prst.gt(0)).astype(int), product=f.product_here)
    d = f[f.avail24.eq(1)].copy()
    d["chair"] = d.role_group.eq(2)
    d["attendee"] = d.role_group.eq(1)
    output.mkdir(parents=True, exist_ok=True)

    def save(name, table):
        table.to_csv(output / (name + ".csv"), index=False)
        print(f"{name}: {len(table)} estimates", flush=True)

    save("attendance_A2", attendance(data))
    save("representatives", roles(d))
    characteristics, benchmark, negotiators = authorship(data, f)
    save("resolution_characteristics", characteristics)
    save("submission_benchmark", benchmark)
    save("lead_presidency", negotiators)
    save("meeting_adoption", E.adoption_models(f))
    save("activity_without_product", activity(f))
    E.formal(f)
    consultations(f)
    save("event_profiles", pd.DataFrame(E.CURVES))
    save("meeting_estimates", pd.DataFrame(E.RESULTS))
    save("held_out", pd.concat([E.holdout(d, "chair-other"), E.holdout(d[d.role_group.ne(0)], "chair-attendee")]))
    save("chair_text", chair_text(d))
    save("adoption_timing", decision_timing(data, d))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=root / "data")
    parser.add_argument("--output", type=Path, default=root / "replication_results")
    parser.add_argument("--text-results", type=Path, help="Use measured counts from rebuild_text_similarity.py")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.data, args.output, args.text_results)
