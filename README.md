# Zippto Night Owl — Business Analytics & Experimentation

An end-to-end, reproducible analytics submission evaluating Zippto's midnight-to-4 AM delivery launch (`zippto_night_owl_v1.1`: **340,249 raw rows → 316,981 clean delivered orders**, 16 weeks, 42,000 experiment users).

> **Executive Verdict: Continue with Modifications**  
> Night delivery loses **₹7.15 Lakh** in 8-week contribution margin (**-₹24.36/order** post-refund vs Day **+₹94.88/order**).  
> **78%** of total losses come from **Gurugram & Hyderabad** (~23 orders/store-night vs 50.1 needed to break even), and the **free-delivery subsidy** (+14.85% headline lift) is a **novelty effect that decays from +36.57% (W1) to -0.03% (W8, p = 0.994)** while destroying **-₹14.44 CM/user**.  
> **Action:** Reinstate the ₹25 night fee and pause GUR & HYD; Bengaluru & Mumbai turn **+₹98K CM positive (+₹5.15/order)** at current volumes (hypothetical scenario), or **+₹6.13L** with 2-hub consolidation per city.

---

## Quick Links & Deliverables

| Deliverable | Path / Location | Status |
|---|---|---|
| One-Page CFO Decision Memo | [`reports/cfo_memo.pdf`](reports/cfo_memo.pdf) | Generated (1 page, visually verified) |
| Complete Business & Technical Report | [`reports/final_report.pdf`](reports/final_report.pdf) | Generated (13 pages, visually verified) |
| Interactive Streamlit Dashboard | [`dashboard/app.py`](dashboard/app.py) | Tested locally (0 exceptions across all 6 pages) |
| Live Public Dashboard URL | *Pending deployment — see Deployment Guide below* | Ready for Streamlit Community Cloud |
| Public GitHub Repository | *Pending user auth/push — see Publishing Guide below* | Local repo ready |
| Interview Walkthrough Guide | [`WALKTHROUGH_PREPARATION.md`](WALKTHROUGH_PREPARATION.md) | Complete |
| Reproducible DuckDB SQL Layer | [`sql/`](sql/) (`01`–`04` scripts) | Executed (26 queries) |
| Automated Validation Tests | [`tests/`](tests/) + [`reports/reconciliation_audit.csv`](reports/reconciliation_audit.csv) | **23/23 Reconciliation Checks PASS** |

---

## All 12 Mandatory Business Questions (Exact DuckDB SQL Answers)

Definitions: **Night** = `00:00 ≤ order_time < 04:00 IST` (after UTC→IST conversion); **Since launch** = `≥ 28 Sep 2026 00:00 IST` (W9–W16); cleaned delivered orders only.

| # | Question | Verified Result |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** (143,255 pre-launch + 173,726 post-launch) |
| **Q2** | Net GMV (GMV − Refunds) by city since launch, ranked | 1. **Bengaluru** ₹3,21,23,772 · 2. **Mumbai** ₹2,91,64,027 · 3. **Gurugram** ₹1,70,17,373 · 4. **Hyderabad** ₹1,68,15,853 |
| **Q3** | Share of orders since launch that are night (%) | **16.89%** (29,343 / 173,726) |
| **Q4** | Average order value (gross GMV) since launch | Night **₹475.08** · Day **₹575.30** |
| **Q5** | On-time % since launch (`delivered ≤ promised`) | Night **80.31%** (15-min SLA) · Day **66.58%** (10-min SLA) |
| **Q6** | Contribution margin / order since launch | Night **-₹24.36** (pre-refund -₹21.52) · Day **+₹94.88** (pre-refund +₹97.17) |
| **Q7** | City with most negative CM per night order | **Hyderabad (-₹54.67/order; -₹2,76,700 total)** |
| **Q8** | Night repeat rate (≥2 / ≥1 night buyers) | **85.72%** (7,687 / 8,968 customers) |
| **Q9** | Refund rate (refunded GMV / gross GMV) | Night **2.72%** · Day **1.81%** |
| **Q10** | Duplicate order rows removed | **3,702** (3,477 DEL + 123 REF + 102 CAN; 0 conflicts post-norm) |
| **Q11** | Raw rows stamped in UTC (`legacy_pos` / `Z`) | **102,224** |
| **Q12** | Experiment: night orders/assigned user & % lift | Free Delivery **0.7467** vs Control **0.6501** (**+14.85% lift**, p = 1.66e-10; decays to **-0.03%** by W8) |

---

## Architecture & Workflow

```
Raw CSV/JSON (v1.1)
   │
   ▼
src/data_cleaning.py ──► audit/*.csv & pipeline_summary.json
   │                      (UTC→IST, 13→4 cities, dedup audit, -R refunds, 896 store-night calendar)
   ▼
DuckDB (zippto.duckdb) + Parquet (star schema: fact_orders, fact_refunds, fact_store_nights, dims)
   ├──► sql/01..04_*.sql (src/sql_runner.py) ──► reports/sql_results.json
   ├──► src/unit_economics.py                ──► reports/unit_economics_results.json
   ├──► src/experiment_analysis.py           ──► reports/experiment_results.json
   ├──► src/forecasting.py                   ──► reports/forecast_results.json
   ├──► src/validation.py                    ──► reports/reconciliation_audit.{json,csv} (23/23 PASS)
   ├──► src/generate_charts.py & reports.py  ──► reports/cfo_memo.pdf & final_report.pdf
   └──► dashboard/app.py (Streamlit + Plotly) + src/ask_data.py (safe SQL templates)
```

---

## Data Quality Highlights

- **340,249 raw rows → 336,547** after removing **3,702** deterministic cross-system duplicates (`0` attribute conflicts post-normalization).
- **→ 335,647** after removing **900** unique test orders (`917` raw `C_TEST_QA` rows; eliminates all `163` `discount > gmv` anomalies).
- **→ 316,981 DELIVERED**, **10,005 REFUNDED** (linked to original orders via `-R` suffix; **4,303** cross night/day boundary due to +6h lag), **8,661 CANCELLED**.
- **17,710** `legacy_pos` rows flip between Night and Day after converting UTC → `Asia/Kolkata`.

---

## Technology Stack

- **Data & SQL:** Python 3.12, Pandas, NumPy, DuckDB (native Parquet + SQL engine)
- **Statistics & Forecasting:** SciPy (z-test, χ², Welch t-test, L-BFGS-B exponential smoothing), customer-level bootstrap (`B = 5,000`, `seed = 42`), Scikit-learn
- **Dashboard & BI:** Streamlit, Plotly (6 interactive pages, 5 global filters, drill-down, safe Ask-the-Data SQL templates)
- **Reporting & QA:** Matplotlib (200-DPI charts), ReportLab (`DejaVuSans` TTF for `₹` rendering), Pytest

---

## Local Setup & Reproduction

```bash
# 1. Clone and enter repository
git clone https://github.com/<your-username>/zippto-night-owl-analytics.git
cd zippto-night-owl-analytics

# 2. Create virtual environment & install dependencies
python -m venv .venv
.venv\Scripts\activate      # Windows  (or: source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt

# 3. Download dataset into data/raw/ (see data/README.md)
#    https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip

# 4. Run full end-to-end pipeline + charts + PDF reports + tests
python -m src.run_pipeline
python -m src.generate_charts
python -m src.generate_reports
pytest -v

# 5. Launch interactive dashboard
streamlit run dashboard/app.py
```

---

## Publishing to GitHub & Deploying Live Dashboard

1. **Create public GitHub repo** named `zippto-night-owl-analytics` on GitHub.
2. Push this local repository:
   ```bash
   git remote add origin https://github.com/<your-username>/zippto-night-owl-analytics.git
   git push -u origin main
   ```
3. **Deploy to Streamlit Community Cloud:**
   - Sign in at https://share.streamlit.io → *New app* → select repo `zippto-night-owl-analytics`, branch `main`, main file `dashboard/app.py`.
   - Note: Since raw CSVs are excluded from Git for data-redistribution hygiene, add a small startup download hook OR host the processed Parquet/DuckDB artifacts privately via Streamlit Secrets (`ZIPPTO_DATA_DIR`).
