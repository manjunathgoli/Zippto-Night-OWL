"""Automated tests for Phase 4 unit economics, overhead allocation & reconciliation."""

from __future__ import annotations

import json

from src.data_loader import REPORTS_DIR, load_processed_tables


def test_store_night_calendar_complete():
    tables = load_processed_tables()
    fsn = tables["fact_store_nights"]
    fo = tables["fact_orders"]
    # 16 night-enabled stores x 56 post-launch nights = 896
    assert len(fsn) == 16 * 56
    assert abs(fsn["store_night_cost"].sum() - 896 * 2300.0) < 0.01
    # Allocated overhead in fact_orders equals calendar total exactly
    assert abs(fo["store_night_cost"].sum() - fsn["store_night_cost"].sum()) < 0.05
    # Zero overhead on day orders
    assert fo.loc[~fo["is_night"], "store_night_cost"].sum() == 0.0


def test_cm_formula_matches_independent_recomputation():
    fo = load_processed_tables()["fact_orders"]
    post = fo[fo["is_post_launch"]]
    recomputed = (
        0.22 * (post["gmv"] - post["discount"] + post["signed_refund_gmv"])
        + post["delivery_fee"]
        - post["rider_cost"]
        - post["packaging_cost"]
        - post["store_night_cost"]
    )
    assert abs(recomputed.sum() - post["contribution_margin"].sum()) < 0.05


def test_all_reconciliation_checks_passed():
    with open(REPORTS_DIR / "reconciliation_audit.json", "r", encoding="utf-8") as fh:
        recon = json.load(fh)
    assert recon["all_passed"] is True
    assert recon["failed"] == 0
    assert recon["passed"] >= 20


def test_baseline_sensitivity_matches_actual_cm():
    with open(REPORTS_DIR / "unit_economics_results.json", "r", encoding="utf-8") as fh:
        ue = json.load(fh)
    actual_night_cm = ue["financial_summary"]["night"]["total_cm_inr"]
    baseline_sc = [s for s in ue["sensitivity_scenarios"] if "Baseline" in s["scenario"]][0]
    assert abs(baseline_sc["est_cm_inr"] - actual_night_cm) < 1.0
