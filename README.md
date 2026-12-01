# Replication materials for *Sealing, not steering: Why governments send ministers to chair the UN Security Council*

Anonymous replication package, 1 December 2026. It contains the analysis code and the outputs behind every estimate
reported in the article and in Online Resource 1 (the appendix), and a description of the data.

## Layout

| Path | Contents |
|---|---|
| `data/` | Analysis data (UTF-8 CSV, some gzip-compressed); described in [`data_README.md`](data_README.md). In the replication repository the data are supplied as one zip archive split into parts under 24 MB (`data.zip.001`, `data.zip.002`, …, with the checksum in `data.zip.sha256`); `python code/join_data.py` rebuilds `data/`. Online Resource 2 does not contain the data because of their size. |
| `code/` | The scripts listed below. |
| `replication_results/` | Output of `code/replicate_from_csv.py`. |
| `results/` | Output of `code/estimate_sections45.py` and `code/check_participation_ga.py`; `results/historical/` is the output of `code/historical_periods.py`. |
| `sources/exhibits.json` | Values plotted in Figs. 2–6 (`code/build_exhibits.py`). |
| `figures/` | Figs. 1–6 as submitted. |

A rerun of the scripts on the data reproduces every file in `replication_results/`, `results/` and
`sources/exhibits.json` byte for byte, and Figs. 2–6.

## Requirements

Python 3.11 with `numpy`, `pandas`, `scipy`, `statsmodels`, `linearmodels`, `pyhdfe`, `threadpoolctl` and
`matplotlib`; `scikit-learn` for the optional text rebuild. Everything runs offline on a standard CPU; the estimation
scripts take about two minutes together.

## Reproducing the article

If the data are supplied as split parts, first run `python code/join_data.py` (or open `data.zip.001` with 7-Zip, or
join the parts with `cat data.zip.0* > data.zip` on macOS/Linux or `copy /b data.zip.001+data.zip.002+… data.zip` on
Windows, and extract `data.zip` here). Then run from this directory:

```sh
python code/replicate_from_csv.py      # Sections 3.1 and 4.1-4.3, Appendices B.1 and C-E -> replication_results/
python code/estimate_sections45.py     # Sections 4.4 and 5, Appendix F                  -> results/
python code/check_participation_ga.py  # Section 4.4, general-debate check (Table S17)    -> results/participation_ga*.csv
python code/historical_periods.py      # Appendices B.2 and C.3 (Tables S5-S7, S9)        -> results/historical/
python code/build_exhibits.py          # values for Figs. 2-6                             -> sources/exhibits.json
python code/build_result_figures.py    # Figs. 2-6                                        -> figures/
```

`code/estimation.py` holds the estimators used by `replicate_from_csv.py`. Fig. 1 plots the quarter-specific
estimates in `replication_results/event_profiles.csv` (rows `all_q*`, and `res_q*` / `no_res_q*` for panel B).

The related-meeting counts in the data can be rebuilt from the released English text of the interventions:

```sh
python code/rebuild_text_similarity.py                          # -> text_results/ (checks against data/)
python code/replicate_from_csv.py --text-results text_results   # estimates with the rebuilt counts
```

## Where each result comes from

| Result | File |
|---|---|
| Section 3.1 attendance model (Appendix B.1, Table S4) | `replication_results/attendance_A2.csv` |
| Fig. 1 and the Section 4.1 summary contrasts | `replication_results/event_profiles.csv`, `replication_results/meeting_estimates.csv` (`full_*`, `res_*`, `no_res_*`) |
| Change in related meetings (Appendix C.2, Table S8) | `replication_results/meeting_adoption.csv` (samples `complete …-month window`, `no resolution adopted`, `resolution adopted`) |
| Fig. 2 (premeeting rise by role; Appendix D.1, Table S10) | `replication_results/representatives.csv` |
| Entropy balancing (Appendix D.2, Table S11) | `replication_results/held_out.csv` |
| Chair's words removed (Appendix D.3, Table S12) | `replication_results/chair_text.csv` |
| Annual-report series (Appendix D.4, Tables S13–S14) | `replication_results/activity_without_product.csv` |
| Consultation days before adoption (Section 4.2, Appendix D.4) | `replication_results/meeting_estimates.csv` (`consult_*`) |
| Fig. 3 and Section 4.2 adoption | `replication_results/meeting_adoption.csv` (sample `submitters, 1990-2026`) |
| Adjacent days and weeks (Section 4.2; Appendix E.1, Table S15) | `replication_results/adoption_timing.csv` |
| Fig. 4 and Section 4.3 submitters and UNSCRA leads | `replication_results/meeting_adoption.csv` (samples `submitters, 1990-2026`, `UNSCRA leads, 2008-2023`) |
| Submission and leads (Appendix E.2, Table S16) | `replication_results/resolution_characteristics.csv`, `submission_benchmark.csv`, `lead_presidency.csv` |
| Fig. 5 and Section 4.4 (Appendix F.1, Table S17) | `results/estimates.csv` (models `participation_*`, `member_floor*`), `results/participation_*.csv`, `results/member_floor_counts.csv` |
| Fig. 6 and Section 5 (Appendix F.2–F.3, Tables S18–S19) | `results/estimates.csv` (models `cite_*`, `adoption_setting`, `report_split`), `results/citation_*.csv`, `results/resolution_followup.csv` |
| Historical periods (Appendix B.2, Tables S5–S7; Appendix C.3, Table S9) | `results/historical/descriptives_by_period.csv`, `descriptives_by_5yr.csv`, `focal_by_period.csv`, `coefficients.csv`, `models.csv` |

All intervals are 95 percent. Section 3.2 of the article gives the default clustering (presiding country);
Sections 4.2, 4.4 and 5.1 and the figure captions state where a comparison clusters differently. In
`replication_results/meeting_adoption.csv`, adoption outcomes are in percentage points and the related-meeting
outcomes are changes in log(1 + count), later minus earlier window.

## Not included

The prepared speech corpus and the cabinet rosters from which the data were built, and the scripts used only to
typeset the manuscript and the appendix. The speech corpus is public: The UNSC Meetings and Speeches, version 6.0
(https://doi.org/10.7910/DVN/CKPTRB).

## Sources

Speech and meeting records: The UNSC Meetings and Speeches v6.0. Cabinet rank: WhoGov and historical officeholder
records. Resolution texts and vote dates: CR-UNSC (https://doi.org/10.5281/zenodo.18771597). Meeting outcomes: Dag
Hammarskjöld Library meetings and outcomes tables. Draft submitters: UN Digital Library. Negotiating leads: UNSCRA.
Formal meeting and consultation days: annual reports of the Security Council. Full citations are in the article's
reference list and in `data_README.md`.
