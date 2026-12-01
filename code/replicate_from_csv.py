"""Fit the article models and selected appendix models from the release CSVs.

From revised_manuscript, run: python code/replicate_from_csv.py
Requires numpy, pandas, scipy, linearmodels, statsmodels, openpyxl, requests,
and threadpoolctl. ESM_2.zip supplies Python source only. No download is needed.
"""
import argparse
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd
import statsmodels.api as sm
from linearmodels.iv.absorbing import AbsorbingLS
from threadpoolctl import threadpool_limits


def load_estimators(archive, directory):
    sources = {
        "revision_20261120": ["analyze", "external_analysis", "extract_consultations", "fetch_reports"],
        "review_20261121": ["review_replication", "adoption_timing", "preperiod_holdout"],
    }
    with ZipFile(archive) as bundle:
        for group, modules in sources.items():
            target = directory / "analysis2" / "report" / "RIO" / group
            target.mkdir(parents=True)
            for module in modules:
                filename = f"{module}.py"
                (target / filename).write_bytes(bundle.read(f"revisions/{group}/{filename}"))
            sys.path.insert(0, str(target))


def attendance(data):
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


def roles(d, compare):
    tests = {"chair-attendee": [1, -1], "chair-no record": [1, 0], "attendee-no record": [0, 1]}
    fe = ["format_theme", "topic"]
    outcomes = ["rise", "post_peak"]
    results = []
    for label, sub in [("all", d), ("no product", d[d.product_here.eq(0)]),
                       ("speech coverage", d[d.speech_coverage])]:
        results.append(compare(sub, ["chair", "attendee"], outcomes, tests, fe).assign(sample=label))
    groups = d.assign(member_attendee=d.attendee & d.member_minister,
                      invited_only=d.attendee & ~d.member_minister)
    results.append(compare(groups, ["chair", "member_attendee", "invited_only"], ["rise"],
                           {"chair-member": [1, -1, 0], "chair-invited": [1, 0, -1]}, fe).assign(sample="all"))
    verified = d[d.chair | d.confirmed_resident_chair.eq(1)]
    for label, sub in [("all", verified), ("no product", verified[verified.product_here.eq(0)])]:
        results.append(compare(sub, ["chair"], outcomes, {"chair-resident": [1]}, fe).assign(sample=label))
    return pd.concat(results, ignore_index=True)


def chair_text(d, compare):
    d = d.dropna(subset=["no_chair_rise", "no_chair_post"]).assign(
        original_rise=lambda x: x.rise, original_post=lambda x: x.post_peak,
        rise_difference=lambda x: x.no_chair_rise - x.rise)
    outcomes = ["original_rise", "no_chair_rise", "rise_difference", "original_post", "no_chair_post"]
    rows = []
    for label, sub in [("all", d), ("no product", d[d.product_here.eq(0)])]:
        for xs, contrast in [(["chair", "attendee"], {"chair-attendee": [1, -1]}),
                             (["chair"], {"chair-other": [1]})]:
            rows.append(compare(sub, xs, outcomes, contrast, ["format_theme", "topic"]).assign(sample=label))
    return pd.concat(rows, ignore_index=True)


def activity(f, compare):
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
            rows.append(compare(sub, ["gov_presided"], outcomes, {"chair-other": [1]},
                                ["format_theme", "agenda"], cluster).assign(sample=label))
    return pd.concat(rows, ignore_index=True)


def decision_timing(data, d, timing):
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
        outcomes = timing.series(d, linked, "analysis_date", focal)
        rows.extend(timing.contrasts(d, outcomes, kind, "numbered"))
        if kind == "RES":
            library = timing.series(d, linked, "library_date", focal)
            rows.extend(timing.contrasts(d, library, kind, "library_date"))
        unlinked = timing.day_index(selected.loc[selected.meeting_num.isna(), "library_date"])
        safe = np.abs(timing.day_index(d.date)[:, None] - unlinked).min(axis=1) > 31
        rows.extend(timing.contrasts(d[safe], outcomes[safe], kind, "no_unlinked_date_within_31d"))
    return pd.DataFrame(rows)


def elected_terms(f, analysis):
    d = f.dropna(subset=["elected_term_year"])
    fe = ["pc", "year", "month", "agenda_adjusted", "format_theme"]
    x = np.column_stack([d.elected_term_year.eq(1), d.gov_presided, np.log1p(d.n_pre12)])
    own, council = np.log1p(d.own_after), np.log1p(d.n_post12)
    for name, y in [("own", own), ("council", council)]:
        fit = analysis.fit(d, x, y, fe)
        analysis.estimate("term1_" + name, d, fit, [1, 0, 0], [1])
        analysis.estimate("rank_" + name, d, fit, [0, 1, 0], [1])
    analysis.estimate("term1_own_minus_council", d, analysis.fit(d, x, own - council, fe), [1, 0, 0], [1])
    with_prior = np.column_stack([x, np.log1p(d.own_before)])
    analysis.estimate("term1_own_adjust_prior_own", d, analysis.fit(d, with_prior, own, fe), [1, 0, 0, 0], [1])


def consultations(f, analysis):
    d = f[f.consultation_agenda.notna()].assign(
        consult=lambda x: x.consultation_rise, consult30=lambda x: x.consultation_change_30d,
        similar=lambda x: x[analysis.Q].to_numpy() @ analysis.RISE,
        agenda_key=lambda x: x.consultation_agenda)
    d["formal_minus_consult"] = d.similar - d.consult
    no = d[d.resolution.eq(0)]
    fe = ["format_theme", "agenda_key"]
    for name in ["similar", "consult", "formal_minus_consult"]:
        for cluster in (["pc", "agenda_key"] if name == "formal_minus_consult" else ["pc"]):
            fit = analysis.fit(no, no.gov_presided, no[name], fe, cluster)
            analysis.estimate(f"paired_{name}_{cluster}", no, fit, [1], [1], cluster)
    clean = no[no.date.lt("2020-01-01") | (no.date - pd.Timedelta(days=730)).gt("2021-12-31")]
    fit = analysis.fit(clean, clean.gov_presided, clean.formal_minus_consult, fe)
    analysis.estimate("paired_gap_exclude_covid", clean, fit, [1], [1])
    for tag, sub, outcome in [("q", d, "consult"), ("30", d, "consult30"),
                              ("30_no5511", d[d.meeting_num.ne(5511)], "consult30")]:
        x = np.column_stack([sub.gov_presided, sub.resolution, sub.gov_presided * sub.resolution])
        fit = analysis.fit(sub, x, sub[outcome], fe)
        for name, contrast in [("other", [0, 1, 0]), ("senior", [0, 1, 1]), ("interaction", [0, 0, 1])]:
            analysis.estimate(f"consult_{tag}_{name}", sub, fit, contrast, [1])


def authorship(data, f, external, staging):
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
    for name in ["sponsor_own", "lead_own", "knapp_own"]:
        recorded = f.meeting_num.map(focal.groupby("focal_meeting_num")[name].max())
        for suffix, flags in [("yes", recorded.eq(1)), ("other", recorded.eq(0)),
                              ("unk", recorded.isna() & f.n_res.gt(0))]:
            np.testing.assert_array_equal(flags, f[f"{name}_{suffix}"])
    # The archived descriptive routine reads a seat calendar named members.csv.
    shutil.copyfile(data / "appendix/council_terms.csv", staging / "members.csv")
    external.DATA = staging
    return external.summaries(r, focal)


def speech_models(speech_file, meetings):
    speech = pd.read_csv(speech_file, dtype={"country": str})
    rows = []
    for sample, frame in [("全記録", speech), ("原稿の焦点会合", speech[speech.meeting_num.isin(meetings)])]:
        for rel, panel in [("採択当日", frame[frame.adopt.eq(1)]),
                           ("先行討議", frame[frame.adopt.eq(0)]), ("両方", frame)]:
            base = panel[~panel.chair]
            for spec, sub, peer in [("議長を除く", base, False), ("議長の自国発言を含む", panel, False),
                                    ("他発言との近さも調整", panel, True)]:
                sub = sub.assign(rank=sub.groupby("record_id").order.rank(pct=True))
                xs = ["gov", "member", "rank"] + (["peer_similarity"] if peer else [])
                sub = sub.dropna(subset=xs)
                z = sub[xs].astype(float).copy()
                z["y"] = (sub.resolution_similarity - base.resolution_similarity.mean()) / base.resolution_similarity.std()
                for _ in range(1000):
                    previous = z.to_numpy(copy=True)
                    for group in [sub.record_id, sub.country]:
                        z -= z.groupby(group).transform("mean")
                    if np.max(abs(z.to_numpy() - previous)) < 1e-10:
                        break
                else:
                    raise RuntimeError("Speech fixed effects failed to converge")
                clusters = np.column_stack([pd.factorize(s)[0] for s in [sub.country, sub.record_id]])
                fit = sm.OLS(z.y, z[xs]).fit(cov_type="cluster", cov_kwds={"groups": clusters})
                low, high = fit.conf_int().loc["gov"]
                rows.append(dict(sample=sample, relation=rel, spec=spec, n=len(sub), senior=int(sub.gov.sum()),
                                 estimate=fit.params.gov, low=low, high=high))
    return pd.DataFrame(rows)


def run(data, output, staging, text_results=None):
    import adoption_timing
    import analyze
    import external_analysis
    import preperiod_holdout
    from review_replication import compare

    f = pd.read_csv(data / "meetings.csv", dtype={"pc": str}, parse_dates=["date"])
    counts_dir = data if text_results is None else text_results
    speech_file = (data / "appendix" if text_results is None else text_results) / "speech_resolution.csv.gz"
    if text_results is not None:
        rebuilt = pd.read_csv(text_results / "meeting_text_measures.csv").set_index("meeting_num")
        if not rebuilt.index.is_unique or set(rebuilt.index) != set(f.meeting_num):
            raise ValueError("Reconstructed text measures do not cover the focal meetings")
        f = f.drop(columns=rebuilt.columns).join(rebuilt, on="meeting_num", validate="one_to_one")
    q = pd.read_csv(counts_dir / "meeting_quarters.csv").pivot(index="meeting_num", columns="rel_q", values="related_meetings")
    if set(q.index) != set(f.meeting_num) or q[analyze.Q].isna().any().any():
        raise ValueError("Quarterly counts do not cover all focal meetings")
    f = f.join(np.log1p(q[analyze.Q]), on="meeting_num", validate="one_to_one").copy()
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
    save("representatives", roles(d, compare))
    characteristics, benchmark, negotiators = authorship(data, f, external_analysis, staging)
    save("resolution_characteristics", characteristics)
    save("submission_benchmark", benchmark)
    save("lead_presidency", negotiators)
    save("meeting_adoption", external_analysis.models(f))
    save("activity_without_product", activity(f, compare))
    analyze.formal(f)
    consultations(f, analyze)
    elected_terms(f, analyze)
    save("event_profiles", pd.DataFrame(analyze.CURVES))
    save("meeting_estimates", pd.DataFrame(analyze.RESULTS))
    save("held_out", pd.concat([preperiod_holdout.estimate(d, "chair-other"),
                                preperiod_holdout.estimate(d[d.role_group.ne(0)], "chair-attendee")]))
    save("chair_text", chair_text(d, compare))
    save("adoption_timing", decision_timing(data, d, adoption_timing))
    save("speech_resolution", speech_models(speech_file, f.meeting_num))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=root / "data")
    parser.add_argument("--archive", type=Path, default=root / "ESM_2.zip")
    parser.add_argument("--output", type=Path, default=root / "replication_results")
    parser.add_argument("--text-results", type=Path, help="Use measured cosines and counts from rebuild_text_similarity.py")
    args = parser.parse_args()
    with TemporaryDirectory() as temp, threadpool_limits(limits=1):
        load_estimators(args.archive, Path(temp))
        run(args.data, args.output, Path(temp), args.text_results)
