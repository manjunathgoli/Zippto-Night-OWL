"""One-command reproducible end-to-end Zippto Night Owl analytics pipeline."""

from __future__ import annotations

from src.data_cleaning import run_cleaning_pipeline
from src.experiment_analysis import run_experiment_analysis
from src.forecasting import run_forecasting
from src.sql_runner import run_all_sql_scripts
from src.unit_economics import run_unit_economics
from src.validation import run_reconciliation_audit


def main() -> None:
    print("Step 1/6: Running data cleaning & star-schema pipeline...")
    run_cleaning_pipeline()
    print("Step 2/6: Executing all DuckDB SQL scripts...")
    run_all_sql_scripts()
    print("Step 3/6: Running unit economics, break-even & sensitivity analysis...")
    run_unit_economics()
    print("Step 4/6: Running randomized experiment & novelty analysis...")
    run_experiment_analysis()
    print("Step 5/6: Running 4-week night demand forecast & backtest...")
    run_forecasting()
    print("Step 6/6: Running independent reconciliation & quality gate...")
    audit = run_reconciliation_audit()
    if not audit["all_passed"]:
        raise RuntimeError(f"Reconciliation failed: {audit['failed']} check(s) failed!")
    print("\nALL 6 PIPELINE STEPS COMPLETED & RECONCILED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
