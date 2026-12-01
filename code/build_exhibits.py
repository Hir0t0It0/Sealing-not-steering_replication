"""Write sources/exhibits.json for the restructured Sections 4-5.

Tables 1 (roles) and 2 (sponsorship) and Fig. 1 keep the archived values of revised_manuscript,
which code/replicate_from_csv.py reproduces from data/. Table 3 (participation) and Table 4
(citations) are generated from results/estimates.csv written by code/estimate_sections45.py.

Run from revised_manuscript2:  python -B code/build_exhibits.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "revised_manuscript/sources/exhibits.json"
OUT = ROOT / "sources/exhibits.json"
est = pd.read_csv(ROOT / "results/estimates.csv")


def get(model, outcome, term=None):
    rows = est[(est.model == model) & (est.outcome == outcome)]
    if term is not None:
        rows = rows[rows.term == term]
    assert len(rows) == 1, (model, outcome, term, len(rows))
    return rows.iloc[0]


def fmt(x, digits):
    return f"{x:.{digits}f}".replace("-", "−")


def cell(row, digits=2, scale=1):
    return f"{fmt(row.estimate * scale, digits)} [{fmt(row.lo * scale, digits)}, {fmt(row.hi * scale, digits)}]"


base = json.loads(BASE.read_text(encoding="utf-8"))
tables = {k: base["tables"][k] for k in ["roles", "sponsorship"]}

# ---------------------------------------------------------------- Table 3
meet = pd.read_csv(ROOT / "results/participation_meetings.csv")
means = meet.groupby("gov_presided")[["other_senior", "other_senior_member", "other_senior_nonmember",
                                      "nonmember_states"]].mean()
any_other = meet.assign(a=meet.other_senior.gt(0)).groupby("gov_presided").a.mean()
floor = pd.read_csv(ROOT / "results/member_floor_counts.csv").set_index("gov_presided")
rows = [["Outcome at the focal meeting", "Other chairs", "Senior chairs", "Within presidency month",
         "Adding agenda heading"]]
spec = [("other_senior", "Other states with a senior officeholder", 2, 1),
        ("other_senior_member", " Council members", 2, 1),
        ("other_senior_nonmember", " Nonmembers", 2, 1),
        ("any_other_senior", "At least one other senior state (pp)", 1, 100),
        ("nonmember_states", "Nonmember states taking the floor", 2, 1)]
for outcome, label, digits, scale in spec:
    if outcome == "any_other_senior":
        lo_, hi_ = any_other.loc[0] * 100, any_other.loc[1] * 100
    else:
        lo_, hi_ = means.loc[0, outcome], means.loc[1, outcome]
    rows.append([label, fmt(lo_, digits), fmt(hi_, digits),
                 cell(get("participation_month", outcome), digits, scale),
                 cell(get("participation_agenda", outcome), digits, scale)])
rows.append(["Nonpresiding Council member sends a senior officeholder (pp)",
             fmt(floor.loc[0, "mean"] * 100, 1), fmt(floor.loc[1, "mean"] * 100, 1),
             cell(get("member_floor_month", "senior"), 1, 100), cell(get("member_floor", "senior"), 1, 100)])
m = get("participation_agenda", "other_senior")
fl = get("member_floor", "senior")
tables["participation"] = {
    "number": 3,
    "caption": "Senior representation of other governments at the focal meeting",
    "rows": rows,
    "widths": [52, 18, 18, 36, 36],
    "note": (f"The first five rows use the {int(m.n):,} focal meetings ({int(m.treated):,} senior-chaired). Counts cover "
             "all sittings of a numbered meeting and exclude the presiding state. A senior officeholder is a head of state "
             "or government or a core cabinet member with a recorded intervention. The last row uses "
             f"{int(fl.n):,} observations of nonpresiding Council members and adds country-by-year effects; its intervals "
             "cluster by meeting. Other intervals cluster by presiding country "
             f"({int(m.clusters)} clusters). Columns 2 and 3 are unadjusted means. The last two columns give adjusted "
             "differences with 95% intervals. The meeting format is not held fixed because formats are defined by who participates.")}

# ---------------------------------------------------------------- Table 4
c1 = pd.read_csv(ROOT / "results/citation_counts.csv").set_index("adopted_gov")
c3 = pd.read_csv(ROOT / "results/citation_counts_3y.csv").set_index("adopted_gov")
rows = [["Outcome, log(1 + count)", "No adjustment", "Year", "Adding adopting president", "Adding agenda heading"]]
for outcome, label in [("log_others", "Other citing states, 1 year"), ("log_others3", "Other citing states, 3 years"),
                       ("log_nonown3", "Citing interventions by other participants, 3 years"),
                       ("log_own", "Adopting state’s citing interventions, 1 year")]:
    rows.append([label] + [cell(get("cite_" + s, outcome), 2) for s in ["L0", "L1", "L2", "L3"]])
one, three = get("cite_L3", "log_others"), get("cite_L3", "log_others3")
tables["citations"] = {
    "number": 4,
    "caption": "Later citations of resolutions adopted under senior chairs",
    "rows": rows,
    "widths": [40, 30, 30, 31, 31],
    "note": (f"Cells give senior-chair differences with 95% intervals clustered by adopting president ({int(one.clusters)} "
             f"clusters; {int(three.clusters)} for three-year outcomes). Columns add fixed effects cumulatively. One-year "
             f"outcomes use {int(one.n):,} resolutions ({int(one.treated)} adopted under senior chairs), three-year outcomes "
             f"{int(three.n):,} ({int(three.treated)}). Unadjusted means for senior and other chairs: other citing states "
             f"{c1.loc[1, 'others1y']:.1f} and {c1.loc[0, 'others1y']:.1f} (one year) and {c3.loc[1, 'others3y']:.1f} and "
             f"{c3.loc[0, 'others3y']:.1f} (three years); citing interventions by other participants {c3.loc[1, 'nonown3']:.1f} "
             f"and {c3.loc[0, 'nonown3']:.1f}; adopting-state interventions {c1.loc[1, 'own1y']:.1f} and {c1.loc[0, 'own1y']:.1f}. "
             "The format of the adopting sitting is not held fixed.")}

OUT.write_text(json.dumps({"tables": tables, "figures": base["figures"]}, ensure_ascii=False, indent=1), encoding="utf-8")
for name, t in tables.items():
    print(f"Table {t['number']} {name}")
    for r in t["rows"]:
        print("  | " + " | ".join(r))
