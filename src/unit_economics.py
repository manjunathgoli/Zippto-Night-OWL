"""Phase 4 unit economics, break-even, and sensitivity analysis module."""

from __future__ import annotations

import json
from typing import Dict

import numpy as np
import pandas as pd

from src.data_loader import REPORTS_DIR, ensure_output_dirs, get_cost_params, load_processed_tables


def run_unit_economics() -> Dict[str, object]:
    ensure_output_dirs()
    tables = load_processed_tables()
    cost_sheet, rider_costs = get_cost_params()

    fo = tables["fact_orders"]
    fsn = tables["fact_store_nights"]
    post = fo[fo["is_post_launch"]].copy()
    night = post[post["is_night"]].copy()
    day = post[~post["is_night"]].copy()

    store_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    packaging_cost = float(cost_sheet["packaging_cost_per_order"])
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    night_rider_cost = float(rider_costs.loc[rider_costs["hour"] == 0, "rider_cost_per_order"].iloc[0])

    # 1. Core waterfall summary (post-launch)
    def summarize_seg(df: pd.DataFrame, label: str) -> dict:
        n = int(len(df))
        gross_gmv = float(df["gmv"].sum())
        discounts = float(df["discount"].sum())
        refunds = float(df["refund_amount"].sum())
        net_gmv = float(df["net_gmv"].sum())
        net_goods_margin = float(df["net_goods_margin"].sum())
        delivery_fee = float(df["delivery_fee"].sum())
        net_rev = float(df["net_revenue"].sum())
        rider_c = float(df["rider_cost"].sum())
        pkg_c = float(df["packaging_cost"].sum())
        overhead = float(df["store_night_cost"].sum())
        cm_pre_store = float(df["contribution_margin_pre_store"].sum())
        cm = float(df["contribution_margin"].sum())
        cm_after_refund = float(df["contribution_margin_after_refund"].sum())
        return {
            "segment": label,
            "delivered_orders": n,
            "gross_gmv_inr": round(gross_gmv, 2),
            "discounts_inr": round(discounts, 2),
            "refunds_inr": round(refunds, 2),
            "net_gmv_inr": round(net_gmv, 2),
            "net_goods_margin_inr": round(net_goods_margin, 2),
            "delivery_fee_revenue_inr": round(delivery_fee, 2),
            "net_revenue_inr": round(net_rev, 2),
            "rider_cost_inr": round(rider_c, 2),
            "packaging_cost_inr": round(pkg_c, 2),
            "store_night_overhead_inr": round(overhead, 2),
            "cm_pre_store_inr": round(cm_pre_store, 2),
            "total_cm_inr": round(cm, 2),
            "total_cm_after_refund_inr": round(cm_after_refund, 2),
            "per_order": {
                "aov_inr": round(gross_gmv / n, 2),
                "discount_inr": round(discounts / n, 2),
                "refund_inr": round(refunds / n, 2),
                "net_goods_margin_inr": round(net_goods_margin / n, 2),
                "delivery_fee_inr": round(delivery_fee / n, 2),
                "net_revenue_inr": round(net_rev / n, 2),
                "rider_cost_inr": round(rider_c / n, 2),
                "packaging_cost_inr": round(pkg_c / n, 2),
                "store_night_overhead_inr": round(overhead / n, 2),
                "cm_pre_store_inr": round(cm_pre_store / n, 2),
                "cm_inr": round(cm / n, 2),
                "cm_after_refund_inr": round(cm_after_refund / n, 2),
            },
        }

    financial_summary = {
        "night": summarize_seg(night, "Night"),
        "day": summarize_seg(day, "Day"),
        "total": summarize_seg(post, "Total"),
    }

    # 2. Night unit economics by experiment group (CRITICAL for CFO decision!)
    exp_night_ue = []
    for grp, gdf in night.groupby("experiment_group"):
        n = int(len(gdf))
        exp_night_ue.append({
            "experiment_group": grp,
            "night_orders": n,
            "aov_inr": round(float(gdf["gmv"].mean()), 2),
            "avg_discount_inr": round(float(gdf["discount"].mean()), 2),
            "avg_delivery_fee_inr": round(float(gdf["delivery_fee"].mean()), 2),
            "avg_net_revenue_inr": round(float(gdf["net_revenue"].mean()), 2),
            "avg_cm_pre_store_inr": round(float(gdf["contribution_margin_pre_store"].mean()), 2),
            "avg_overhead_allocated_inr": round(float(gdf["store_night_cost"].mean()), 2),
            "avg_cm_inr": round(float(gdf["contribution_margin"].mean()), 2),
            "total_cm_inr": round(float(gdf["contribution_margin"].sum()), 2),
            "total_delivery_fee_inr": round(float(gdf["delivery_fee"].sum()), 2),
        })

    # 3. City-level night unit economics & break-even volume
    city_ue = []
    for city in sorted(night["city"].unique()):
        c_night = night[night["city"] == city]
        c_sn = fsn[fsn["city"] == city]
        n = int(len(c_night))
        n_sn = int(len(c_sn))
        overhead = float(c_sn["store_night_cost"].sum())
        cm_pre_store_total = float(c_night["contribution_margin_pre_store"].sum())
        cm_pre_store_per_ord = cm_pre_store_total / n
        orders_per_sn = n / n_sn
        total_cm = cm_pre_store_total - overhead
        cm_per_ord = total_cm / n

        # Control-only pre-store CM/order (hypothetical: what if ₹25 fee charged to all?)
        ctrl_pre_store = float(
            c_night.loc[c_night["experiment_group"] == "control", "contribution_margin_pre_store"].mean()
        )
        be_orders_current = store_night_cost / cm_pre_store_per_ord
        be_orders_if_fee25 = store_night_cost / ctrl_pre_store

        city_ue.append({
            "city": city,
            "night_orders": n,
            "eligible_store_nights": n_sn,
            "orders_per_store_night": round(orders_per_sn, 2),
            "net_rev_per_order_inr": round(float(c_night["net_revenue"].mean()), 2),
            "cm_pre_store_per_order_inr": round(cm_pre_store_per_ord, 2),
            "overhead_per_order_inr": round(overhead / n, 2),
            "total_overhead_inr": round(overhead, 2),
            "total_cm_inr": round(total_cm, 2),
            "cm_per_order_inr": round(cm_per_ord, 2),
            "breakeven_orders_per_sn_current_mix": round(be_orders_current, 1),
            "gap_to_breakeven_current_mix": round(orders_per_sn - be_orders_current, 1),
            "cm_pre_store_control_fee25_inr": round(ctrl_pre_store, 2),
            "breakeven_orders_per_sn_fee25": round(be_orders_if_fee25, 1),
            "gap_to_breakeven_fee25": round(orders_per_sn - be_orders_if_fee25, 1),
            "hypothetical_cm_if_all_fee25_same_vol_inr": round(ctrl_pre_store * n - overhead, 2),
            "hypothetical_cm_per_order_fee25_same_vol_inr": round((ctrl_pre_store * n - overhead) / n, 2),
            "night_promo_orders": int(c_night["promo_code"].notna().sum()),
            "avg_discount_inr": round(float(c_night["discount"].mean()), 2),
        })

    # Overall break-even calculations
    overall_cm_pre_store = float(night["contribution_margin_pre_store"].mean())
    overall_ctrl_cm_pre_store = float(
        night.loc[night["experiment_group"] == "control", "contribution_margin_pre_store"].mean()
    )
    overall_free_cm_pre_store = float(
        night.loc[night["experiment_group"] == "free_delivery", "contribution_margin_pre_store"].mean()
    )
    n_total_sn = int(len(fsn))
    total_oh = float(fsn["store_night_cost"].sum())

    breakeven = {
        "eligible_store_nights": n_total_sn,
        "total_store_night_overhead_inr": round(total_oh, 2),
        "actual_avg_orders_per_store_night": round(len(night) / n_total_sn, 2),
        "current_mix_cm_pre_store_inr": round(overall_cm_pre_store, 2),
        "current_mix_breakeven_orders_per_sn": round(store_night_cost / overall_cm_pre_store, 1),
        "current_mix_breakeven_total_night_orders": round(total_oh / overall_cm_pre_store, 0),
        "fee25_control_cm_pre_store_inr": round(overall_ctrl_cm_pre_store, 2),
        "fee25_breakeven_orders_per_sn": round(store_night_cost / overall_ctrl_cm_pre_store, 1),
        "fee0_free_cm_pre_store_inr": round(overall_free_cm_pre_store, 2),
        "fee0_breakeven_orders_per_sn": round(store_night_cost / overall_free_cm_pre_store, 1),
        "required_volume_lift_current_mix_pct": round(
            ((store_night_cost / overall_cm_pre_store) / (len(night) / n_total_sn) - 1) * 100, 1
        ),
    }

    # 4. Hypothetical Sensitivity Scenarios (explicitly labeled hypothetical)
    base_n = len(night)
    base_rev_no_fee = float((night["net_goods_margin"]).sum())
    base_fee_avg = float(night["delivery_fee"].mean())
    base_ngm_avg = float(night["net_goods_margin"].mean())

    def eval_scenario(
        name: str,
        cities_kept: list[str],
        fee_inr: float,
        rider_delta: float = 0.0,
        vol_mult: float = 1.0,
        oh_per_sn: float = store_night_cost,
        disc_mult: float = 1.0,
        note: str = "",
    ) -> dict:
        sub = night[night["city"].isin(cities_kept)]
        sub_sn = fsn[fsn["city"].isin(cities_kept)]
        n_ord = len(sub) * vol_mult
        n_sn = len(sub_sn)
        ngm_avg = float(sub["net_goods_margin"].mean()) + (
            (1.0 - disc_mult) * gm_rate * float(sub["discount"].mean())
        )
        net_rev = n_ord * (ngm_avg + fee_inr)
        rider_c = n_ord * (night_rider_cost + rider_delta)
        pkg_c = n_ord * packaging_cost
        oh = n_sn * oh_per_sn
        cm = net_rev - rider_c - pkg_c - oh
        return {
            "scenario": name,
            "label": "HYPOTHETICAL",
            "cities": ", ".join(cities_kept),
            "assumed_fee_inr": fee_inr,
            "assumed_rider_cost_inr": night_rider_cost + rider_delta,
            "assumed_overhead_per_sn_inr": oh_per_sn,
            "assumed_volume_mult": vol_mult,
            "est_night_orders": round(n_ord, 0),
            "est_store_nights": n_sn,
            "est_cm_inr": round(cm, 2),
            "est_cm_per_order_inr": round(cm / n_ord, 2),
            "note": note,
        }

    all_cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    sensitivity_scenarios = [
        eval_scenario("Baseline (Observed Mix)", all_cities, base_fee_avg, 0.0, 1.0, store_night_cost, 1.0, "Actual 8-week mix (~₹11.58 avg fee)"),
        eval_scenario("All 4 Cities | Remove Free Delivery (₹25 fee, same vol)", all_cities, 25.0, 0.0, 1.0, store_night_cost, 1.0, "Assumes no volume loss post-novelty"),
        eval_scenario("All 4 Cities | ₹25 fee, -10% conservative volume", all_cities, 25.0, 0.0, 0.90, store_night_cost, 1.0, "Stress-tests fee elasticity"),
        eval_scenario("All 4 Cities | ₹35 fee, same vol", all_cities, 35.0, 0.0, 1.0, store_night_cost, 1.0, "Higher night convenience fee"),
        eval_scenario("All 4 Cities | +20% Volume (current fee mix)", all_cities, base_fee_avg, 0.0, 1.20, store_night_cost, 1.0, "Organic demand growth"),
        eval_scenario("All 4 Cities | -20% Volume (current fee mix)", all_cities, base_fee_avg, 0.0, 0.80, store_night_cost, 1.0, "Downside volume shock"),
        eval_scenario("All 4 Cities | Rider Cost +₹10/order (₹68)", all_cities, base_fee_avg, 10.0, 1.0, store_night_cost, 1.0, "Night rider wage inflation"),
        eval_scenario("All 4 Cities | Store Overhead -25% (₹1,725/night)", all_cities, base_fee_avg, 0.0, 1.0, store_night_cost * 0.75, 1.0, "Shared/lean night staffing"),
        eval_scenario("BLR + MUM Only | Current fee mix", ["Bengaluru", "Mumbai"], base_fee_avg, 0.0, 1.0, store_night_cost, 1.0, "Pause GUR & HYD only"),
        eval_scenario("BLR + MUM Only | ₹25 fee, same vol", ["Bengaluru", "Mumbai"], 25.0, 0.0, 1.0, store_night_cost, 1.0, "Pause GUR & HYD + end free delivery"),
        eval_scenario("BLR + MUM Only | ₹25 fee, -10% conservative vol", ["Bengaluru", "Mumbai"], 25.0, 0.0, 0.90, store_night_cost, 1.0, "Pause GUR & HYD + ₹25 fee + elasticity"),
        eval_scenario("BLR + MUM Only | ₹25 fee, 2 stores/city? (same vol, -50% OH)", ["Bengaluru", "Mumbai"], 25.0, 0.0, 1.0, store_night_cost * 0.5, 1.0, "Hub consolidation to 2 dark stores/city"),
    ]

    # 5. Refund impact & promo impact check
    promo_night = (
        night.assign(promo=night["promo_code"].fillna("NONE"))
        .groupby("promo", as_index=False)
        .agg(
            orders=("order_id", "count"),
            aov_inr=("gmv", "mean"),
            avg_discount_inr=("discount", "mean"),
            total_discount_inr=("discount", "sum"),
            avg_cm_pre_store_inr=("contribution_margin_pre_store", "mean"),
            avg_cm_inr=("contribution_margin", "mean"),
        )
    )
    promo_records = json.loads(promo_night.round(2).to_json(orient="records"))

    # 6. Night-store volume vs CM/order curve (store-night level)
    sn_merged = fsn.merge(
        night.groupby(["store_id", "order_date"], as_index=False).agg(
            cm_pre_store=("contribution_margin_pre_store", "sum")
        ),
        on=["store_id", "order_date"],
        how="left",
    )
    sn_merged["cm_pre_store"] = sn_merged["cm_pre_store"].fillna(0.0)
    sn_merged["store_night_cm"] = sn_merged["cm_pre_store"] - sn_merged["store_night_cost"]
    sn_merged["cm_per_order"] = np.where(
        sn_merged["night_orders"] > 0,
        sn_merged["store_night_cm"] / sn_merged["night_orders"],
        np.nan,
    )
    volume_bins = pd.cut(
        sn_merged["night_orders"], bins=[0, 20, 30, 40, 50, 70],
        labels=["10–20", "21–30", "31–40", "41–50", "51–66"],
    )
    vol_curve = (
        sn_merged.groupby(volume_bins, observed=False)
        .agg(
            store_nights=("store_id", "count"),
            avg_orders=("night_orders", "mean"),
            avg_store_night_cm_inr=("store_night_cm", "mean"),
            avg_cm_per_order_inr=("cm_per_order", "mean"),
            pct_profitable_nights=("store_night_cm", lambda s: (s > 0).mean() * 100),
        )
        .reset_index()
        .rename(columns={"night_orders": "orders_bin"})
    )
    vol_curve_records = json.loads(vol_curve.round(2).to_json(orient="records"))

    # 7. Store-level summary table
    store_stats = (
        night.groupby(["store_id", "city"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gross_gmv_inr=("gmv", "sum"),
            net_rev_inr=("net_revenue", "sum"),
            rider_cost_inr=("rider_cost", "sum"),
            packaging_cost_inr=("packaging_cost", "sum"),
            cm_pre_store_inr=("contribution_margin_pre_store", "sum"),
        )
        .merge(
            fsn.groupby(["store_id", "city"], as_index=False).agg(
                eligible_nights=("order_date", "count"),
                overhead_inr=("store_night_cost", "sum"),
            ),
            on=["store_id", "city"],
            how="right",
        )
    )
    store_stats["orders_per_sn"] = (store_stats["night_orders"] / store_stats["eligible_nights"]).round(2)
    store_stats["total_cm_inr"] = (store_stats["cm_pre_store_inr"] - store_stats["overhead_inr"]).round(2)
    store_stats["cm_per_order_inr"] = (store_stats["total_cm_inr"] / store_stats["night_orders"]).round(2)
    store_stats = store_stats.sort_values("cm_per_order_inr")
    store_records = json.loads(store_stats.round(2).to_json(orient="records"))

    # 8. Delivery-fee subsidy breakdown
    free_night = night[night["experiment_group"] == "free_delivery"]
    subsidy_impact = {
        "free_delivery_night_orders": int(len(free_night)),
        "waived_fee_per_order_inr": 25.0,
        "total_waived_delivery_fees_inr": round(float(len(free_night) * 25.0), 2),
        "share_of_total_night_cm_loss_if_compared_pct": round(
            float(len(free_night) * 25.0) / abs(financial_summary["night"]["total_cm_inr"]) * 100, 1
        ),
        "note": "Total waived delivery fees on free_delivery orders = ₹393,850 (static accounting subsidy; ignores volume elasticity).",
    }

    out = {
        "financial_summary": financial_summary,
        "night_by_experiment_group": exp_night_ue,
        "city_night_ue": city_ue,
        "breakeven": breakeven,
        "sensitivity_scenarios": sensitivity_scenarios,
        "promo_night": promo_records,
        "store_night_volume_curve": vol_curve_records,
        "store_level_night_ue": store_records,
        "subsidy_impact": subsidy_impact,
    }
    with open(REPORTS_DIR / "unit_economics_results.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    pd.DataFrame(sensitivity_scenarios).to_csv(REPORTS_DIR / "sensitivity_scenarios.csv", index=False)
    print(f"Saved unit economics results to {REPORTS_DIR / 'unit_economics_results.json'}")
    return out


if __name__ == "__main__":
    res = run_unit_economics()
    print("\n--- NIGHT UE BY EXPERIMENT GROUP ---")
    print(json.dumps(res["night_by_experiment_group"], indent=2))
    print("\n--- CITY NIGHT UE & BREAKEVEN ---")
    print(json.dumps(res["city_night_ue"], indent=2))
    print("\n--- OVERALL BREAKEVEN ---")
    print(json.dumps(res["breakeven"], indent=2))
    print("\n--- VOLUME CURVE ---")
    print(json.dumps(res["store_night_volume_curve"], indent=2))
    print("\n--- SENSITIVITY SCENARIOS ---")
    for sc in res["sensitivity_scenarios"]:
        print(f"  {sc['scenario']}: CM={sc['est_cm_inr']:,.0f} ({sc['est_cm_per_order_inr']:.2f}/ord)")
