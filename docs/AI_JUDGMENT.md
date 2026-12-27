# How AI Was Used in This Project

This note is written for a reviewer. It says where AI helped, how its output was checked, and the mistakes it actually made.

## Where AI helped

- **Pipeline code:** cleaning, store-night calendar, unit economics, experiment statistics, forecasting and reconciliation checks. AI wrote first drafts of these modules.
- **SQL:** the 12 business-question queries in `sql/`.
- **Dashboard:** the Streamlit pages, the Plotly charts, the design system and the data-table helpers.
- **Documentation:** this README, the walkthrough notes and the report text.
- **Tests:** draft test files.

## How the outputs were validated

- **Independent recomputation.** I rebuilt the headline counts directly from `orders.csv` in a separate script (delivered orders, post-launch orders, night orders, night share, AOV). They matched the pipeline exactly: 316,981 delivered, 173,726 since launch, 29,343 night orders.
- **Reconciliation checks.** `reports/reconciliation_audit.csv` lists 23 checks. All pass. They cover order totals, GMV, refunds, overhead and experiment counts.
- **Automated tests.** 56 tests cover cleaning rules, metrics, unit economics, store-nights, refunds, experiment rules (intention-to-treat denominator, lift formula, confidence intervals, sample ratio mismatch) and whether every dashboard page renders without error.
- **Cross-checking numbers.** Figures in the memo, report, README and dashboard were compared with the JSON results files. Several hard-coded figures were found and fixed (see below).
- **Source data.** The raw CSV files were not modified. The pipeline reads them and writes new files only.

## Mistakes AI made in this project (and how they were caught)

**1. Wrong reconciliation count.** In a status update I said there were 27 reconciliation checks. The audit file has 23.
- *Caught by:* counting the rows in `reconciliation_audit.csv`.
- *Fixed:* the README and the reports now say 23.
- *Effect on results:* none. The checks themselves were correct; only my count was wrong.

**2. A correct figure "corrected" into a wrong one.** I replaced the recommendations-page line "Free delivery drove 79% (−₹5.63L) of night losses" because I thought it was an error. It is correct: the free-delivery group's night contribution is −₹563,102, which is 79% of the total −₹714,893.
- *Caught by:* recomputing the figure from the group-level results before publishing the memo.
- *Effect:* the line was rewritten to show the per-user margin gap instead. The 79% figure is still correct in the CFO memo.

**3. "Already clears break-even" was overstated.** The dashboard and walkthrough said Bengaluru and Mumbai already clear the ₹25-fee break-even. That is only true at a ₹25 fee. At today's average fee of about ₹11.58 they both lose money.
- *Caught by:* checking the scenario outputs against the current-fee rows.
- *Fixed:* the wording now says they would clear it at a ₹25 fee but still lose money at today's fee.

**4. An unsupported "best case" was presented as likely.** The CFO memo said the +₹0.98L result held "under current demand volumes". It assumes orders do not drop after a fee rise.
- *Caught by:* reading the scenario definition in `reports/sensitivity_scenarios.csv`.
- *Fixed:* the memo and report now say it is a best case and add the case with a 10% drop in orders.

**5. A false statement about covariate balance.** The walkthrough said every pre-launch difference was below 0.01 in standardised terms. Days since signup has a standardised difference of −0.026 (p = 0.009).
- *Caught by:* reading the covariate-balance table.
- *Fixed:* the walkthrough now states the imbalance.

**6. Refunds were deducted from contribution margin.** The AI-built margin model took 22% of refunded GMV out of net revenue. `cost_sheet.json` defines net revenue as 22% of (GMV − discount) + delivery fee, with no refund term. The headline night figure was −₹24.36 per order; with the specified formula it is −₹21.52 (day: +₹97.17, not +₹94.88).
- *Caught by:* recomputing all 12 answers from the raw CSVs without the project code and reading the cost sheet's wording again.
- *Fixed:* the cost-sheet formula is now the headline everywhere; the refund-adjusted figure is kept as a labelled sensitivity.
- *Note:* the amounts quoted in mistakes 2 and 4 are the values under the earlier formula. The current ones are 82% (−₹5.19L) and +₹1.54L.

## What validation would have caught each mistake

| Mistake | Check that would have caught it |
|---|---|
| Refunds taken out of margin | Recomputing from raw data against the formula in cost_sheet.json |
| 27 vs 23 checks | Counting rows in the audit file |
| Dropping a correct 79% figure | Recomputing from the group-level results |
| Break-even at the wrong fee | Comparing against the current-fee scenario row |
| Best case stated as likely | Reading the scenario assumptions |
| Covariate balance overstated | Reading the balance table, not the summary sentence |

## Limits of AI use

- AI-written code was checked by tests and independent recomputation, not by a line-by-line review of every file.
- The dashboard's visual layout was checked by rendering every page in Streamlit's test harness. It was not checked by eye in a browser.
- Narrative sentences in some dashboard pages are still typed as text and are not generated from the data.
