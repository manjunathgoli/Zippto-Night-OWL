# Data Directory

Raw dataset files are **not** committed to this public repository.

## Download Instructions

Download `zippto_night_owl_v1.1.zip` from the official assignment link:

https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip

Extract the contents into `data/raw/` (or set the `ZIPPTO_DATA_DIR` environment variable to point to the extracted folder).

Expected files:
- `orders.csv` (~340,249 raw rows)
- `customers.csv` (42,000 rows)
- `stores.csv` (28 rows)
- `riders.csv` (240 rows)
- `experiment_assignment.csv` (42,000 rows)
- `cost_sheet.json`
- `cost_rider_by_hour.csv`
- `questions.md`
- `README.md`

## Rebuilding Processed Analytical Tables

```bash
python -m src.run_pipeline
```

This creates the cleaned analytical tables (Parquet + DuckDB) in `data/processed/`, saves audit logs in `audit/`, and writes reconciliation outputs in `reports/`.
