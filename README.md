# Replication materials for *Sealing, not steering: Why governments send ministers to chair the UN Security Council*

Anonymous replication package, 1 December 2026. It contains the data, the analysis code and the outputs behind every
estimate reported in the article and in Online Resource 1 (the appendix).

## Layout

| Path | Contents |
|---|---|
| `data.zip.001`, `data.zip.002`, … | The analysis data (UTF-8 CSV, some gzip-compressed), as one zip archive split into parts under 24 MB. `data.zip.sha256` holds the checksum of the joined archive. Extracting it creates `data/`. |
| [`data_README.md`](data_README.md) | Description of every data file, unit and key (also included as `data/README.md`). |
| `code/` | Estimation, figure and text-reconstruction scripts (listed below). |
| `ESM_2.zip` | Online Resource 2. `code/replicate_from_csv.py` reads its estimation modules (`revisions/`) directly from this archive, so keep it in this directory under this name. It also holds the archived upstream pipeline that built the data from the speech corpus. |
| `replication_results/`, `results/` | Outputs of the estimation scripts as used in the article. A rerun reproduces these files byte for byte. |
| `sources/exhibits.json` | Values plotted in Figs. 2–6. |
| `figures/` | Figs. 1–6 as submitted. |

## Requirements

Python 3.11 with `numpy`, `pandas`, `scipy`, `statsmodels`, `linearmodels`, `pyhdfe`, `threadpoolctl` and `matplotlib`.
Rebuilding the text measures also requires `scikit-learn`; the optional embedding check requires `torch`,
`transformers`, `sentence-transformers` and `huggingface-hub` (versions in `data_README.md`). Everything runs offline
on a standard CPU; the three estimation scripts take about a minute together.

## Reproducing the article

First rebuild `data/` from the split archive (this checks the checksum and extracts the data):

```sh
python code/join_data.py
```

Alternatively, open `data.zip.001` with 7-Zip, or join the parts manually (`cat data.zip.0* > data.zip` on macOS or
Linux; `copy /b data.zip.001+data.zip.002+… data.zip` on Windows) and extract `data.zip` here.

Then run from this directory:

```sh
python code/replicate_from_csv.py      # Sections 3.1 and 4.1-4.3 -> replication_results/
python code/estimate_sections45.py     # Sections 4.4 and 5        -> results/
python code/check_participation_ga.py  # Section 4.4, general-debate check -> results/participation_ga*.csv
python code/build_result_figures.py    # Figs. 2-6 from sources/exhibits.json -> figures/
```

`code/build_exhibits.py` documents how `sources/exhibits.json` was assembled; it takes the values of Figs. 2 and 3
from an archived earlier draft that is not part of this package, and `replicate_from_csv.py` reproduces those values.
Fig. 1 plots the quarter-specific estimates in `replication_results/event_profiles.csv` (rows `all_q*`, and
`res_q*` / `no_res_q*` for panel B).

To rebuild the text-similarity measures from the original interventions and use them in the estimates:

```sh
python code/rebuild_text_similarity.py
python code/replicate_from_csv.py --text-results text_results
```

`code/chair_classification/` holds the chair classification and national-statement segmentation routines used by
the text script. `code/apply_speaker_update_20261127.py` records the 27 November 2026 correction of six cells in the
data (see `data_README.md`); it reads the upstream speech corpus and is not needed to reproduce the estimates.

## Where each result comes from

| Result | File |
|---|---|
| Section 3.1 attendance model (Appendix B.1, Table S4) | `replication_results/attendance_A2.csv` |
| Fig. 1 and Section 4.1 summary contrasts | `replication_results/event_profiles.csv`, `replication_results/meeting_estimates.csv` |
| Fig. 2 (premeeting rise by role; Appendix D.1, Table S10) | `replication_results/representatives.csv` |
| Entropy balancing (Appendix D.2, Table S11) | `replication_results/held_out.csv` |
| Chair's words removed (Appendix D.3, Table S12) | `replication_results/chair_text.csv` |
| Annual-report series and consultations (Appendix D.4, Tables S13–S14; Section 4.2) | `replication_results/activity_without_product.csv`, `replication_results/meeting_estimates.csv` |
| Fig. 3 and Section 4.2 adoption | `replication_results/meeting_adoption.csv` |
| Adjacent days (Section 4.2; Appendix E.1, Table S15) | `replication_results/adoption_timing.csv` |
| Fig. 4 and Section 4.3 submitters and UNSCRA leads | `replication_results/meeting_adoption.csv` |
| UNSCRA leads by chair type (Appendix E.2, Table S16) | `replication_results/resolution_characteristics.csv`, `lead_presidency.csv`, `submission_benchmark.csv` |
| Fig. 5 and Section 4.4 (Appendix F.1, Table S17) | `results/estimates.csv` (models `participation_*`, `member_floor*`), `results/participation_*.csv`, `results/member_floor_counts.csv` |
| Fig. 6 and Section 5 (Appendix F.2–F.3, Tables S18–S19) | `results/estimates.csv` (models `cite_*`, `adoption_setting`, `report_split`), `results/citation_*.csv`, `results/resolution_followup.csv` |

All intervals are 95 percent. Section 3.2 of the article gives the default clustering (presiding country);
Sections 4.2, 4.4 and 5.1 and the figure captions state where a comparison clusters differently. Appendix B.2 and
C.3 (historical periods) come from the archived upstream pipeline in `ESM_2.zip` (`analysis2/output/era/`).

## Labels in `replication_results/`

The archived estimation modules write some sample and outcome labels in Japanese. English equivalents:

- `meeting_adoption.csv`, column `sample`: 全期間・UNDL提出国 full period, submitters from UN Digital Library records
  (Figs. 3–4); 2008–2023・UNSCRA交渉主導国 2008–2023, UNSCRA negotiating leads (Fig. 4); 1990–2023・UNDL提出国 /
  1990–2023・Knapp提出国 1990–2023, submitters from the Digital Library / from UNSCRA; 図書館掲載会合のみ・UNDL提出国
  meetings listed in the library tables only; 図書館掲載会合・採決 library-listed meetings, voting outcomes; 全焦点会合
  all focal meetings; 当日決議あり / 当日決議なし resolution adopted / not adopted at the meeting.
- `meeting_adoption.csv`, column `outcome`: 決議または議長声明 resolution or presidential statement; 全決議 any
  resolution; 議長声明のみ presidential statement only; 議長国を確認 presiding state among submitters (leads); 他のみ確認
  other submitters (leads) only; 記載不明 submitter (lead) unknown; 議長国－他（差の検定） presiding state minus other
  only (difference); 類似会合数の前後差（対数） change in log(1 + related meetings), 730 days after minus before; 票数記載
  vote recorded; 反対・棄権票記載 negative votes or abstentions recorded; 拒否権（修正案等含む） veto, including
  amendments; 草案否決等 draft rejected or not adopted.
- `resolution_characteristics.csv`, `lead_presidency.csv`, `submission_benchmark.csv`, `speech_resolution.csv`:
  閣僚等 senior chairs; その他 other chairs; 全採択標本 all adopted resolutions; 原稿の焦点会合 focal meetings of the
  manuscript; 分野別決議 thematic resolutions; 主導国不明 lead unknown; 記載提出者数の中央値 median number of listed
  submitters; 議長国が主導と特定／全決議 presiding state identified as lead / all resolutions; 議長国が主導／主導国判明
  presiding state lead / resolutions with an identified lead; 当日現職の非常任理事国 elected members serving on the
  date; 常任5か国を除く excluding the five permanent members; 主導国すべて all lead countries; 任期表 term table;
  共著者の年次理事国表 alternative annual membership table; 先行討議 prior discussions; 採択当日 adoption day; 全記録 all
  records; 両方 both; 議長を除く excluding the chair; 議長の自国発言を含む including the chair's national statements;
  他発言との近さも調整 also adjusting for similarity to other interventions.

## Not included

The prepared speech corpus, cabinet rosters and other upstream inputs listed in `README_archived_20261114.txt` inside
`ESM_2.zip`, and the scripts used only to typeset the manuscript and appendix. The speech corpus is public: The UNSC
Meetings and Speeches, version 6.0 (https://doi.org/10.7910/DVN/CKPTRB).

## Sources

Speech and meeting records: The UNSC Meetings and Speeches v6.0. Cabinet rank: WhoGov and historical officeholder
records. Resolution texts and vote dates: CR-UNSC (https://doi.org/10.5281/zenodo.18771597). Meeting outcomes: Dag
Hammarskjöld Library meetings and outcomes tables. Draft submitters: UN Digital Library. Negotiating leads: UNSCRA.
Formal meeting and consultation days: annual reports of the Security Council. Full citations are in the article's
reference list and in `data_README.md`.
