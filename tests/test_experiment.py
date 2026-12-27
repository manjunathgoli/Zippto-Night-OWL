"""Experiment rules from the brief.

- Intention-to-treat: every assigned customer stays in the denominator, including non-buyers.
- Treatment and control labels are correct.
- Lift is ((treatment - control) / control) x 100.
- Confidence intervals contain the point estimate.
- Randomisation: no sample ratio mismatch at the 1% level.
"""
import json

import pandas as pd
import pytest

from src.data_loader import DATA_PROCESSED_DIR, REPORTS_DIR

LAUNCH = "2026-09-28"


@pytest.fixture(scope="module")
def results():
    path = REPORTS_DIR / "experiment_results.json"
    if not path.exists():
        pytest.skip("experiment_results.json not found")
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def assignment_and_orders():
    dim = DATA_PROCESSED_DIR / "dim_experiment.parquet"
    fo = DATA_PROCESSED_DIR / "fact_orders.parquet"
    if not (dim.exists() and fo.exists()):
        pytest.skip("Run the pipeline first")
    return pd.read_parquet(dim), pd.read_parquet(fo)


def _outcome(results, key):
    return next(o for o in results["outcomes"] if o["key"] == key)


def test_assignment_labels_are_correct(assignment_and_orders):
    dim, _ = assignment_and_orders
    assert set(dim["experiment_group"].unique()) <= {"free_delivery", "control"}
    assert dim["customer_id"].is_unique
    assert len(dim) == 42000


def test_night_orders_per_user_uses_all_assigned_users(assignment_and_orders, results):
    dim, orders = assignment_and_orders
    post = orders[(orders["order_date_str"] >= LAUNCH) & (orders["is_night"])]
    assigned = dim["experiment_group"].value_counts()
    nights = post["experiment_group"].value_counts()
    for group, key_side in (("free_delivery", "treatment"), ("control", "control")):
        mean = nights.get(group, 0) / assigned[group]  # zero-order customers stay in the denominator
        expected = _outcome(results, "night_orders_per_user")[key_side]
        assert mean == pytest.approx(expected, abs=1e-4), group


def test_lift_formula_matches_reported_value(results):
    o = _outcome(results, "night_orders_per_user")
    lift = (o["treatment"] - o["control"]) / o["control"] * 100
    assert lift == pytest.approx(o["rel_lift_pct"], abs=0.01)


def test_confidence_intervals_contain_the_estimate(results):
    for o in results["outcomes"]:
        diff = o["abs_diff"]
        assert o["ci_95_low"] <= diff <= o["ci_95_high"], o["key"]


def test_no_sample_ratio_mismatch(results):
    srm = results["randomization"]["srm"]
    assert srm["p_value"] > 0.01
    assert srm["srm_flag_p_lt_0_01"] is False
