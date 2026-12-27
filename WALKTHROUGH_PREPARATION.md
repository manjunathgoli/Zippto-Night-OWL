# Interview Walkthrough Preparation Guide — Zippto Night Owl

Concise, defensible talking points for the three core evaluation areas plus likely follow-up technical questions.

---

## 1. Data-Cleaning Decisions (Walkthrough Question 1)

**Key story:** I inspected all 340,249 raw order rows before writing a single transformation and resolved 6 verified issues deterministically:

- **Mixed UTC & IST timestamps (102,224 raw UTC rows):** `source_system == 'legacy_pos'` matched `created_at` ending in `'Z'` with **0 mismatches**. I converted UTC → `Asia/Kolkata` and localized naive `app` timestamps as IST while preserving `created_at_raw`. **Impact:** **17,710 rows cross the 00:00–04:00 IST night/day boundary** upon conversion — 7,504 appeared to be night before conversion vs 10,206 actually night after (zero overlap because 00:00–04:00 UTC = 05:30–09:30 IST).
- **City spelling inconsistencies (102,359 raw rows):** Mapped 13 raw variants (`BLR`, `Bangalore`, `bengaluru `, `Bombay`, `mumbai`, `Gurgaon`, `gurugram`, `Hyd`, `hyderabad `) to 4 canonical cities. Post-mapping mismatch vs `dim_stores`, `dim_customers`, and `dim_riders`: **0**.
- **Duplicate orders (3,702 rows removed):** Found 3,702 `order_id`s appearing exactly twice (`3,477` DELIVERED, `123` REFUNDED, `102` CANCELLED; 17 duplicated test orders). After normalizing timestamps and city names, **0 duplicate groups differed on ANY business attribute** (`gmv`, `discount`, `delivery_fee`, `status`, `ts_ist`, etc.). I applied a deterministic tie-break rule (prefer native `app` IST record, then canonical city spelling, then lowest row index) and logged all 3,702 removed rows in `audit/duplicate_orders_audit.csv`.
- **Test orders (917 raw / 900 unique post-dedup):** All linked to `customer_id = 'C_TEST_QA'` (`order_id` starting with `T`). Removing them simultaneously eliminated **all 163 `discount > gmv` rows** and **all 917 missing customer FKs**.
- **Refund linkage (10,005 clean rows):** Refund rows carry a `-R` suffix (`O0306630-R`) and arrive **exactly +6.0 hours** after the original delivered order. Joining refunds to `original_order_id` prevented counting refunds as new orders AND prevented misclassifying **4,303 cross-boundary refunds** into the wrong Night/Day bucket.
- **Cancelled orders (8,661 clean rows):** Stored separately in `fact_cancelled` and excluded from delivered-order KPIs (all have NULL `delivered_minutes` and 0 refunds).

**Control equation:** `340,249 raw − 3,702 duplicates − 900 unique test = 335,647 = 316,981 delivered + 10,005 refunded + 8,661 cancelled`.

---

## 2. Contribution Margin & Unit Economics (Walkthrough Question 2)

**Formula (from `cost_sheet.json` + Addendum C):**

- `Net Goods Margin = 22% × (GMV − Discount)` (the cost_sheet.json formula; refund-adjusted margin is only a sensitivity)
- `Net Revenue = Net Goods Margin + Original Delivery Fee Revenue`
- `Contribution Margin = Net Revenue − Rider Cost (hourly) − ₹7 Packaging − Store-Night Overhead`

**Why I built the full store-night calendar (896 rows):** 16 night-enabled stores × 56 post-launch nights (28 Sep – 22 Nov 2026) = **896 eligible store-nights × ₹2,300 = ₹20,60,800**. Even though empirically every store-night had 10–66 orders (0 zero-order nights here), generating the full calendar ensures zero-order nights would never be silently dropped as stranded fixed cost.

**Headline numbers (post-launch W9–W16):**

- **Night (29,343 orders):** ₹113.71 net revenue − ₹58.00 rider − ₹7.00 packaging = **+₹48.71 pre-overhead CM/order**; minus ₹70.23 overhead = **-₹21.52/order** (**-₹6,31,513 total**), using the `cost_sheet.json` formula. Sensitivity if refunded margin is also reversed: **-₹24.36/order (-₹7,14,893 total)**.
- **Day (144,383 orders):** **+₹97.17/order** (**+₹1,40,30,314 total**; refund-adjusted +₹94.88/order).
- **Break-even orders/store-night:** `₹2,300 / ₹48.71 = 47.2` (current blended mix); **`₹2,300 / ₹61.99 = 37.1` at ₹25 fee** (Control arm).
- **City breakdown:** Bengaluru (**45.0 ord/sn**, -₹1.77/ord) and Mumbai (**40.1 ord/sn**, -₹9.41/ord) would clear the ~37 ord/sn break-even that applies at a ₹25 fee, but **both still lose money at today's average fee of ~₹11.58**. Gurugram (**23.4**, -₹50.65) and Hyderabad (**22.6**, -₹52.14) generate **84% of total night losses**.

**Critical caveat:** Contribution margin ≠ operating profit or company net profit (excludes corporate G&A, tech, marketing, support, depreciation).

---

## 3. Could the Experiment Result Be Wrong? (Walkthrough Question 3)

1. **Headline lift is distorted by a novelty effect:** Aggregate ITT lift is **+14.85%** (0.7467 vs 0.6501 night orders/user, p = 1.66e-10). However, weekly lift decays from **+36.57% in W1 to -0.03% in W8 (p = 0.994)**. The treatment's weekly night frequency falls from 0.108 to 0.084, while control stays between 0.079 and 0.085. Trusting the 8-week average alone would lead to the **wrong** business decision.
2. **Multiple comparisons:** Secondary ITT p-values are adjusted using Holm-Bonferroni; the negative CM effect (`-₹14.16/user`, adj p = 5.1e-5) survives cleanly.
3. **Conditional metrics carry selection bias:** Conditional AOV (`₹475.54` vs `₹474.54`, p = 0.71) and conditional repeat rate (`88.1%` vs `83.3%`) condition on post-treatment ordering; primary causal claims rely strictly on **ITT** across all 42,000 assigned users.
4. **Short observation window (8 weeks):** Seasonality, holidays, and long-term habit formation (>6 months) cannot be observed.
5. **Balance is good but not perfect:** `21,098` vs `20,902` (χ² = 0.91, p = 0.34, no sample ratio mismatch); city χ² = 2.41, p = 0.49. Every pre-launch covariate has a standardised difference below 0.1, but days since signup differ slightly (p = 0.009, SMD −0.026). Say this openly rather than claiming perfect balance.
6. **External validity & elasticity:** Control had zero fee waiver, so we measure elasticity at ₹0 vs ₹25 — not intermediate prices (e.g., ₹15) or basket-minimum thresholds (e.g., free over ₹699).

---

## 4. Concise Answers to Additional Technical Questions

- **Why DuckDB?** Zero-server embedded OLAP engine that executes analytical SQL over 300k+ rows in milliseconds, supports native Parquet I/O without external DLLs, and makes the entire repo 100% reproducible locally.
- **Why SQL and Python together?** SQL is declarative, transparent, and auditable for business KPIs and joins; Python excels at messy data cleaning, audit logging, vectorized customer-level bootstrapping, forecasting, and visualization.
- **Why customer-level bootstrap instead of order-level t-test?** Multiple orders from the same customer are correlated (average 3.27 night orders/night buyer). Treating orders as independent artificially shrinks standard errors and inflates false positives.
- **What is statistical significance vs business significance?** Statistical significance asks whether an effect is unlikely to be random noise (p < 0.05); business significance asks whether it moves the needle financially (free delivery has p = 1.7e-10 overall, yet loses -₹14.16 CM/user).
- **What is a 95% confidence interval?** If the experiment were repeated identically many times, 95% of constructed intervals would contain the true population treatment effect.
- **Why does AOV not establish profitability?** A high AOV with heavy discounts, high rider costs (₹58 at night), or low fixed-cost absorption (23 orders/store-night) can still lose money per order.
- **Why include zero-order store-nights?** Because rent/staffing for an open dark store is incurred whether 0 or 50 orders arrive. Omitting zero-order nights understates fixed cost per order.
- **What is intention-to-treat (ITT)?** Analyzing every user in their originally assigned group (including non-buyers) to preserve randomization and avoid selection bias.
- **Correlation vs causation?** Night users ordering 3.44 daytime orders vs 3.44 for non-night users (Bonus A) is observational correlation; the free-delivery A/B test is causal because treatment was randomized.
- **How would you improve the experiment?** Run a longer 16–24 week test, test tiered fees / minimum order value (e.g., free above ₹699), measure elasticity via a ₹15/₹25/₹35 multi-arm design, and run a city-level switchback test for store consolidation.
- **What is your one-line recommendation to the CFO?** *Continue with modifications: sunset free night delivery, pause Gurugram & Hyderabad until demand reaches 40 ord/store-night, and test a ₹25 fee and 2 consolidated dark stores/city in Bengaluru & Mumbai before rolling either out. (The consolidation saving is an assumption, not something the data tested.)*
