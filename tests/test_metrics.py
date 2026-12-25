"""Automated tests for Phase 3 business metrics & Phase 5 experiment invariants."""

from __future__ import annotations

import json

import pandas as pd

from src.ask_data import answer_question
from src.data_loader import REPORTS_DIR, load_processed_tables


def test_night_plus_day_reconciles_to_total():
    fo = load_processed_tables()["fact_orders"]
    post = fo[fo["is_post_launch"]]
    night = post[post["is_night"]]
    day = post[~post["is_night"]]
    assert len(night) + len(day) == len(post)
    assert abs((night["gmv"].sum() + day["gmv"].sum()) - post["gmv"].sum()) < 0.01


def test_city_net_gmv_reconciles_to_sql_q2():
    fo = load_processed_tables()["fact_orders"]
    post = fo[fo["is_post_launch"]]
    with open(REPORTS_DIR / "sql_results.json", "r", encoding="utf-8") as fh:
        sql_res = json.load(fh)
    q2_sum = sum(r["net_gmv_inr"] for r in sql_res["Q2"]["rows"])
    assert abs(q2_sum - post["net_gmv"].sum()) < 0.05


def test_refund_totals_reconcile():
    tables = load_processed_tables()
    fo, fr = tables["fact_orders"], tables["fact_refunds"]
    assert abs(fo["refund_amount"].sum() - fr["refund_amount"].sum()) < 0.02


def test_repeat_rate_bounds():
    with open(REPORTS_DIR / "sql_results.json", "r", encoding="utf-8") as fh:
        q8 = json.load(fh)["Q8"]["rows"][0]
    assert 0 <= q8["night_customers_2plus"] <= q8["night_customers_1plus"]
    assert 0 <= q8["night_repeat_rate_pct"] <= 100


def test_experiment_denominators_and_cis():
    with open(REPORTS_DIR / "experiment_results.json", "r", encoding="utf-8") as fh:
        exp = json.load(fh)
    srm = exp["randomization"]["srm"]
    assert srm["free_delivery_n"] + srm["control_n"] == 42000
    assert srm["srm_flag_p_lt_0_01"] is False
    for o in exp["outcomes"]:
        assert o["ci_95_low"] <= o["abs_diff"] <= o["ci_95_high"]
        assert 0.0 <= o["p_value"] <= 1.0


def test_ask_data_safe_templates():
    tpl, df = answer_question("Which city has the worst night contribution margin?")
    assert tpl is not None
    assert df is not None and len(df) == 4
    assert df.iloc[0]["city"] == "Hyderabad"
    # Verify arbitrary SQL injection attempt simply fails to match unsafe execution
    tpl_bad, df_bad = answer_question("DROP TABLE fact_orders; --")
    fo = load_processed_tables()["fact_orders"]
    assert len(fo) == 316981
