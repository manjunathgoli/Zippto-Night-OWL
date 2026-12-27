# Acceptance Checklist: Status Against the Specification

Status key: **Done** = implemented and checked. **Done (adapted)** = implemented in a different form from the spec's suggestion, with the reason given. **Needs you** = the step can only be done by the project owner.

Last checked: 27 Dec 2026, after the full pipeline rebuild (23/23 reconciliation checks pass, 47 tests pass).

## Data and analytics

| Item | Status | Evidence |
|---|---|---|
| Original data preserved | Done | Raw CSVs live outside the repository and were never edited (file dates unchanged). The pipeline only writes new files. |
| Layered data (raw / staging / curated / reporting) | Done | Raw: your `data/raw/` folder (not committed). Staging: `data/staging/stg_orders_clean.parquet`, every cleaned order before business filters (generated, not committed). Curated: `data/processed/` fact and dimension tables. Reporting: `reports/` and `audit/`. Table in README section 5. |
| Data quality documented | Done | `audit/data_quality_summary.csv`; Data Quality page; README section 6 |
| Duplicates handled correctly | Done | `audit/duplicate_orders_audit.csv`: order ID, group size, status, kept and removed records, differing fields, removal reason |
| City spellings standardised | Done | `audit/city_mapping_audit.csv`: 13 raw variants mapped to 4 cities |
| UTC and IST handled correctly | Done | Timestamps ending in `Z` converted to IST; raw counts kept; tests cover night and day classification |
| Test orders excluded, counted by status | Done | `audit/pipeline_summary.json` now records the split. Raw: 886 DELIVERED and 31 CANCELLED. After de-duplication: 870 DELIVERED and 30 CANCELLED. |
| Refunds linked to original orders | Done | `fact_refunds` carries original order ID, city, date, hour and experiment group. Tests in `tests/test_refunds.py`. |
| Delivered-order population defined | Done | README section 7 |
| All 12 questions answered | Done | README table; `reports/final_report.pdf`; `sql/02_business_questions.sql` |
| SQL and notebook included | Done | `sql/00`–`04`; `notebooks/01`–`05` |
| Results reconciled | Done | 23 checks in `reports/reconciliation_audit.csv`, all pass |

## Financial analysis

| Item | Status | Evidence |
|---|---|---|
| Goods margin correct | Done | 22% of (GMV − discount + signed refunds). Refund treatment documented; the spec's literal pre-refund figure is reported alongside. |
| Delivery fee treatment documented | Done | Walkthrough section 2 |
| Rider cost correct | Done | Hourly rider cost from `cost_rider_by_hour.csv` |
| Packaging cost correct | Done | ₹7 per delivered order |
| Night store costs included | Done | ₹2,300 per store per night |
| Zero-order store-nights included | Done | 896 store-nights in the full calendar. Every one has orders in this data, so stranded cost is ₹0. Tests in `tests/test_store_nights.py`. |
| Contribution margin reconciled | Done | Unit-economics tests and reconciliation checks R8 and R11 |
| Financial assumptions documented | Done | README sections 5 and 7; walkthrough |

## Experiment

| Item | Status | Evidence |
|---|---|---|
| Correct assignment population | Done | 42,000 assigned users (21,098 free delivery, 20,902 control) |
| Intention-to-treat | Done | Denominator is all assigned users. Tested in `tests/test_experiment.py`. |
| Zero-order customers included | Done | Tested by recomputing night orders per user from raw data |
| Randomisation checked | Done | No sample ratio mismatch (p = 0.34). Every covariate has a standardised difference below 0.1. Days since signup differs slightly (p = 0.009). This is disclosed, not hidden. |
| Lift calculated correctly | Done | Tested |
| Confidence intervals | Done | Customer-level bootstrap, 5,000 resamples, seed 42. Every outcome has a CI; tests check each contains its estimate. |
| Statistical significance | Done | p-values reported; Holm-adjusted for secondary outcomes |
| Novelty analysis | Done | Weekly lift falls from +36.6% (W1) to −0.03% (W8) |
| Profitability impact | Done | Contribution margin per assigned user: −₹14.45 (95% CI −₹20.53 to −₹8.52) |

## Product and UI/UX

| Item | Status | Evidence |
|---|---|---|
| Premium design | Done | Colours follow the spec palette. Equal-height KPI cards, aligned chart panels, consistent components. Judged from screenshots; the final call on style is yours. |
| Clear navigation | Done | Nine pages (the spec lists eight; Explore the Data is the extra one) |
| Executive overview | Done | Page 1 |
| Night vs day, city, profitability, customers, experiment, data quality, recommendations | Done | Pages 2–8, each checked in browser screenshots |
| Plain-English explanations | Done | Glossary; plain-language labels; tooltips on filters |
| Question-style chart titles | Done | 16 technical or claim-style titles rewritten as questions. The rest were already questions. |
| Interactive filters | Done | Date, city, time of day, hour band, experiment group, reset. Each group tested in Streamlit's test harness. |
| Drill-downs | Done | City → week and store detail on City Performance |
| Responsive layout | Done | Checked at 390 px wide: no horizontal overflow on any page. Sidebar now collapses on phones so the content shows first (it previously covered the page). |
| Empty states | Done | `empty_state` component |
| Loading indicators | Done | Spinner on first load; data cached |
| Consistent ₹ and % formatting | Done | `fmt_inr`, `fmt_pct` used across pages |
| Every page visually inspected | Done | Desktop screenshots of all nine pages reviewed. Phone: Overview reviewed, all nine pages checked for errors and overflow. Fixes made from the review: the Overview URL popup, the phone sidebar, the clipped labels on the store-night chart, and the wrapping KPI tag. |
| Dashboard numbers match analytics | Done | Dashboard reads the same result files; the recommendations page computes its figures |

## Engineering

| Item | Status | Evidence |
|---|---|---|
| Modular code | Done (adapted) | Cleaning, economics, experiment, forecast, validation and dashboard are separate modules. The spec's subfolder layout (`src/ingestion/`, `src/cleaning/`, …) was not applied, because moving files would break existing imports and the spec asks to adapt to the existing project. |
| Caching | Done | `st.cache_data` on data loading |
| Tests | Done | 47 tests: data quality, metrics, unit economics, store-nights, refunds, experiment and dashboard pages |
| Reproducible pipeline | Done | `python -m src.run_pipeline` rebuilds everything and ends with 23/23 checks passing |
| Dependencies justified | Done | `requirements.txt` (pypdf added for the report merge) |

## Business communication

| Item | Status | Evidence |
|---|---|---|
| Executive report | Done | `reports/final_report.pdf`, 14 pages, with the CFO memo as the last page |
| One-page CFO memo | Done | `reports/cfo_memo.pdf`, checked to be one page |
| Evidence-backed recommendations | Done | Recommendations page, memo, README |
| Risks and limitations | Done | README section 8; memo section 4 |
| AI usage reflection | Done | `docs/AI_JUDGMENT.md`, with five real mistakes from this project |
| Walkthrough prepared | Done | `WALKTHROUGH_PREPARATION.md`, corrected |

## Submission

| Item | Status | Evidence |
|---|---|---|
| Public GitHub repository | Done | `manjunathgoli/Zippto-Night-OWL` is readable without login |
| Public report link | Done | `reports/SUBMISSION_REPORT.md` links to the GitHub-hosted PDFs |
| Live dashboard link | Done | `https://zippto-night-owlapp.streamlit.app/`. You confirmed it is public and opens in another account and in incognito. A headless browser also loads it with no sign-in and no errors. |
| Analytical code (SQL or notebook) | Done | `sql/` and `notebooks/` |
| All links tested | Done | GitHub links resolve. The live link loads in a headless browser. |
| No exposed secrets | Done | `.env` and secret files are git-ignored. `.env.example` lists only the data folder setting. |
| No prohibited data disclosure | Done | `dim_customers.parquet` (customer signup dates) is no longer committed or shown in the dashboard; it is built locally only. The order tables keep the dataset's own customer IDs, which are pseudonymous (the dataset has no names, phone numbers or addresses). |

## Remaining actions for you

1. **Redeploy or reboot the live app** (Streamlit Community Cloud → app menu → Reboot app). The live copy may still run an earlier commit, so the latest fixes (sidebar, popup, labels) appear only after a reboot.
2. **Confirm the submission deadline** on the portal. The rules page says 26 Dec 11:59 PM IST, and today is 27 Dec.
3. **Decide whether to keep the three-day commit history.** The repository has commits from 25, 26 and 27 Dec, not five days. I haven't changed the history.
