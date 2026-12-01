# Data for *Sealing, not steering: Why governments send ministers to chair the UN Security Council*

## Update of 1 December 2026

Section, figure and appendix labels below follow the submitted manuscript and Online Resource 1 (the appendix). The elected-member follow-up, the speech comparisons and the documentary cases for Namibia (2000) and the United Kingdom (2023) belong to earlier drafts; their columns and files are kept for completeness and are marked "earlier drafts" below. The cases reported now are the United Kingdom (2007) and the United States (2014). Sections 4.4 and 5 are estimated by `code/estimate_sections45.py` and `code/check_participation_ga.py` from the files in this directory; Online Resource 2 (`ESM_2.zip`, `README.txt`) lists which output file holds each reported estimate.

The six files in this directory contain the data for the article. The `appendix/` directory contains ten supporting tables. The `text/` directory contains the speech and resolution texts and the links to prior discussions used to reconstruct text similarity. All files are UTF-8 CSV. Files ending in `.csv.gz` are gzip-compressed CSVs and can be opened directly with R’s `readr::read_csv()` or Python’s `pandas.read_csv()`. Blank cells indicate missing or inapplicable values. Country identifiers follow Correlates of War codes where available. Read country, record and document identifiers as text.

## Update of 28 November 2026

This copy carries the 27 November 2026 correction of `speeches_clean.tsv`: Kairat Abdrakhmanov, Kazakhstan’s foreign minister, is no longer coded as mission staff (`rep` 1 → 0, `gov` unchanged) at SC07857-01-004 (10 January 2017) and SC07932-01-009 (28 April 2017). Six cells change: `rep` in [text/interventions.csv.gz](text/interventions.csv.gz), `any_rep` in [appendix/delegation_attendance.csv.gz](appendix/delegation_attendance.csv.gz) and `visiting` in [member_attendance.csv.gz](member_attendance.csv.gz), two rows each (`code/apply_speaker_update_20261127.py`). No estimation script reads these columns, and `code/replicate_from_csv.py` reproduces the archived estimates (`replication_results/`). [appendix/speeches.csv.gz](appendix/speeches.csv.gz) still excludes the two statements, which enter the speech sample only after the analysis2 Part 2 pipeline is rerun.

## Article data

| File | Observations | Unit and use |
|---|---:|---|
| [meetings.csv](meetings.csv) | 3,497 | One focal discussion, 15 March 1990 to 23 June 2026. Chair, attendees, adoption, prior activity and subsequent participation. Main input for Figs. 2–5 (Sections 4.1–4.4), Appendices D and E and the elected-member comparison of earlier drafts. |
| [meeting_quarters.csv](meeting_quarters.csv) | 55,952 | One focal meeting × relative quarter. `related_meetings` counts discussions with cosine similarity of at least 0.15 to the focal meeting. Input for Fig. 1 and the balancing analysis (Appendix D.2). |
| [member_attendance.csv.gz](member_attendance.csv.gz) | 143,780 | One Council member × meeting record, including years before 1990. The 1990-onward sample in Section 3.1 (Appendix B.1) contains 106,575 observations. `gov` records a senior intervention, `pres_month` the member’s presidency month and `ga_debate` the actual General Assembly general debate dates. |
| [adoptions.csv](adoptions.csv) | 4,117 | One library entry for a resolution (`RES`) or presidential statement (`PRST`). Includes decisions at meetings outside the focal sample, dated entries without a linked meeting, and subsequent citation counts for the eligible subset (Section 5). |
| [resolution_authorship.csv](resolution_authorship.csv) | 2,815 | One resolution. Draft submission, negotiating leadership, issue type and presiding state. A populated `focal_meeting_num` identifies the 223 resolutions adopted at 214 focal meetings. |
| [case_sources.csv](case_sources.csv) | 19 | Documentary sources for Namibia (2000), the United Kingdom (2007 and 2023) and the United States (2014). Titles and public URLs identify the records. The manuscript cites the United Kingdom (2007) case in Sections 1 and 2.3.2 and the United States (2014) case in Section 4.2; the Namibia and 2023 United Kingdom rows belong to earlier drafts. |

### Keys and samples

`meeting_num` identifies a numbered Council meeting. `record_id` distinguishes sittings, including resumptions. Join quarters and decisions to focal meetings by `meeting_num`. A meeting may adopt more than one document. Link resolutions across the two document files by `res_no`. In the timing analysis, use linked entries on the same normalized `topic` and the date in `analysis_date` (CR-UNSC vote date where available, otherwise library date). Unlinked entries retain their library dates for the exclusion-window sensitivity check.

- **Chair comparisons.** In `meetings.csv`, `gov_presided = 1` identifies 434 senior-chaired meetings, including heads of state or government and ministers. For Figs. 1 and 2, select `avail24 = 1` (3,125 meetings). In this sample `role_group` is 2 for a senior chair (380), 1 for a senior attendee only (430) and 0 for no senior record (2,315). For the resident-chair comparison, retain senior chairs and observations with `confirmed_resident_chair = 1`. `member_minister` and `speech_coverage` identify further comparison samples.
- **Related discussions.** The 16 quarters in `rel_q` run from −8 to −1 and +1 to +8. Use log(1 + count). `rise` compares quarter −1 with the preceding seven quarters. `post_peak` compares the eight later quarters with quarter −1. Fig. 1 instead uses quarters −8 to −5 as its reference period. `no_chair_rise` and `no_chair_post` use a focal text from which the chair’s substantive interventions have been removed.
- **Adoption and sponsorship.** `n_res` and `n_prst` are counts. `product_here` indicates at least one resolution or presidential statement. For Figs. 3 and 4, a statement-only meeting has `n_res = 0` and `n_prst > 0`. The `sponsor_own_yes/other/unk` indicators separate meetings with an adopted resolution submitted by the presiding state, other known submitters only, or unidentified submitters. `lead_own_*` applies this classification to negotiating leadership. In the resolution file, blank `lead_own` values preserve unknown or uncovered cases. UNSCRA identifies leads for 2008–2023.
- **Consultation and formal meeting days.** `consultation_rise` and `consultation_change_30d` cover the 2,573 focal meetings matched to the annual-report series. For Appendix D.4 (Tables S13 and S14), select `product_here = 0` and a populated `paired_agenda` (2,274 meetings). Compare `rise`, `paired_formal_rise` and `paired_consultation_rise` on these same rows. The latter two measure changes in formal meeting days and in days of consultations of the whole on the same official item. Use `pc` for the chair-country cluster or `paired_agenda` for the agenda cluster.
- **Elected-member follow-up (earlier drafts).** A populated `elected_term_year` identifies the 2,278 eligible first- or second-year meetings. `n_pre12` and `n_post12` count all related discussions in the previous and following 365 days. `own_before` and `own_after` count the subset in which the focal chair’s state spoke. `agenda_adjusted` and `format_theme` are the issue and format-by-thematic-status groups used in this comparison.

## Appendix data

| File | Unit and use |
|---|---|
| [meeting_records.csv.gz](appendix/meeting_records.csv.gz) | One sitting. Links `record_id` to `meeting_num`; contains the word counts and format used in historical comparisons. `attendance_model_record = 1` selects the 9,908 records used for the attendance models at meeting level. Sections 4.4 and 5 use it to combine sittings by meeting number and to classify the adopting sitting (Appendix F.3). |
| [delegation_attendance.csv.gz](appendix/delegation_attendance.csv.gz) | One participating delegation × sitting, including nonmembers. Source of the counts of other senior states and nonmember speakers in Section 4.4 (Appendix F.1). |
| [monthly_attendance.csv.gz](appendix/monthly_attendance.csv.gz) | One member × month, with attendance and presidency indicators. |
| [senior_appearances.csv.gz](appendix/senior_appearances.csv.gz) | One senior representative × sitting. Used to distinguish frequent service from episodic appearances (Appendix B.2). |
| [council_terms.csv](appendix/council_terms.csv) | Country-year membership spells with start and end dates, permanent status and year of term. |
| [speeches.csv.gz](appendix/speeches.csv.gz) | Earlier drafts. One national statement. The 65,091 statements from 1990 onward include role, speaking order, lexical and semantic measures, and topic weights. Another 24,497 earlier statements carry the measures available for the historical comparisons. `gov` indicates senior status. Variables prefixed `z_` use the modern sample as the standardization reference. |
| [speech_matches.csv.gz](appendix/speech_matches.csv.gz) and [speech_topics.csv](appendix/speech_topics.csv) | Earlier drafts. Links from matched comparison groups to `speech_id`, and English labels and leading terms for the 30 fitted topic components (`T00`–`T29`). |
| [speech_resolution.csv.gz](appendix/speech_resolution.csv.gz) | Earlier drafts. One national intervention linked to a resolution. Join `speech_id` to the original intervention and `res_no` to the resolution text. `adopt` marks an adoption record, `chair` a chair speaking nationally, `resolution_similarity` similarity to the resolution, and `peer_similarity` similarity to other interventions in the record. To reproduce the focal-meeting comparison of earlier drafts, restrict to `meeting_num` in the focal meeting file. |
| [case_chronology.csv](appendix/case_chronology.csv) | Events in the three historical case timelines. Separate columns track event date, document date and verified publication date. |

## Reproducing the article estimates

From the directory that contains `code/`, `data/` and `ESM_2.zip`, run the following commands with Python 3.11. Install `numpy`, `pandas`, `scipy`, `linearmodels`, `statsmodels`, `pyhdfe`, `openpyxl`, `requests` and `threadpoolctl` in the Python environment.

```sh
python code/replicate_from_csv.py
python code/estimate_sections45.py
python code/check_participation_ga.py
```

The [replication script](../code/replicate_from_csv.py) reads observations from this folder and estimation code from the companion [Online Resource 2](../ESM_2.zip). It writes CSVs to `replication_results/`. The output includes the Section 3.1 attendance model (Appendix B.1, Table S4; `attendance_A2.csv`, coefficients in probability units), Fig. 1 (`event_profiles.csv`), Fig. 2 (`representatives.csv`), Figs. 3 and 4 (`meeting_adoption.csv`) and Appendix D.4 (`activity_without_product.csv`). It also estimates the decision-timing (Appendix E.1), resolution-authorship (Appendix E.2), consultation (Section 4.2) and preperiod balancing (Appendix D.2) analyses, and the elected-member term and speech-similarity analyses of earlier drafts. The other two scripts estimate Sections 4.4 and 5 (Figs. 5 and 6, Appendix F) and write to `results/`. The intervals in these files are 95% confidence intervals.

## Rebuilding text similarity from the original speeches

| Input | Contents |
|---|---|
| [interventions.csv.gz](text/interventions.csv.gz) | All 129,546 interventions from 1987 through 23 June 2026, in corpus order. The `speech` column preserves the English text used in the analysis. It comes from `speeches_clean.tsv` (UNSC corpus v6.0). The key `speech_id` identifies the intervention, `record_id` the sitting, and `meeting_num` the numbered meeting. Chair, procedural, speaker and membership fields support the original selection and national-capacity rules. This extract preserves literal source flags, including `NULL`. |
| [resolutions.csv.gz](text/resolutions.csv.gz) | The full CR-UNSC text of 2,815 resolutions, keyed by `res_no`, from the 19 August 2026 CSV release. |
| [prior_resolution_links.csv.gz](text/prior_resolution_links.csv.gz) | All 30,484 prior-discussion candidate links in the coauthors’ linked-v2 resolution–meeting file, with `record_id`, `res_no`, `days_before` and the original eligibility flag `use`. Adopted resolutions are linked independently from [adoptions.csv](adoptions.csv). |

From the same directory, run the two commands below to rebuild the TF-IDF measures and use them in the estimates. The first command requires `scikit-learn` in addition to the article dependencies. The release was checked with Python 3.11.9, scikit-learn 1.9.0, NumPy 2.4.6, SciPy 1.17.1 and pandas 3.0.3. Both commands run offline.

```sh
python code/rebuild_text_similarity.py
python code/replicate_from_csv.py --text-results text_results
```

- **Related meetings and chair exclusion (Figs. 1 and 2, Appendices C.2 and D).** The [TF-IDF script](../code/rebuild_text_similarity.py) combines nonprocedural interventions in corpus order within each numbered meeting, including resumed sittings, and fits the vocabulary on all 4,907 comparison documents. For the chair-exclusion check it transforms the remaining focal text with the same vocabulary and compares it to the complete comparison documents. The output includes the float32 cosine matrix with its meeting-number index (`meeting_cosines.npz`, zero diagonal), the 16 quarterly counts for each focal meeting (`meeting_quarters.csv`), and focal-meeting contrasts, 0.15 and 0.20 threshold counts, and elected-chair country participation (`meeting_text_measures.csv`). The pre-1990 text supplies the early comparison windows.
- **Speech, peers and resolutions (earlier drafts).** The speech vocabulary is fitted on all 65,091 eligible non-chair national interventions from 1990 onward. `speech_peers.csv.gz` compares each to the other eligible speeches in the same sitting. For `speech_resolution.csv.gz`, the script also extracts the national-capacity portion of chair interventions. Adoption at the same sitting takes precedence over the nearest eligible prior-discussion link within 180 days, with the lowest resolution number breaking ties. Each linked speech is compared to the selected resolution and to the other non-chair interventions in its sitting. Singleton peers remain missing. The chair classification and segmentation routines are supplied in [chair_classification](../code/chair_classification).

The TF-IDF script checks the derived values, sample keys and missingness against the released analysis tables before writing each stage to `text_results/`. Use `--stage meetings` or `--stage speeches` to run one stage separately. Both text scripts accept `--no-check` to reconstruct the measures without reading existing similarity values.

For the elected-member comparison of earlier drafts, a state counts as having spoken if its delegation intervened at any sitting of the related numbered meeting. The script uses the state, representative and government flags in the original interventions and aggregates over resumptions. This preserves participants in the resumed 2,977th meeting who fall outside the attendance-model sample.

### Embedding similarities (earlier drafts)

The [embedding script](../code/rebuild_embedding_similarity.py) uses the released speech IDs and original text for the 18,858-intervention embedding sample. It encodes consecutive 200-word chunks with a 320-token model limit, averages the normalized vectors weighted by chunk length, and normalizes the speech vector. It compares that vector to the encoded agenda title and, in eligible sittings with a senior intervention and a peer, to the other speech vectors. The script checks both cosine columns and their missingness against [speeches.csv.gz](appendix/speeches.csv.gz).

```sh
python code/rebuild_embedding_similarity.py --cache text_results/vector_cache
```

This optional CPU calculation also requires `torch`, `transformers`, `sentence-transformers` and `huggingface-hub`. The study used the [all-MiniLM-L6-v2 model at revision 1110a243](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41). The script uses the installed model snapshot or downloads that revision on first use. Supply `--model-directory PATH` to use an offline copy. The checked environment used sentence-transformers 3.4.1, transformers 4.57.6 and torch 2.13.0. The cache is optional and permits an interrupted run to resume. For a short raw-text check, add `--record SC02910-01`. Full results are saved to `text_results/speech_embeddings.csv.gz`. A record selection has a separate output file.

### Release validation

Starting from the packaged English texts reproduced the complete 4,907 × 4,907 meeting matrix exactly. All 55,952 focal-meeting quarters and the speech-level TF-IDF measures matched the analysis tables, including missing peer scores. Passing the reconstructed measures into the estimation code reproduced the 36 points and intervals in Fig. 1 and the estimates shown in Figs. 2–4 and Appendix D.4 (Table S13).

For the embedding check, the original-text hashes matched for all 18,858 speeches. We encoded all 2,387 agenda titles, used text-verified existing speech vectors for 18,816 speeches, and encoded the remaining 42 from their text. Both similarity columns matched the released values to within 0.000001. A separate four-speech sitting was also run from text with an empty cache. Running the command with a new cache computes every speech vector.

Reported consultation dates are already measured in the article files. Re-extracting them from the Security Council’s annual reports uses the upstream procedures in Online Resource 2.

Speech and meeting measures use version 6.0 of the UNSC corpus. Cabinet rank also draws on WhoGov and historical officeholder data. [UNSC Meetings and Speeches](https://doi.org/10.7910/DVN/CKPTRB) · [WhoGov](https://doi.org/10.1017/S0003055420000490)

Resolution text and vote dates come from CR-UNSC. The library tables identify meeting outcomes, UN Digital Library draft records identify submitters, and UNSCRA identifies negotiating leads and issue type. The formal-meeting and consultation-day series use the Security Council’s annual reports. [CR-UNSC](https://doi.org/10.5281/zenodo.18771597) · [Library outcome tables](https://research.un.org/en/docs/sc/quick/meetings) · [UN Digital Library](https://digitallibrary.un.org/) · [UNSCRA](https://doi.org/10.1177/00223433251315634) · [Council annual reports](https://main.un.org/securitycouncil/en/content/sc_annual_reports)
