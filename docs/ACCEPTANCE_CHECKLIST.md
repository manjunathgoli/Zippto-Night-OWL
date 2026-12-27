# Acceptance Checklist: Status Against the Specification

Status key: **Done** = implemented and checked. **Partial** = implemented but with a gap noted. **Not done** = not implemented, or not verifiable from this environment.

## Data and analytics

| Item | Status | Evidence / gap |
|---|---|---|
| Original data preserved | Done | Raw CSVs live outside the repo and were never edited (file dates unchanged). The pipeline writes only new files. |
| Data quality documented | Done | `audit/data_quality_summary.csv`; Data Quality page; README section 6 |
| Layered data (raw / staging / curated / reporting) | Partial | Raw is outside the repo, and `data/processed/` holds the curated outputs. There is no separate staging layer. |
| Duplicates handled correctly | Done | `audit/duplicate_orders_audit.csv` has order ID, group size, status, kept and removed records, differing fields and the removal reason |
| City spellings standardised | Done | `audit/city_mapping_audit.csv` maps all 13 raw variants to 4 cities |
| UTC and IST handled correctly | Done | Timestamps ending in `Z` are converted to IST. Raw timestamp counts are kept. Tests cover night and day classification. |
| Test orders excluded, counted by status | Partial | Excluded, with counts: 917 raw rows, 900 unique after de-duplication. The split by status is in this checklist only: raw test rows are 886 DELIVERED and 31 CANCELLED. The pipeline summary does not yet record the split. |
| Refunds linked to original orders | Done | `fact_refunds` carries the original order ID, city, date, hour and experiment group. Tests in `tests/test_refunds.py`. |
| Delivered-order population defined | Done | README section 7 |
| All 12 questions answered | Done | README table; `reports/final_report.pdf`; `sql/02_business_questions.sql` |
| SQL and notebook included | Done | `sql/00`–`04`; `notebooks/01`–`05` |
| Results reconciled | Done | 23 checks in `reports/reconciliation_audit.csv` (all pass) |

## Financial analysis

| Item | Status | Evidence / gap |
|---|---|---|
| Goods margin correct | Done | 22% of (GMV − discount + signed refunds). Refund treatment is documented, and the spec's literal pre-refund figure is reported alongside it. |
| Delivery fee treatment documented | Done | Walkthrough section 2 |
| Rider cost correct | Done | Hourly rider cost from `cost_rider_by_hour.csv` |
| Packaging cost correct | Done | ₹7 per delivered order |
| Night store costs included | Done | ₹2,300 per store per night |
| Zero-order store-nights included | Done | 896 store-nights in the full calendar. Every one has orders in this data, so stranded cost is ₹0. Tests in `tests/test_store_nights.py`. |
| Contribution margin reconciled | Done | Unit-economics tests and reconciliation checks R8, R11 |
| Financial assumptions documented | Done | README sections 5 and 7; walkthrough |

## Experiment

| Item | Status | Evidence / gap |
|---|---|---|
| Correct assignment population | Done | 42,000 assigned users (21,098 free delivery, 20,902 control) |
| Intention-to-treat | Done | Denominator is all assigned users. Tested in `tests/test_experiment.py`. |
| Zero-order customers included | Done | Tested by recomputing night orders per user from raw |
| Randomisation checked | Done | Sample ratio mismatch p = 0.34 (no mismatch). Covariates below SMD 0.1, but signup age differs (p = 0.009). |
| Lift calculated correctly | Done | Tested |
| Confidence intervals | Done | Customer-level bootstrap, 5,000 resamples, seed 42. Every outcome has a CI, and tests check they contain the estimate. |
| Statistical significance | Done | p-values reported; Holm-adjusted for secondary outcomes |
| Novelty analysis | Done | Weekly lift falls from +36.6% (W1) to −0.03% (W8) |
| Profitability impact | Done | Contribution margin per assigned user: −₹14.44 (95% CI −₹20.53 to −₹8.52) |

## Product and UI/UX

| Item | Status | Evidence / gap |
|---|---|---|
| Premium design | Partial | Colours follow the spec palette. Layout changes were made (equal-height cards, aligned panels). No full visual redesign. |
| Clear navigation | Done | Nine pages (the spec lists eight; the Data Explorer is the extra one) |
| Executive overview | Done | Page 1 |
| Night vs day, city, profitability, customers, experiment, data quality, recommendations | Done | Pages 2–8 |
| Plain-English explanations | Partial | Glossary and plain labels. Some chart titles are still technical (e.g. "Hourly GMV distribution"). |
| Question-style chart titles | Not done | The spec asks each chart to answer one question. This was not rewritten across all 26 charts. |
| Interactive filters | Done | Date, city, time of day, hour band, experiment group, reset. Tested in Streamlit's test harness for each group. |
| Drill-downs | Done | City → week and store detail on City Performance |
| Responsive layout | Partial | Responsive CSS exists. Not checked on a phone-sized screen. |
| Empty states | Done | `empty_state` component |
| Loading indicators | Done | Spinner on first load; data cached |
| Consistent ₹ and % formatting | Done | `fmt_inr`, `fmt_pct` used across pages |
| Every page visually inspected | Not done | Every page renders with no errors in Streamlit's test harness. Nobody has looked at them in a browser from this environment. |
| Dashboard numbers match analytics | Done | Dashboard reads the same result files; the recommendations page now computes its figures |

## Engineering

| Item | Status | Evidence / gap |
|---|---|---|
| Modular code | Partial | Separate modules for cleaning, economics, experiment, forecast, validation and dashboard. The package is flat (`src/`), not split into the spec's subfolders. |
| Caching | Done | `st.cache_data` on data loading |
| Tests | Done | 47 tests across data quality, metrics, unit economics, store-nights, refunds, experiment and dashboard pages |
| Reproducible pipeline | Done | `python -m src.run_pipeline` |
| Dependencies justified | Done | `requirements.txt` |

## Business communication

| Item | Status | Evidence / gap |
|---|---|---|
| Executive report | Done | `reports/final_report.pdf` (14 pages with the memo as the last page) |
| One-page CFO memo | Done | `reports/cfo_memo.pdf`. Checked: one page. |
| Evidence-backed recommendations | Done | Recommendations page, memo, README |
| Risks and limitations | Done | README section 8; memo section 4 |
| AI usage reflection | Done | `docs/AI_JUDGMENT.md` (includes five real mistakes made during this project) |
| Walkthrough prepared | Done | `WALKTHROUGH_PREPARATION.md` (corrected in this round) |

## Submission

| Item | Status | Evidence / gap |
|---|---|---|
| Public GitHub repository | Done | `manjunathgoli/Zippto-Night-OWL` is readable without login |
| Public report link | Done | Links in `reports/SUBMISSION_REPORT.md` (GitHub-hosted PDFs) |
| Live dashboard link | **Not done (needs you)** | `https://zippto-night-owlapp.streamlit.app/` redirects to a sign-in page, so the app is probably private. Set it to public in Streamlit sharing settings. |
| Analytical code (SQL or notebook) | Done | `sql/` and `notebooks/` |
| All links tested | Partial | GitHub links were checked. The live dashboard link was not, because it redirects to sign-in. |
| No exposed secrets | Done | `.env` and secrets files are git-ignored. `.env.example` has no real keys. |
| No prohibited data disclosure | Partial | `data/processed/dim_customers.parquet` holds customer IDs and signup dates from the supplied dataset. Decide whether to keep it public. |

## Open items, in priority order

1. **Make the Streamlit app public** and open it in a private window (you).
2. **Decide on `dim_customers.parquet`** (keep, or remove and use the orders table instead).
3. **Rewrite chart titles as questions** across the dashboard (not started).
4. **Add a status-split record for test orders** to the pipeline summary (the numbers are in this file).
5. **Check the dashboard in a browser** on desktop and phone-sized screens.
6. **Confirm the deadline** on the portal (rules say 26 Dec 11:59 PM IST).
