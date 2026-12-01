# Data for *Sealing, not steering: Why governments send ministers to chair the UN Security Council*

## Update of 1 December 2026

Section, figure and appendix labels below follow the submitted manuscript and Online Resource 1 (the appendix). Files, columns and cases used only by earlier drafts (speech comparisons, the elected-member follow-up, presiding-country continuity, phrase diffusion, external country controls, and the documentary cases for Namibia 2000 and the United Kingdom 2023) have been removed. The cases reported are the United Kingdom (2007) and the United States (2014). The package README lists the scripts that estimate each section from the files in this directory and the output file that holds each reported estimate.

The six files in this directory contain the data for the article. The `appendix/` directory contains six supporting tables. The `text/` directory contains the intervention texts used to reconstruct text similarity and the resolution texts. All files are UTF-8 CSV. Files ending in `.csv.gz` are gzip-compressed CSVs and can be opened directly with R’s `readr::read_csv()` or Python’s `pandas.read_csv()`. Blank cells indicate missing or inapplicable values. Country identifiers follow Correlates of War codes where available. Read country, record and document identifiers as text.

## Update of 28 November 2026

This copy carries the 27 November 2026 correction of `speeches_clean.tsv`: Kairat Abdrakhmanov, Kazakhstan’s foreign minister, is no longer coded as mission staff (`rep` 1 → 0, `gov` unchanged) at SC07857-01-004 (10 January 2017) and SC07932-01-009 (28 April 2017). Six cells change: `rep` in [text/interventions.csv.gz](text/interventions.csv.gz), `any_rep` in [appendix/delegation_attendance.csv.gz](appendix/delegation_attendance.csv.gz) and `visiting` in [member_attendance.csv.gz](member_attendance.csv.gz), two rows each. No estimation script reads these columns.

## Article data

| File | Observations | Unit and use |
|---|---:|---|
| [meetings.csv](meetings.csv) | 3,497 | One focal discussion, 15 March 1990 to 23 June 2026. Chair, attendees, adoption, prior activity and subsequent participation. Main input for Figs. 2–5 (Sections 4.1–4.4), Table S8 and Appendices D and E. |
| [meeting_quarters.csv](meeting_quarters.csv) | 55,952 | One focal meeting × relative quarter. `related_meetings` counts discussions with cosine similarity of at least 0.15 to the focal meeting. Input for Fig. 1 and the balancing analysis (Appendix D.2). |
| [member_attendance.csv.gz](member_attendance.csv.gz) | 143,780 | One Council member × meeting record, including years before 1990. The 1990-onward sample in Section 3.1 (Appendix B.1) contains 106,575 observations. `gov` records a senior intervention, `pres_month` the member’s presidency month and `ga_debate` the actual General Assembly general debate dates. |
| [adoptions.csv](adoptions.csv) | 4,117 | One library entry for a resolution (`RES`) or presidential statement (`PRST`). Includes decisions at meetings outside the focal sample, dated entries without a linked meeting, and subsequent citation counts for the eligible subset (Section 5). |
| [resolution_authorship.csv](resolution_authorship.csv) | 2,815 | One resolution. Draft submission, negotiating leadership, issue type and presiding state. A populated `focal_meeting_num` identifies the 223 resolutions adopted at 214 focal meetings. |
| [case_sources.csv](case_sources.csv) | 7 | Documentary sources for the United Kingdom (2007) case, cited in Sections 1 and 2.3.2, and the United States (2014) case, cited in Section 4.2. Titles and public URLs identify the records. |

### Keys and samples

`meeting_num` identifies a numbered Council meeting. `record_id` distinguishes sittings, including resumptions. Join quarters and decisions to focal meetings by `meeting_num`. A meeting may adopt more than one document. Link resolutions across the two document files by `res_no`. In the timing analysis, use linked entries on the same normalized `topic` and the date in `analysis_date` (CR-UNSC vote date where available, otherwise library date). Unlinked entries retain their library dates for the exclusion-window sensitivity check.

- **Chair comparisons.** In `meetings.csv`, `gov_presided = 1` identifies 434 senior-chaired meetings, including heads of state or government and ministers. For Figs. 1 and 2, select `avail24 = 1` (3,125 meetings). In this sample `role_group` is 2 for a senior chair (380), 1 for a senior attendee only (430) and 0 for no senior record (2,315). For the resident-chair comparison, retain senior chairs and observations with `confirmed_resident_chair = 1`. `member_minister` and `speech_coverage` identify further comparison samples.
- **Related discussions.** The 16 quarters in `rel_q` run from −8 to −1 and +1 to +8. Use log(1 + count). `rise` compares quarter −1 with the preceding seven quarters. `post_peak` compares the eight later quarters with quarter −1. Fig. 1 instead uses quarters −8 to −5 as its reference period. `no_chair_rise` and `no_chair_post` use a focal text from which the chair’s substantive interventions have been removed.
- **Adoption and sponsorship.** `n_res` and `n_prst` are counts. `product_here` indicates at least one resolution or presidential statement. For Figs. 3 and 4, a statement-only meeting has `n_res = 0` and `n_prst > 0`. The `sponsor_own_yes/other/unk` indicators separate meetings with an adopted resolution submitted by the presiding state, other known submitters only, or unidentified submitters. `lead_own_*` applies this classification to negotiating leadership. In the resolution file, blank `lead_own` values preserve unknown or uncovered cases. UNSCRA identifies leads for 2008–2023.
- **Consultation and formal meeting days.** `consultation_rise` and `consultation_change_30d` cover the 2,573 focal meetings matched to the annual-report series. For Appendix D.4 (Tables S13 and S14), select `product_here = 0` and a populated `paired_agenda` (2,274 meetings). Compare `rise`, `paired_formal_rise` and `paired_consultation_rise` on these same rows. The latter two measure changes in formal meeting days and in days of consultations of the whole on the same official item. Use `pc` for the chair-country cluster or `paired_agenda` for the agenda cluster.
- **Change in related meetings (Appendix C.2, Table S8).** `n_pre24` and `n_post24` count related discussions in the 730 days before and after the meeting, `n_pre12` and `n_post12` in 365 days; the suffix `_strict` uses a similarity threshold of 0.20 and `_topic` meetings under the identical agenda label. `theme24`, `theme12`, `theme24_strict` and `theme24_topic` are the corresponding changes in log(1 + count); `avail12` and `avail24` mark complete windows. `format_theme` is the format-by-thematic-status group.

## Appendix data

| File | Unit and use |
|---|---|
| [meeting_records.csv.gz](appendix/meeting_records.csv.gz) | One sitting. Links `record_id` to `meeting_num`; contains the word counts and format used in historical comparisons. `attendance_model_record = 1` selects the 9,908 records used for the attendance models at meeting level. Sections 4.4 and 5 use it to combine sittings by meeting number and to classify the adopting sitting (Appendix F.3). |
| [delegation_attendance.csv.gz](appendix/delegation_attendance.csv.gz) | One participating delegation × sitting, including nonmembers. Source of the counts of other senior states and nonmember speakers in Section 4.4 (Appendix F.1). |
| [monthly_attendance.csv.gz](appendix/monthly_attendance.csv.gz) | One member × month, with attendance and presidency indicators. |
| [senior_appearances.csv.gz](appendix/senior_appearances.csv.gz) | One senior representative × sitting. Used to distinguish frequent service from episodic appearances (Appendix B.2). |
| [council_terms.csv](appendix/council_terms.csv) | Country-year membership spells with start and end dates, permanent status and year of term. |
| [case_chronology.csv](appendix/case_chronology.csv) | Events in the two case timelines (United Kingdom 2007, United States 2014). Separate columns track event date, document date and verified publication date. |

## Reproducing the article estimates

From the package root (the directory that contains `code/` and `data/`), run the commands listed in the package README with Python 3.11. The [replication script](../code/replicate_from_csv.py) reads observations from this folder, uses the estimators in [code/estimation.py](../code/estimation.py) and writes CSVs to `replication_results/`: the Section 3.1 attendance model (Appendix B.1, Table S4; `attendance_A2.csv`, coefficients in probability units), Fig. 1 (`event_profiles.csv`), Fig. 2 (`representatives.csv`), Figs. 3 and 4 and Table S8 (`meeting_adoption.csv`), Appendix D.4 (`activity_without_product.csv`), and the decision-timing (Appendix E.1), resolution-authorship (Appendix E.2), consultation (Section 4.2) and preperiod balancing (Appendix D.2) analyses. `code/estimate_sections45.py` and `code/check_participation_ga.py` estimate Sections 4.4 and 5 (Figs. 5 and 6, Appendix F), and `code/historical_periods.py` the historical periods of Appendices B.2 and C.3 from the senior appearances, delegation attendance, member attendance, monthly attendance and meeting records in `appendix/`. The intervals in these files are 95% confidence intervals.

## Rebuilding text similarity from the original speeches

| Input | Contents |
|---|---|
| [interventions.csv.gz](text/interventions.csv.gz) | All 129,546 interventions from 1987 through 23 June 2026, in corpus order. The `speech` column preserves the English text used in the analysis. It comes from `speeches_clean.tsv` (UNSC corpus v6.0). The key `speech_id` identifies the intervention, `record_id` the sitting, and `meeting_num` the numbered meeting. Chair, procedural, speaker and membership fields record the source flags, including literal `NULL`. |
| [resolutions.csv.gz](text/resolutions.csv.gz) | The full CR-UNSC text of 2,815 resolutions, keyed by `res_no`, from the 19 August 2026 CSV release. Section 5 uses it to flag reporting directives. |

From the package root, run the two commands below to rebuild the related-meeting measures and use them in the estimates. The first command requires `scikit-learn` in addition to the article dependencies. The release was checked with Python 3.11.9, scikit-learn 1.9.0, NumPy 2.4.6, SciPy 1.17.1 and pandas 3.0.3. Both commands run offline.

```sh
python code/rebuild_text_similarity.py
python code/replicate_from_csv.py --text-results text_results
```

The [TF-IDF script](../code/rebuild_text_similarity.py) combines nonprocedural interventions in corpus order within each numbered meeting, including resumed sittings, and fits the vocabulary on all 4,907 comparison documents (Figs. 1 and 2, Appendices C.2 and D). For the chair-exclusion check (Appendix D.3) it transforms the focal text without the chair's interventions with the same vocabulary and compares it to the complete comparison documents. The output includes the float32 cosine matrix with its meeting-number index (`meeting_cosines.npz`, zero diagonal), the 16 quarterly counts for each focal meeting (`meeting_quarters.csv`), and the focal-meeting contrasts and 0.15 and 0.20 threshold counts (`meeting_text_measures.csv`). The pre-1990 text supplies the early comparison windows. The script checks the derived values, sample keys and missingness against `meetings.csv` and `meeting_quarters.csv` before writing to `text_results/`; `--no-check` reconstructs the measures without reading the released values.

### Release validation

Starting from the packaged English texts reproduced the complete 4,907 × 4,907 meeting matrix exactly. All 55,952 focal-meeting quarters matched the analysis tables. Passing the reconstructed measures into the estimation code reproduced the 36 points and intervals in Fig. 1 and the estimates shown in Figs. 2–4 and Appendix D.4 (Table S13).

Reported consultation dates are already measured in the article files; the procedures that extracted them from the Security Council’s annual reports are not part of this package.

Speech and meeting measures use version 6.0 of the UNSC corpus. Cabinet rank also draws on WhoGov and historical officeholder data. [UNSC Meetings and Speeches](https://doi.org/10.7910/DVN/CKPTRB) · [WhoGov](https://doi.org/10.1017/S0003055420000490)

Resolution text and vote dates come from CR-UNSC. The library tables identify meeting outcomes, UN Digital Library draft records identify submitters, and UNSCRA identifies negotiating leads and issue type. The formal-meeting and consultation-day series use the Security Council’s annual reports. [CR-UNSC](https://doi.org/10.5281/zenodo.18771597) · [Library outcome tables](https://research.un.org/en/docs/sc/quick/meetings) · [UN Digital Library](https://digitallibrary.un.org/) · [UNSCRA](https://doi.org/10.1177/00223433251315634) · [Council annual reports](https://main.un.org/securitycouncil/en/content/sc_annual_reports)
