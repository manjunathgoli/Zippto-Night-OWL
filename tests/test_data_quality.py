"""Automated tests for Phase 1 & 2 data quality invariants."""

from __future__ import annotations

import json

import pandas as pd

from src.data_loader import AUDIT_DIR, load_processed_tables

VALID_CITIES = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}


def test_no_duplicate_order_ids_in_fact_orders():
    fo = load_processed_tables()["fact_orders"]
    assert fo["order_id"].nunique() == len(fo)


def test_no_test_orders_in_analysis_population():
    fo = load_processed_tables()["fact_orders"]
    assert (~fo["customer_id"].astype(str).str.contains("TEST")).all()
    assert (~fo["order_id"].astype(str).str.startswith("T")).all()


def test_canonical_cities_only():
    tables = load_processed_tables()
    for name in ("fact_orders", "dim_customers", "dim_stores", "dim_riders"):
        cities = set(tables[name]["city"].unique())
        assert cities.issubset(VALID_CITIES), f"Unexpected cities in {name}: {cities - VALID_CITIES}"


def test_timestamp_and_night_classification_consistency():
    fo = load_processed_tables()["fact_orders"]
    expected_night = (fo["order_hour"] >= 0) & (fo["order_hour"] < 4)
    assert (fo["is_night"] == expected_night).all()
    assert (fo.loc[fo["is_night"], "order_type"] == "Night").all()
    assert (fo.loc[~fo["is_night"], "order_type"] == "Day").all()
    assert (fo["order_hour"].between(0, 23)).all()


def test_refunds_linked_without_orphans():
    fr = load_processed_tables()["fact_refunds"]
    fo = load_processed_tables()["fact_orders"]
    assert fr["original_city"].notna().all()
    assert set(fr["original_order_id"]).issubset(set(fo["order_id"]))
    assert (fr["refund_amount"] > 0).all()


def test_no_remaining_financial_or_sla_anomalies():
    fo = load_processed_tables()["fact_orders"]
    assert (fo["gmv"] > 0).all()
    assert (fo["discount"] >= 0).all()
    assert (fo["discount"] <= fo["gmv"]).all()
    assert (fo["delivery_fee"] >= 0).all()
    assert fo["has_valid_delivery_time"].all()
    assert fo["experiment_group"].notna().all()


def test_pipeline_control_totals():
    with open(AUDIT_DIR / "pipeline_summary.json", "r", encoding="utf-8") as fh:
        ps = json.load(fh)
    assert ps["raw_row_count"] - ps["duplicate_rows_removed_total"] == ps["rows_after_dedup"]
    assert ps["rows_after_dedup"] - ps["test_rows_removed_after_dedup"] == ps["rows_after_test_removal"]
    assert (
        ps["delivered_orders_clean_16w"]
        + ps["refund_transactions_clean"]
        + ps["cancelled_orders_clean"]
        == ps["rows_after_test_removal"]
    )
    assert ps["raw_utc_rows"] == 102224
    assert ps["duplicate_rows_removed_total"] == 3702
    assert ps["delivered_orders_clean_16w"] == 316981
