"""Refund rules from the brief.

- Refunds are separate negative transaction rows with an `-R` suffix.
- Each refund links to its original order.
- Refund transactions are never counted as delivered orders.
- Refunds take the original order's city and date for reporting.
"""
import pandas as pd
import pytest

from src.data_loader import DATA_PROCESSED_DIR


@pytest.fixture(scope="module")
def tables():
    needed = ["fact_orders.parquet", "fact_refunds.parquet"]
    if not all((DATA_PROCESSED_DIR / n).exists() for n in needed):
        pytest.skip("Run the pipeline first: processed parquet files not found")
    return (
        pd.read_parquet(DATA_PROCESSED_DIR / "fact_orders.parquet"),
        pd.read_parquet(DATA_PROCESSED_DIR / "fact_refunds.parquet"),
    )


def test_every_refund_links_to_an_original_order(tables):
    orders, refunds = tables
    orphans = ~refunds["original_order_id"].isin(orders["order_id"])
    assert orphans.sum() == 0, "refund rows without an original delivered order"


def test_refund_ids_are_unique(tables):
    _, refunds = tables
    assert not refunds["refund_id"].duplicated().any()


def test_refund_amounts_are_signed_negative(tables):
    _, refunds = tables
    assert (refunds["signed_refund_gmv"] <= 0).all()


def test_refunds_are_not_counted_as_orders(tables):
    orders, _ = tables
    # fact_orders is one row per delivered order: no refund IDs and no duplicate order IDs.
    assert not orders["order_id"].duplicated().any()
    assert not orders["order_id"].astype(str).str.endswith("-R").any()


def test_refund_takes_original_city_and_date(tables):
    orders, refunds = tables
    lookup = orders.set_index("order_id")[["city", "order_date_str"]]
    joined = refunds.join(lookup, on="original_order_id")
    assert (joined["original_city"] == joined["city"]).all()
    assert (joined["original_order_date"].astype(str).str[:10] == joined["order_date_str"]).all()
