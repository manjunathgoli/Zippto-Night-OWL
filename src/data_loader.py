"""Centralized paths and raw dataset loading utilities for Zippto Night Owl."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
STAGING_DIR = PROJECT_ROOT / "data" / "staging"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
AUDIT_DIR = PROJECT_ROOT / "audit"
SQL_DIR = PROJECT_ROOT / "sql"

# Business constants verified against README.md, questions.md, and cost_sheet.json
LAUNCH_TS_IST = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
DATASET_START_IST = pd.Timestamp("2026-08-03 00:00:00", tz="Asia/Kolkata")
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4  # exclusive: 00:00 <= t < 04:00 IST
IST_TZ = "Asia/Kolkata"

REQUIRED_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv",
]


def resolve_raw_data_dir(explicit_dir: str | Path | None = None) -> Path:
    """Locate the directory containing the raw Zippto dataset files."""
    candidates = []
    if explicit_dir is not None:
        candidates.append(Path(explicit_dir))
    env_dir = os.environ.get("ZIPPTO_DATA_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.extend([
        PROJECT_ROOT / "data" / "raw",
        PROJECT_ROOT.parent,
        PROJECT_ROOT,
    ])
    for path in candidates:
        if path.exists() and all((path / fname).exists() for fname in REQUIRED_FILES):
            return path.resolve()
    searched = ", ".join(str(p) for p in candidates)
    raise FileNotFoundError(
        f"Could not locate all required Zippto dataset files ({REQUIRED_FILES}). "
        f"Searched: {searched}"
    )


def ensure_output_dirs() -> None:
    """Ensure all generated artifact directories exist."""
    for directory in (DATA_PROCESSED_DIR, STAGING_DIR, REPORTS_DIR, FIGURES_DIR, AUDIT_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def load_raw_data(data_dir: str | Path | None = None) -> Dict[str, object]:
    """Load all raw Zippto files preserving original string fields for auditing."""
    raw_dir = resolve_raw_data_dir(data_dir)

    orders = pd.read_csv(
        raw_dir / "orders.csv",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "promo_code": "string",
        },
        keep_default_na=True,
    )
    customers = pd.read_csv(
        raw_dir / "customers.csv",
        dtype={"customer_id": "string", "city": "string", "signup_date": "string"},
    )
    stores = pd.read_csv(
        raw_dir / "stores.csv",
        dtype={"store_id": "string", "city": "string", "night_enabled": "bool"},
    )
    riders = pd.read_csv(
        raw_dir / "riders.csv",
        dtype={"rider_id": "string", "city": "string"},
    )
    experiment = pd.read_csv(
        raw_dir / "experiment_assignment.csv",
        dtype={
            "customer_id": "string",
            "experiment_group": "string",
            "assigned_at": "string",
        },
    )
    cost_rider_by_hour = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as fh:
        cost_sheet = json.load(fh)

    return {
        "raw_dir": raw_dir,
        "orders": orders,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment": experiment,
        "cost_rider_by_hour": cost_rider_by_hour,
        "cost_sheet": cost_sheet,
    }


def load_processed_tables() -> Dict[str, pd.DataFrame]:
    """Load processed analytical tables from DuckDB (falling back to Parquet via DuckDB)."""
    import duckdb

    names = [
        "fact_orders",
        "fact_refunds",
        "fact_cancelled",
        "fact_store_nights",
        "dim_customers",
        "dim_stores",
        "dim_riders",
        "dim_experiment",
        "dim_rider_cost",
    ]
    tables: Dict[str, pd.DataFrame] = {}
    db_path = DATA_PROCESSED_DIR / "zippto.duckdb"
    if db_path.exists():
        con = duckdb.connect(str(db_path), read_only=True)
        try:
            existing = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
            for name in names:
                if name in existing:
                    tables[name] = con.execute(f"SELECT * FROM {name}").df()
        finally:
            con.close()
        return tables

    # Fallback: read Parquet natively via DuckDB (no pyarrow required)
    con = duckdb.connect()
    try:
        for name in names:
            path = DATA_PROCESSED_DIR / f"{name}.parquet"
            if path.exists():
                tables[name] = con.execute(
                    f"SELECT * FROM read_parquet('{path.as_posix()}')"
                ).df()
    finally:
        con.close()
    return tables


def get_cost_params(data_dir: str | Path | None = None) -> Tuple[dict, pd.DataFrame]:
    """Load cost parameters only."""
    raw_dir = resolve_raw_data_dir(data_dir)
    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as fh:
        cost_sheet = json.load(fh)
    rider_costs = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    return cost_sheet, rider_costs
