"""Section 4.4 participation estimates with the General Assembly general debate taken into account.

ga_debate (actual general-debate dates, as in the attendance model of Section 3) is set to 1
for a focal meeting if any of its sittings falls on those dates. Three checks for each outcome:
  ga_control   the Section 4.4 models with ga_debate added as a control
  ga_excluded  the same models after dropping meetings held during the general debate
  ga_split     separate senior-chair differences inside and outside the general debate
Run from revised_manuscript2 after code/estimate_sections45.py:
    python -B code/check_participation_ga.py   ->  results/participation_ga.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

import estimate_sections45 as base

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "results"


def main():
    f = pd.read_csv(DATA / "meetings.csv", parse_dates=["date"], dtype={"pc": str})
    g = f.merge(pd.read_csv(OUT / "participation_meetings.csv", dtype={"pc": str}).drop(columns=["pc", "gov_presided", "product_here", "n_nonmember"]),
                on="meeting_num", validate="one_to_one")
    records = pd.read_csv(DATA / "appendix/meeting_records.csv.gz", usecols=["record_id", "meeting_num"])
    panel = pd.read_csv(DATA / "member_attendance.csv.gz",
                        usecols=["record_id", "country", "gov", "year", "ga_debate"],
                        dtype={"country": str}, low_memory=False).merge(records, on="record_id", validate="many_to_one")
    ga = panel.groupby("meeting_num").ga_debate.max()
    g["ga_debate"] = g.meeting_num.map(ga)
    assert g.ga_debate.notna().all()
    g["any_other_senior"] = g.other_senior.gt(0).astype(int)
    g["gov_ga"] = g.gov_presided * g.ga_debate
    g["gov_noga"] = g.gov_presided * (1 - g.ga_debate)
    outcomes = ["other_senior", "other_senior_member", "other_senior_nonmember", "any_other_senior", "nonmember_states"]
    specs = [(["pcmon"], "month"), (["pcmon", "agenda_adjusted"], "agenda")]
    for fe, tag in specs:
        for y in outcomes:
            base.model("baseline_" + tag, g, y, "gov_presided", fe, "pc")
            base.model("ga_control_" + tag, g, y, "gov_presided", fe, "pc", ["ga_debate"])
            base.model("ga_excluded_" + tag, g[g.ga_debate.eq(0)], y, "gov_presided", fe, "pc")
            base.model("ga_split_" + tag, g, y, "gov_ga", fe, "pc", ["gov_noga", "ga_debate"], ["gov_ga", "gov_noga"],
                       {"ga_minus_other": {"gov_ga": 1, "gov_noga": -1}})
    # Member-level comparison.
    floor = panel[panel.meeting_num.isin(f.meeting_num)].groupby(["meeting_num", "country"], as_index=False).agg(
        senior=("gov", "max"), year=("year", "min"), ga_debate=("ga_debate", "max"))
    floor = floor.merge(f[["meeting_num", "pc", "pcmon", "agenda_adjusted", "gov_presided"]], on="meeting_num",
                        validate="many_to_one")
    floor = floor[floor.country.ne(floor.pc)].copy()
    floor["cy"] = floor.country + "_" + floor.year.astype(str)
    floor["senior"] = floor.senior.astype(float)
    for fe, tag in [(["cy", "pcmon"], "member_month"), (["cy", "pcmon", "agenda_adjusted"], "member")]:
        base.model("baseline_" + tag, floor, "senior", "gov_presided", fe, "meeting_num")
        base.model("ga_control_" + tag, floor, "senior", "gov_presided", fe, "meeting_num", ["ga_debate"])
        base.model("ga_excluded_" + tag, floor[floor.ga_debate.eq(0)], "senior", "gov_presided", fe, "meeting_num")
    est = pd.DataFrame(base.estimates)
    est.to_csv(OUT / "participation_ga.csv", index=False)
    counts = g.groupby(["ga_debate", "gov_presided"]).agg(n=("meeting_num", "size"), other_senior=("other_senior", "mean"),
                                                         nonmember_states=("nonmember_states", "mean"))
    counts.to_csv(OUT / "participation_ga_counts.csv")
    print(counts.round(2).to_string())
    return est


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        est = main()
    show = est[est.term.isin(["gov_presided", "gov_ga", "gov_noga", "ga_minus_other"])]
    pd.set_option("display.width", 200)
    print(show[["model", "outcome", "term", "estimate", "lo", "hi", "n", "treated"]].round(3).to_string(index=False))
