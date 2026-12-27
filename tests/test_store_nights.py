"""Checks that night-store overhead covers every eligible store-night, including zero-order nights.

Brief requirement: overhead is charged for every night-enabled store on every night since
launch, even if the store received no orders. Overhead must not be spread only over
store-nights that had orders.
"""
from datetime import date, timedelta

import duckdb
import pytest

from src.data_loader import DATA_PROCESSED_DIR

LAUNCH = date(2026, 9, 28)
LAST_ORDER_DATE = date(2026, 11, 22)  # last delivered date in the 16-week data window


@pytest.fixture(scope="module")
def store_nights():
    db_path = DATA_PROCESSED_DIR / "zippto.duckdb"
    if not db_path.exists():
        pytest.skip("Run the pipeline first: data/processed/zippto.duckdb not found")
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        yield con.sql("select * from fact_store_nights").df()
    finally:
        con.close()


def test_store_night_grid_is_complete(store_nights):
    n_days = (LAST_ORDER_DATE - LAUNCH).days + 1
    n_stores = store_nights["store_id"].nunique()
    assert len(store_nights) == n_stores * n_days, "missing or extra store-night rows"
    assert not store_nights.duplicated(["store_id", "order_date_str"]).any()


def test_zero_order_nights_are_kept_and_charged(store_nights):
    # Every store-night in the grid must carry the overhead, whether or not it had orders.
    assert (store_nights["store_night_cost"] == 2300).all()
    zero = store_nights[store_nights["night_orders"] == 0]
    assert (zero["is_zero_order_night"]).all()


def test_total_overhead_equals_eligible_store_nights_times_cost(store_nights):
    assert store_nights["store_night_cost"].sum() == pytest.approx(len(store_nights) * 2300)


def test_dates_fall_in_post_launch_window(store_nights):
    days = store_nights["order_date_str"]
    assert days.min() == LAUNCH.isoformat()
    assert days.max() == LAST_ORDER_DATE.isoformat()
    assert len(set(days)) == (LAST_ORDER_DATE - LAUNCH).days + 1
