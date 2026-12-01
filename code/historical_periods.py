"""Historical periods (Appendix B.2, Tables S5-S7, and Appendix C.3, Table S9) from the released data.

Ports the parts of the upstream era comparison that the appendix reports, using the files in data/:
  senior appearances (person x sitting), delegation attendance, member attendance (member x sitting),
  monthly attendance (member x month) and meeting records.
Outputs in results/historical/:
  descriptives_by_period.csv   Table S5 (shares of senior person-meeting records, meeting shares, member rate)
  descriptives_by_5yr.csv      Table S7, descriptive columns
  focal_by_period.csv          Table S9, counts and adoption rates
  coefficients.csv, models.csv Tables S6, S7 and S9 estimates
A standing minister is a person recorded at ten or more meetings for the same country in one calendar year.
Run from the package root:  python code/historical_periods.py
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from linearmodels.iv.absorbing import AbsorbingLS

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "results" / "historical"
PERIODS = ["1946-1969", "1970-1989", "1990-2009", "2010-2026"]
STANDING = 10
MEET = ["ga_debate", "ga_pre", "thematic", "cat_africa", "cat_mideast", "cat_europe", "cat_asia", "cat_americas",
        "decision", "vote", "non_unanimous", "failed_draft", "urgency_cue", "first_on_topic", "sg_report_item",
        "routine_item", "weekend", "log_nonmember", "fmt_open_debate", "fmt_debate", "fmt_briefing",
        "fmt_adoption", "fmt_party_debate", "resumption"]
KEY = ["presiding", "ga_debate", "party", "decision", "thematic"]
MEETX = ["fmt_debate", "fmt_open_debate", "fmt_party_debate", "thematic", "cat_africa", "cat_mideast", "cat_europe",
         "cat_asia", "cat_americas", "first_on_topic", "urgency_cue", "weekend"]
DISCUSSION = ["briefing", "debate", "open_debate", "party_debate"]


def period(y):
    return "1946-1969" if y < 1970 else "1970-1989" if y < 1990 else "1990-2009" if y < 2010 else "2010-2026"


def codes(s):
    return pd.Series(pd.factorize(s)[0], index=s.index)


coefs, models = [], []


def fit(name, df, y, xs, absorb, clusters, sample, keep):
    """Least squares with absorbed effects and two-way clustering; a coefficient whose two-way variance is not
    finite takes the one-way (first cluster) variance. Binary outcomes with fewer than 15 positives are skipped."""
    d = df.dropna(subset=[y, *xs]).copy()
    if d[y].nunique() <= 2 and d[y].sum() < 15:
        return
    x = d[xs].astype(float)
    x = x.loc[:, x.std() > 0]
    ab = pd.DataFrame({a: pd.Categorical(d[a]) for a in absorb}, index=d.index)
    mod = AbsorbingLS(d[y].astype(float), x, absorb=ab, drop_absorbed=True)
    cl = pd.DataFrame({c: codes(d[c]) for c in clusters})
    one_way = False
    try:
        res = mod.fit(cov_type="clustered", clusters=cl)
        se = res.std_errors.copy()
    except np.linalg.LinAlgError:
        res = mod.fit(cov_type="clustered", clusters=cl.iloc[:, :1])
        se = res.std_errors.copy()
        one_way = True
    bad = se.isna()
    if bad.any():
        se[bad] = mod.fit(cov_type="clustered", clusters=cl.iloc[:, :1]).std_errors[bad]
    models.append(dict(model=name, sample=sample, outcome=y, effects="+".join(absorb), n=int(res.nobs),
                       clusters="+".join(clusters)))
    for t in keep:
        if t in res.params.index:
            coefs.append(dict(model=name, sample=sample, outcome=y, term=t, coef=res.params[t], se=se[t],
                              se_type="one-way" if one_way or bad[t] else "two-way"))


# ------------------------------------------------------------------ inputs
app = pd.read_csv(DATA / "appendix/senior_appearances.csv.gz", parse_dates=["date"], dtype={"country": str})
app["period"] = app.year.map(period)
app["standing"] = (app.groupby(["name", "country", "year"]).record_id.transform("size") >= STANDING).astype(int)
dele = pd.read_csv(DATA / "appendix/delegation_attendance.csv.gz", dtype={"country": str},
                   usecols=["record_id", "country", "council_member", "party", "ga_debate"])
mm = pd.read_csv(DATA / "member_attendance.csv.gz", dtype={"country": str, "pres_ccode": str}, low_memory=False)
rec = pd.read_csv(DATA / "appendix/meeting_records.csv.gz", parse_dates=["date"], dtype={"pres_ccode": str})
rec["period"] = rec.year.map(period)

a = app.merge(dele, on=["record_id", "country"], how="left").merge(
    mm[["record_id", "country", "pres_month"]], on=["record_id", "country"], how="left")
rec["pres_standing"] = rec.record_id.map(a[a.presided.astype(bool)].groupby("record_id").standing.max())
spoken = rec[rec.has_speeches == 1]

# ------------------------------------------------------------------ Table S5 and S7 (descriptive)
rows = []
for p in PERIODS:
    x, mt = a[a.period == p], spoken[spoken.period == p]
    mem, non = x[x.council_member == 1], x[x.council_member == 0]
    gp = mt[mt.gov_presided == 1]
    fmt = mt.format.value_counts(normalize=True)
    rows.append({"period": p, "senior_records": len(x), "records_per_100_meetings": 100 * len(x) / len(mt),
                 "median_meetings_per_person_year": x.groupby(["name", "country", "year"]).size().median(),
                 "standing_share": x.standing.mean(), "standing_share_members": mem.standing.mean(),
                 "share_ga_debate": x.ga_debate.mean(), "share_members_own_presidency_month": mem.pres_month.mean(),
                 "share_nonmember_party": non.party.mean(), "share_foreign_minister": (x.role == "fm").mean(),
                 "senior_chaired_share": len(gp) / len(mt), "senior_chaired_by_standing_share": gp.pres_standing.mean(),
                 "thematic_share": mt.thematic.mean(), "briefing_share": fmt.get("briefing", 0),
                 "open_debate_share": fmt.get("open_debate", 0),
                 "member_meeting_record_rate": mm[mm.year.map(period) == p].gov.mean()})
OUT.mkdir(parents=True, exist_ok=True)
pd.DataFrame(rows).to_csv(OUT / "descriptives_by_period.csv", index=False)

a["bin5"] = a.year // 5 * 5
bins = []
for b, x in a.groupby("bin5"):
    mt = spoken[spoken.year // 5 * 5 == b]
    bins.append({"bin5": b, "years": f"{max(b, 1946)}-{min(b + 4, 2026)}", "senior_records": len(x),
                 "standing_share": x.standing.mean(), "share_ga_debate": x.ga_debate.mean(),
                 "thematic_share": mt.thematic.mean()})
pd.DataFrame(bins).to_csv(OUT / "descriptives_by_5yr.csv", index=False)

# ------------------------------------------------------------------ Table S6 and S7 (attendance estimates)
standing_key = app.groupby(["record_id", "country"]).standing.max()
mm["standing_gov"] = [standing_key.get((r, c), 0) for r, c in zip(mm.record_id, mm.country)]
mm["standing_gov"] = (mm.standing_gov * mm.gov).astype(int)
mm["no_standing_gov"] = ((mm.gov == 1) & (mm.standing_gov == 0)).astype(int)
mm["period"] = mm.year.map(period)
mm["bin5"] = mm.year // 5 * 5
xs = ["presiding", "party", *MEET]
for p in PERIODS:
    sub = mm[mm.period == p]
    fit("attendance_A2", sub, "gov", xs, ["cy"], ["country", "ym"], p, KEY)
    fit("attendance_A2_no_standing", sub, "no_standing_gov", xs, ["cy"], ["country", "ym"], p, KEY)
for b in sorted(mm.bin5.unique()):
    sub = mm[mm.bin5 == b]
    if sub.gov.sum() >= 20:
        fit("attendance_A2_5yr", sub, "gov", xs, ["cy"], ["country", "ym"], str(b), ["presiding", "ga_debate"])

mon = pd.read_csv(DATA / "appendix/monthly_attendance.csv.gz", dtype={"country": str})
ev = mon[mon.rel_pres.notna()].copy()
for k in range(-6, 7):
    ev[f"rel_{k}"] = (ev.rel_pres == k).astype(int)
ev["log_meetings"] = np.log1p(ev.n_meetings)
ev["period"] = ev.year.map(period)
for p in PERIODS:
    fit("presidency_event_study", ev[ev.period == p], "gov_any", [f"rel_{k}" for k in range(-6, 7)] + ["log_meetings"],
        ["cy", "ym"], ["country", "ym"], p, ["rel_0"])

# ------------------------------------------------------------------ Table S9 (focal meetings and adoption)
r = rec.sort_values(["meeting_num", "record_id"])
g = r.groupby("meeting_num")
mt = pd.DataFrame({"year": g.year.first(), "month": g.month.first(), "format": g.format.first(),
                   "pc": g.pres_ccode.first().astype(str), "gov_presided": g.gov_presided.max(),
                   "pres_standing": g.pres_standing.max(), "n_res": g.n_res.sum(), "prst": g.prst.max(),
                   "n_words": g.nonprocedural_words.sum(),
                   **{c: g[c].max() for c in ["thematic", "cat_africa", "cat_mideast", "cat_europe", "cat_asia",
                                              "cat_americas", "first_on_topic", "urgency_cue", "weekend",
                                              "routine_item", "has_speeches"]}}).reset_index()
mt["focal"] = (mt.format.isin(DISCUSSION) & (mt.routine_item.fillna(0) == 0) & (mt.n_words >= 500)).astype(int)
mt["period"] = mt.year.map(period)
mt["ym"] = mt.year * 12 + mt.month
mt["product_here"] = ((mt.n_res > 0) | (mt.prst == 1)).astype(int)
for k in ["debate", "open_debate", "party_debate"]:
    mt[f"fmt_{k}"] = (mt.format == k).astype(int)
mt["standing_chair"] = ((mt.gov_presided == 1) & (mt.pres_standing == 1)).astype(int)
foc = mt[mt.focal == 1]
rows = []
for p, sub in [(p, foc[foc.period == p]) for p in PERIODS] + [("1990-1994", foc[foc.year.between(1990, 1994)])]:
    rows.append({"period": p, "focal": len(sub), "senior_chaired": int(sub.gov_presided.sum()),
                 "senior_chaired_standing": int(sub.standing_chair.sum()),
                 "senior_chaired_thematic": int((sub.gov_presided * sub.thematic).sum()),
                 "countries_chairing_senior": sub[sub.gov_presided == 1].pc.nunique(),
                 "adoption_rate": sub.product_here.mean()})
    if p in PERIODS and sub.gov_presided.sum() >= 10:
        fit("adoption_F2", sub, "product_here", ["gov_presided", *MEETX], ["year", "pc"], ["pc", "ym"], p,
            ["gov_presided"])
focal = pd.DataFrame(rows)
focal["exploratory_fewer_than_10_countries"] = focal.countries_chairing_senior < 10
focal.to_csv(OUT / "focal_by_period.csv", index=False)
for start in (1970, 1990, 1995):
    fit("adoption_F2", foc[foc.year >= start], "product_here", ["gov_presided", *MEETX], ["year", "pc"],
        ["pc", "ym"], f"{start}-2026", ["gov_presided"])

pd.DataFrame(coefs).to_csv(OUT / "coefficients.csv", index=False)
pd.DataFrame(models).to_csv(OUT / "models.csv", index=False)
print(f"{len(coefs)} coefficients -> results/historical/")
