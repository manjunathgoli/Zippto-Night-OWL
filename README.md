# Zippto Night Owl: Should Zippto Keep Midnight Delivery?

An end-to-end analytics project that answers one business question with data: **is Zippto's midnight-to-4 AM grocery delivery (Night Owl) making money, and should it continue?**

It covers data cleaning, unit economics, a randomised experiment, forecasting, an interactive dashboard, and a CFO memo. Every number in the dashboard comes from code in this repository, and every table can be downloaded.

---

## 1. What this project is for

Zippto launched night delivery (00:00–04:00 IST) in four cities on **28 September 2026**. Two teams disagree:

- **The CFO** says night delivery burns cash.
- **The Growth team** says it builds customer habits and long-term value.

This project tests both claims against the data instead of taking either side.

**Who it is for**

- **Leadership** who need a decision: continue, change, or stop.
- **Analysts** who want to see how the numbers were produced and check them.
- **Anyone new to the project** who wants to look at the results without installing anything (see section 4).

---

## 2. What it solves: the answer in plain English

All numbers cover the eight post-launch weeks (28 Sep – 22 Nov 2026) and cleaned, delivered orders only.

| Question | Answer from the data |
|---|---|
| Does night delivery make money? | **No, not after fixed costs.** Night orders lose **₹6.32 lakh** in contribution margin (**−₹21.52 per order**). Day orders earn **+₹97.17 per order**. |
| Is it profitable before fixed costs? | **Yes, slightly.** Before the ₹2,300 nightly store cost, a night order earns **+₹48.71**. |
| Where is the loss? | **Gurugram and Hyderabad** (about 23 orders per store-night, against about 47 needed to cover the fixed cost). Together they account for about **84%** of the night loss. |
| Does free delivery help? | It lifts night orders per user (**+14.9% over eight weeks**), but the lift **fades from +36.6% in week 1 to about 0% in week 8**. Over the same period it leaves each user **₹14.16 worse off** in contribution margin. |
| Does night delivery create habits? | Night buyers repeat often: **85.7%** of night buyers ordered at least twice. But they buy the same amount during the day as other customers, so there is no sign of a daytime spillover. |
| What should Zippto do? | **Optimise before expanding.** Stop the blanket free delivery, test a ₹25 fee first, and review Gurugram and Hyderabad. Do not expand night delivery yet. |

**Important limits**

- **Contribution margin is not company profit.** It excludes salaries, technology, marketing and other overheads.
- **The experiment ran for eight weeks**, and the free-delivery effect was still fading at the end. A longer test is needed before a permanent decision.
- **The "₹25 fee would fix it" scenario depends on assumptions.** The best case (no drop in orders) gives +₹1.54 lakh for Bengaluru and Mumbai. If orders fall by 10%, the same cities still make about ₹35K. Treat it as a test to run, not a settled result.

---

## 3. What is in the dashboard

The dashboard has nine pages. Global filters at the top (date, city, time of day, hour band, experiment group) update every chart and table. **Reset all filters** clears them.

| Page | What it answers |
|---|---|
| **Overview** | Headline KPIs and trends for orders, GMV and margin. |
| **Night vs Day** | How night and day orders compare on value, margin, on-time delivery and refunds. |
| **City Performance** | Which city and hour make or lose money, with a city × hour heatmap. |
| **Profitability** | The margin waterfall from revenue to contribution margin, plus fixed store costs and what-if scenarios. |
| **Customer Behaviour** | Repeat rates, order frequency, and cohorts. |
| **Free Delivery Experiment** | Treatment vs control, randomisation checks, confidence intervals and the weekly novelty effect. |
| **Data Quality** | What was cleaned, how many rows were removed and why, and the reconciliation checks. |
| **Business Recommendations** | The decision, the action plan, a 4-week demand forecast, and quick SQL questions. |
| **Explore the Data** | Every cleaned table and audit file, with a quality profile and CSV download. |

**Every chart has a "View the data behind this chart" panel**, and every table can be searched, sorted and downloaded as CSV. This lets you check any number on screen against the underlying rows.

---

## 4. Start here: step-by-step for beginners

You do not need to know Python to read the results. Pick the option that fits.

### Option A: Read the results (no installation)

1. Open the live dashboard: **https://zippto-night-owlapp.streamlit.app/**
2. Start on **Overview**, then **Business Recommendations** for the decision.
3. Open any chart's **View the data behind this chart** panel to see its numbers.
4. Open **Explore the Data** to browse the cleaned orders, download any table, and read the quality profile.
5. Read **PDF reports** in the `reports/` folder: `cfo_memo.pdf` (one page) and `final_report.pdf` (the full write-up).

### Option B: Run the dashboard on your own computer (Windows)

You need **Python 3.12** (recommended; the project is tested on it) and about 1 GB of free disk space.

1. **Get the code.** Download or clone the repository:
   ```powershell
   git clone https://github.com/manjunathgoli/Zippto-Night-OWL.git
   cd Zippto-Night-OWL
   ```
2. **Create an environment and install the packages:**
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Start the dashboard:**
   ```powershell
   streamlit run dashboard/app.py
   ```
   Your browser opens at `http://localhost:8501`.

The processed data is already in the repository (`data/processed/*.parquet`), so **you do not need the raw dataset to run the dashboard**.

To stop the dashboard, press `Ctrl+C` in the terminal.

### Option C: Check that everything works (tests)

```powershell
.venv\Scripts\activate
pytest -q
```

You should see all tests pass (56 at the time of writing). The tests check data cleaning, the metric calculations, the unit economics, the store-night rules, and that every dashboard page loads without errors.

### Option D: Rebuild everything from the raw data

Only needed if you want to regenerate the analysis from scratch.

1. Download the assignment dataset: https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip
2. Extract the CSV and JSON files into `data/raw/`. Or set `ZIPPTO_DATA_DIR` to the folder that holds them.
3. Run the pipeline in order:
   ```powershell
   python -m src.run_pipeline
   python -m src.generate_charts
   python -m src.generate_reports
   ```
4. Check the results with `pytest -q`, then start the dashboard as in Option B.

Raw data is not stored in this repository, because the dataset is not ours to redistribute.

---

## 5. How the analysis works (workflow)

```
Raw CSV / JSON  (data/raw, not in git)
   │
   ▼  src/data_cleaning.py
Cleaned tables  ──► audit/*.csv and audit/pipeline_summary.json
   │               (timezone fix, city names, duplicates, test orders, refunds, store-night calendar)
   ▼
data/processed/*.parquet   (fact_orders, fact_refunds, fact_store_nights, dimension tables)
   │
   ├──► sql/*.sql via src/sql_runner.py        ──► reports/sql_results.json
   ├──► src/unit_economics.py                  ──► reports/unit_economics_results.json
   ├──► src/experiment_analysis.py             ──► reports/experiment_results.json
   ├──► src/forecasting.py                     ──► reports/forecast_results.json
   ├──► src/validation.py                      ──► reports/reconciliation_audit.{csv,json}
   ├──► src/generate_charts.py, generate_reports.py ──► reports/*.pdf and figures
   └──► dashboard/app.py  (+ src/ask_data.py, safe SQL templates only)
```

**Data layers** (raw data is never edited):

| Layer | Where | What it holds |
|---|---|---|
| Raw | Your `data/raw/` folder (not committed) | The supplied CSV and JSON files, exactly as received |
| Staging | `data/staging/` | Every cleaned order (all statuses) after de-duplication and test removal, before any business filter |
| Curated | `data/processed/` | Analysis-ready fact and dimension tables (orders, refunds, store-nights, dimensions) |
| Reporting | `reports/`, `audit/` | Metric results, reconciliation checks, PDFs and figures |

**Key rules used throughout**

- **Night** = orders placed from 00:00 up to (not including) 04:00 IST. Everything else is **day**.
- **Timezone:** some rows are stamped in UTC (they end in `Z`). Those are converted to IST before any night/day decision. Converting them moves 17,710 rows between night and day, so this step matters.
- **Store-nights:** every night-enabled store is charged ₹2,300 for every night since launch, including nights with no orders. There are 896 store-nights (16 stores × 56 nights).
- **Experiment analysis** uses every assigned user, including those who never ordered (intention-to-treat). Confidence intervals come from a customer-level bootstrap with 5,000 resamples and seed 42.

---

## 6. Data quality: what was cleaned

| Issue | Raw rows | What was done | Result |
|---|---:|---|---:|
| Raw order rows | 340,249 | Starting point | 340,249 |
| Duplicate order IDs | 3,702 duplicate groups | Kept one row per `order_id` using a fixed rule; logged in `audit/duplicate_orders_audit.csv` | 336,547 |
| Test orders (`C_TEST_QA`) | 917 raw rows | Removed (900 unique after de-duplication) | 335,647 |
| Refund rows | 10,128 raw | Linked to their original order by `order_id`, never counted as orders | 10,005 clean |
| Cancelled orders | 8,793 raw | Stored separately; excluded from delivered-order KPIs | 8,661 clean |
| Delivered orders | 321,328 raw | Kept for analysis | **316,981** |
| City spellings | 13 variants | Mapped to 4 cities (`BLR`→Bengaluru, `Gurgaon`→Gurugram, `Hyd`→Hyderabad, …) | 4 cities |
| UTC timestamps | 102,224 rows | Converted to IST before night/day classification | 17,710 rows change night/day |

Every decision is written to `audit/`, and the full list of automated checks is in `reports/reconciliation_audit.csv`: **23 checks, all passing.** The full table is also in the dashboard's **Data Quality** page.

---

## 7. Key definitions

| Term | Definition |
|---|---|
| Night order | Placed 00:00 ≤ time < 04:00 IST |
| Since launch | Placed on or after 28 Sep 2026, 00:00 IST |
| Net GMV | Gross GMV minus refunds |
| AOV | Gross GMV ÷ delivered orders |
| On-time | Actual delivery minutes ≤ promised minutes (valid timings only) |
| Contribution margin (CM) | 22% of (GMV − discount, net of refunds) + delivery fee − rider cost − ₹7 packaging − store-night overhead |
| Night repeat rate | Night customers with 2+ night orders ÷ night customers with 1+ |
| Refund rate | Refunded GMV ÷ GMV |
| Night orders per assigned user | Night delivered orders ÷ all assigned users (including non-buyers) |

---

## 8. Known limitations and open risks

These are the points a sceptical reviewer would raise. We state them here rather than leave them for someone to find.

1. **Experiment length.** Eight weeks is short. The free-delivery effect fades to zero by week 8, so the long-run effect is unknown.
2. **Randomisation is not perfect.** Days since signup differ slightly between arms (p = 0.009, standardised difference −0.026). This is small, but it is not "perfectly balanced".
3. **Scenarios are hypothetical.** The ₹25 fee, hub-consolidation and volume scenarios assume elasticity and cost savings that the data does not test. They are labelled as such in the report and dashboard.
4. **Forecast is a rough guide.** The chosen model (simple smoothing with day-of-week seasonality) is picked on RMSE. A naive "repeat last day" forecast scores almost as well. The weekly forecast is flat, with about 3,533 night orders each week. Only 8 weeks of history exist.
5. **Narrative text is partly fixed.** Some takeaway sentences in the dashboard are written as text, not computed from the data. If the data changes, those sentences may need updating. The recommendations page now computes its figures from the results files.
6. **Contribution margin ≠ profit.** It excludes corporate overheads, so it cannot show whether Zippto as a company is profitable.
7. **Customer data.** The customer-level table with signup dates (`dim_customers`) is not published: it is git-ignored and built locally only. The order tables still carry the dataset's own customer IDs, which are pseudonymous (no names, phone numbers or addresses were in the dataset).
8. **Screenshots.** The `screenshots/` folder is empty. Add dashboard screenshots after deployment.

---

## 9. Deploy the dashboard (Streamlit Community Cloud)

1. Sign in at https://share.streamlit.io and choose **New app**.
2. Repository: `manjunathgoli/Zippto-Night-OWL`, branch `main`, main file `dashboard/app.py`.
3. Under **Advanced settings**, select **Python 3.12**. Streamlit Cloud cannot change the Python version of an existing app, so delete and redeploy the app if you need to change it.
4. Deploy. The processed data is in the repository, so the app starts without downloading the raw dataset.
5. Live app: https://zippto-night-owlapp.streamlit.app/ (listed in section 4, Option A). The app must be set to **public** in Streamlit's sharing settings, or visitors will be asked to sign in.

If the app shows "The dashboard could not prepare its analytics data", the processed files are missing from the repository. Check that `data/processed/*.parquet` and the `reports/*.json` files are committed.

---

## 10. Repository layout

```
dashboard/   Streamlit app: app.py (entry), views/ (one file per page), design_system.py, components.py
src/         Pipeline: data_cleaning, unit_economics, experiment_analysis, forecasting, validation, reports
sql/         DuckDB SQL: 00 raw audit, 01 data quality, 02 business questions, 03 unit economics, 04 experiment
tests/       Pytest: data quality, metrics, unit economics, store-nights, dashboard pages
audit/       Cleaning logs and summaries (CSV and JSON)
reports/     CFO memo, final report, result JSON, reconciliation checks, figures
data/        raw/ (not committed: you add the dataset)
            staging/ (all cleaned orders, all statuses; regenerated, not committed)
            processed/ (curated fact and dimension tables; analysis-ready parquet, committed except dim_customers)
notebooks/   Walkthrough notebooks for each stage
WALKTHROUGH_PREPARATION.md   Interview notes: cleaning decisions, unit economics, experiment, likely questions
docs/AI_JUDGMENT.md          How AI was used, how outputs were checked, and the real mistakes made
docs/ACCEPTANCE_CHECKLIST.md Every requirement from the brief, with status (done / partial / not done) and open items
```

---

## 11. Technology

- **Data and SQL:** Python 3.12, pandas, NumPy, DuckDB (SQL on Parquet)
- **Statistics:** SciPy, statsmodels, scikit-learn; customer-level bootstrap and two-proportion tests
- **Dashboard:** Streamlit and Plotly
- **Reports:** Matplotlib, ReportLab
- **Tests:** pytest
