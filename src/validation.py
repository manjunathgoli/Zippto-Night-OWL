"""Phase 12 independent metric reconciliation & financial audit layer.

Independently verifies all 10 mandatory Addendum G assertions across Pandas,
DuckDB SQL outputs, and the store-night calendar.
"""

from __future__ import annotations

import json
from typing import Dict, List

import duckdb
import pandas as pd

from src.data_loader import AUDIT_DIR, DATA_PROCESSED_DIR, REPORTS_DIR, ensure_output_dirs, load_processed_tables


def run_reconciliation_audit() -> Dict[str, object]:
    ensure_output_dirs()
    tables = load_processed_tables()
    fo = tables["fact_orders"]
    fr = tables["fact_refunds"]
    fsn = tables["fact_store_nights"]
    de = tables["dim_experiment"]

    with open(AUDIT_DIR / "pipeline_summary.json", "r", encoding="utf-8") as fh:
        ps = json.load(fh)
    with open(REPORTS_DIR / "sql_results.json", "r", encoding="utf-8") as fh:
        sql_res = json.load(fh)

    post = fo[fo["is_post_launch"]]
    night = post[post["is_night"]]
    day = post[~post["is_night"]]

    checks: List[dict] = []

    def add_check(check_id: str, description: str, lhs: float, rhs: float, tol: float = 0.01):
        diff = abs(lhs - rhs)
        passed = bool(diff <= tol)
        checks.append({
            "check_id": check_id,
            "description": description,
            "value_a": round(float(lhs), 2),
            "value_b": round(float(rhs), 2),
            "abs_diff": round(float(diff), 4),
            "tolerance": tol,
            "status": "PASS" if passed else "FAIL",
        })

    # 1. Night + Day delivered orders = Total delivered (post-launch)
    add_check("R1", "Night + Day delivered orders = Total post-launch delivered orders",
              len(night) + len(day), len(post), tol=0)

    # 2. City-wise delivered orders reconcile to total delivered orders (16w & post-launch)
    add_check("R2a", "Sum of city delivered orders = Total 16w delivered orders",
              fo.groupby("city")["order_id"].count().sum(), len(fo), tol=0)
    sql_q2_orders = sum(r["delivered_orders"] for r in sql_res["Q2"]["rows"])
    add_check("R2b", "SQL Q2 sum of city orders = Total post-launch orders",
              sql_q2_orders, len(post), tol=0)

    # 3. City-wise net GMV reconciles with total net GMV
    sql_q2_net_gmv = sum(r["net_gmv_inr"] for r in sql_res["Q2"]["rows"])
    add_check("R3", "SQL Q2 sum of city net GMV = Pandas post-launch net GMV",
              sql_q2_net_gmv, post["net_gmv"].sum(), tol=0.05)

    # 4. Total refunds reconcile with FACT_REFUNDS table (16w & post-launch)
    add_check("R4a", "FACT_ORDERS total refund_amount (16w) = FACT_REFUNDS total refund_amount",
              fo["refund_amount"].sum(), fr["refund_amount"].sum(), tol=0.02)
    add_check("R4b", "FACT_ORDERS post-launch refund_amount = FACT_REFUNDS post-launch refund_amount",
              post["refund_amount"].sum(), fr.loc[fr["original_is_post_launch"], "refund_amount"].sum(), tol=0.02)

    # 5. Night + Day GMV reconciles with Total GMV (post-launch)
    add_check("R5", "Night GMV + Day GMV = Total post-launch GMV",
              night["gmv"].sum() + day["gmv"].sum(), post["gmv"].sum(), tol=0.02)

    # 6. Treatment + Control assigned users = Total assigned users (unique)
    grp_vc = de["experiment_group"].value_counts()
    add_check("R6a", "free_delivery + control assigned users = dim_experiment rows",
              int(grp_vc.get("free_delivery", 0) + grp_vc.get("control", 0)), len(de), tol=0)
    add_check("R6b", "Unique customer_ids in dim_experiment = dim_experiment rows",
              de["customer_id"].nunique(), len(de), tol=0)

    # 7. Store-night overhead allocation = Calendar total overhead
    add_check("R7a", "Allocated store-night overhead in FACT_ORDERS = FACT_STORE_NIGHTS total",
              fo["store_night_cost"].sum(), fsn["store_night_cost"].sum(), tol=0.05)
    add_check("R7b", "Day order store-night overhead = 0",
              day["store_night_cost"].sum(), 0.0, tol=0.001)
    add_check("R7c", "Night store-night overhead = 896 x 2300 = 2,060,800",
              night["store_night_cost"].sum(), 896 * 2300.0, tol=0.05)

    # 8. Total contribution margin reconciles across city, hour, and SQL UE1
    sql_ue1_total = [r for r in sql_res["UE1"]["rows"] if r["segment"] == "TOTAL"][0]
    add_check("R8a", "Pandas total CM = SQL UE1 total CM",
              post["contribution_margin"].sum(), sql_ue1_total["total_cm_inr"], tol=0.10)
    add_check("R8b", "Sum of city night CM = SQL UE1 Night CM",
              night.groupby("city")["contribution_margin"].sum().sum(),
              [r for r in sql_res["UE1"]["rows"] if r["segment"] == "Night"][0]["total_cm_inr"], tol=0.10)
    add_check("R8c", "Sum of hourly CM = Total post-launch CM",
              post.groupby("order_hour")["contribution_margin"].sum().sum(),
              post["contribution_margin"].sum(), tol=0.10)

    # 9. Repeat-rate numerator <= denominator and SQL Q8 cross-check
    q8 = sql_res["Q8"]["rows"][0]
    add_check("R9a", "Night repeaters <= Night customers (1+)",
              1.0 if q8["night_customers_2plus"] <= q8["night_customers_1plus"] else 0.0, 1.0, tol=0)
    night_cust_cnt = night.groupby("customer_id")["order_id"].count()
    add_check("R9b", "Pandas night repeat rate % = SQL Q8 night repeat rate %",
              (night_cust_cnt >= 2).mean() * 100, q8["night_repeat_rate_pct"], tol=0.02)

    # 10. Raw waterfall row reconciliation
    add_check("R10a", "Raw - Dups = Rows after dedup",
              ps["raw_row_count"] - ps["duplicate_rows_removed_total"], ps["rows_after_dedup"], tol=0)
    add_check("R10b", "Delivered + Refunded + Cancelled (clean) = Rows after test removal",
              ps["delivered_orders_clean_16w"] + ps["refund_transactions_clean"] + ps["cancelled_orders_clean"],
              ps["rows_after_test_removal"], tol=0)
    add_check("R10c", "No duplicate order_ids in FACT_ORDERS",
              fo["order_id"].nunique(), len(fo), tol=0)

    # 11. Independent component formula check for CM
    recomputed_cm = (
        0.22 * (post["gmv"] - post["discount"] + post["signed_refund_gmv"])
        + post["delivery_fee"]
        - post["rider_cost"]
        - post["packaging_cost"]
        - post["store_night_cost"]
    )
    add_check("R11", "Independent CM formula = stored FACT_ORDERS contribution_margin",
              recomputed_cm.sum(), post["contribution_margin"].sum(), tol=0.05)

    # 12. SQL vs Pandas Q12 lift check
    q12_t = [r for r in sql_res["Q12"]["rows"] if r["experiment_group"] == "free_delivery"][0]
    q12_c = [r for r in sql_res["Q12"]["rows"] if r["experiment_group"] == "control"][0]
    pd_t_freq = len(night[night["experiment_group"] == "free_delivery"]) / grp_vc["free_delivery"]
    pd_c_freq = len(night[night["experiment_group"] == "control"]) / grp_vc["control"]
    add_check("R12a", "Pandas treatment night freq = SQL Q12", pd_t_freq, q12_t["night_orders_per_assigned_user"], tol=0.001)
    add_check("R12b", "Pandas control night freq = SQL Q12", pd_c_freq, q12_c["night_orders_per_assigned_user"], tol=0.001)

    n_pass = sum(1 for c in checks if c["status"] == "PASS")
    n_fail = sum(1 for c in checks if c["status"] == "FAIL")

    audit_out = {
        "total_checks": len(checks),
        "passed": n_pass,
        "failed": n_fail,
        "all_passed": n_fail == 0,
        "checks": checks,
    }
    with open(REPORTS_DIR / "reconciliation_audit.json", "w", encoding="utf-8") as fh:
        json.dump(audit_out, fh, indent=2)
    pd.DataFrame(checks).to_csv(REPORTS_DIR / "reconciliation_audit.csv", index=False)

    print(f"Reconciliation Audit: {n_pass}/{len(checks)} PASSED, {n_fail} FAILED")
    if n_fail > 0:
        for c in checks:
            if c["status"] == "FAIL":
                print("  FAILED:", c)
    return audit_out


if __name__ == "__main__":
    run_reconciliation_audit()
