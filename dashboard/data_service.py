"""Cached data loading, global filtering, and verified analytical helpers for the UI."""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, Tuple

import pandas as pd
import streamlit as st

from src.data_loader import AUDIT_DIR, REPORTS_DIR, load_processed_tables

ALL_HOUR_BANDS = [
    "00:00–01:59 (Early Night)",
    "02:00–03:59 (Late Night)",
    "06:00–11:59 (Morning)",
    "12:00–16:59 (Afternoon)",
    "17:00–21:59 (Evening Peak)",
    "22:00–23:59 (Late Evening)",
]
ALL_EXP_GROUPS = ["free_delivery", "control"]
ALL_TYPES = ["Night", "Day"]
DEFAULT_START_DATE = date(2026, 9, 28)  # Launch date (Week 9)
DEFAULT_END_DATE = date(2026, 11, 22)   # End of Week 16
MIN_DATASET_DATE = date(2026, 8, 3)     # Week 1 start
MAX_DATASET_DATE = date(2026, 11, 22)


# cache_resource shares one read-only copy; cache_data would copy every table on each call.
@st.cache_resource(show_spinner="Loading Zippto Night Owl data...")
def load_bundle() -> Dict[str, Any]:
    """Load all processed DuckDB tables & validated JSON/CSV analytical artifacts once."""
    tables = load_processed_tables()
    fo = tables["fact_orders"].copy()
    fo["order_date_only"] = pd.to_datetime(fo["order_date"]).dt.date

    fsn = tables["fact_store_nights"].copy()
    fsn["order_date_only"] = pd.to_datetime(fsn["order_date"]).dt.date

    with open(AUDIT_DIR / "pipeline_summary.json", "r", encoding="utf-8") as fh:
        ps = json.load(fh)
    with open(REPORTS_DIR / "unit_economics_results.json", "r", encoding="utf-8") as fh:
        ue = json.load(fh)
    with open(REPORTS_DIR / "experiment_results.json", "r", encoding="utf-8") as fh:
        exp = json.load(fh)
    with open(REPORTS_DIR / "forecast_results.json", "r", encoding="utf-8") as fh:
        fc = json.load(fh)
    with open(REPORTS_DIR / "reconciliation_audit.json", "r", encoding="utf-8") as fh:
        recon = json.load(fh)
    with open(REPORTS_DIR / "sql_results.json", "r", encoding="utf-8") as fh:
        sql_res = json.load(fh)

    dq_summary = pd.read_csv(AUDIT_DIR / "data_quality_summary.csv")
    city_audit = pd.read_csv(AUDIT_DIR / "city_mapping_audit.csv")

    return {
        "fact_orders": fo,
        "fact_store_nights": fsn,
        "fact_refunds": tables["fact_refunds"],
        "fact_cancelled": tables["fact_cancelled"],
        "dim_stores": tables["dim_stores"],
        "dim_experiment": tables["dim_experiment"],
        "dim_rider_cost": tables["dim_rider_cost"],
        "cities": sorted(fo["city"].unique().tolist()),
        "ps": ps,
        "ue": ue,
        "exp": exp,
        "fc": fc,
        "recon": recon,
        "sql_res": sql_res,
        "dq_summary": dq_summary,
        "city_audit": city_audit,
    }


def get_filter_state() -> Dict[str, Any]:
    """Read active global sidebar filter selections from session state."""
    return {
        "date_range": st.session_state.get("g_date_range", (DEFAULT_START_DATE, DEFAULT_END_DATE)),
        "cities": st.session_state.get("g_cities", ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
        "order_types": st.session_state.get("g_types", ALL_TYPES),
        "hour_bands": st.session_state.get("g_bands", ALL_HOUR_BANDS),
        "exp_groups": st.session_state.get("g_exp", ALL_EXP_GROUPS),
    }


def filter_orders(
    bundle: Dict[str, Any],
    filters: Dict[str, Any],
    *,
    ignore_types: bool = False,
    ignore_exp: bool = False,
    ignore_bands: bool = False,
    only_night: bool = False,
) -> pd.DataFrame:
    """Filter fact_orders consistently with optional page-level overrides."""
    fo = bundle["fact_orders"]
    cities = filters["cities"]
    if not cities:
        return fo.iloc[0:0].copy()

    dr = filters["date_range"]
    if isinstance(dr, (list, tuple)) and len(dr) == 2:
        start_d, end_d = dr[0], dr[1]
    elif isinstance(dr, (list, tuple)) and len(dr) == 1:
        start_d = end_d = dr[0]
    else:
        start_d, end_d = DEFAULT_START_DATE, DEFAULT_END_DATE

    mask = (
        fo["order_date_only"].between(start_d, end_d)
        & fo["city"].isin(cities)
    )
    if only_night:
        mask &= fo["is_night"]
    elif not ignore_types:
        types = filters["order_types"]
        if not types:
            return fo.iloc[0:0].copy()
        mask &= fo["order_type"].isin(types)

    if not ignore_bands:
        bands = filters["hour_bands"]
        if not bands:
            return fo.iloc[0:0].copy()
        mask &= fo["hour_band"].isin(bands)

    if not ignore_exp:
        exps = filters["exp_groups"]
        if not exps:
            return fo.iloc[0:0].copy()
        mask &= fo["experiment_group"].isin(exps)

    return fo.loc[mask].copy()


def filter_store_nights(bundle: Dict[str, Any], filters: Dict[str, Any], city_override: list[str] | None = None) -> pd.DataFrame:
    """Return matching eligible store-night calendar rows (always includes zero-order nights)."""
    fsn = bundle["fact_store_nights"]
    cities = city_override if city_override is not None else filters["cities"]
    if not cities:
        return fsn.iloc[0:0].copy()
    dr = filters["date_range"]
    if isinstance(dr, (list, tuple)) and len(dr) == 2:
        start_d, end_d = dr[0], dr[1]
    elif isinstance(dr, (list, tuple)) and len(dr) == 1:
        start_d = end_d = dr[0]
    else:
        start_d, end_d = DEFAULT_START_DATE, DEFAULT_END_DATE
    return fsn.loc[fsn["order_date_only"].between(start_d, end_d) & fsn["city"].isin(cities)].copy()


def compute_overhead_for_slice(
    df: pd.DataFrame,
    bundle: Dict[str, Any],
    filters: Dict[str, Any],
    *,
    city_override: list[str] | None = None,
    ignore_exp: bool = False,
    ignore_bands: bool = False,
    include_night: bool = True,
) -> Tuple[float, pd.DataFrame]:
    """Return (overhead_inr, matching_store_nights_df) without double-counting or dropping zero-order nights."""
    if not include_night or len(df) == 0:
        return 0.0, bundle["fact_store_nights"].iloc[0:0].copy()

    fsn_sub = filter_store_nights(bundle, filters, city_override=city_override)
    full_exp = ignore_exp or set(filters["exp_groups"]) == set(ALL_EXP_GROUPS)
    full_bands = ignore_bands or set(filters["hour_bands"]) == set(ALL_HOUR_BANDS)
    if full_exp and full_bands:
        return float(fsn_sub["store_night_cost"].sum()), fsn_sub
    return float(df.loc[df["is_night"], "store_night_cost"].sum()), fsn_sub


def summarize_orders(
    df: pd.DataFrame,
    overhead_inr: float,
) -> Dict[str, float]:
    """Single source of truth for KPI cards across all pages (matches SQL formulas)."""
    n = int(len(df))
    if n == 0:
        return {
            "orders": 0, "night_orders": 0, "day_orders": 0,
            "gross_gmv": 0.0, "net_gmv": 0.0, "aov": 0.0,
            "discounts": 0.0, "refunds": 0.0, "refund_rate_pct": 0.0,
            "net_goods_margin": 0.0, "delivery_fee": 0.0, "net_revenue": 0.0,
            "rider_cost": 0.0, "packaging_cost": 0.0, "overhead": 0.0,
            "cm_pre_store": 0.0, "cm": 0.0, "cm_per_order": 0.0,
            "night_share_pct": 0.0, "on_time_pct": 0.0,
            "night_customers": 0, "night_repeaters": 0, "night_repeat_rate_pct": 0.0,
            "avg_night_orders_per_buyer": 0.0, "avg_delivered_min": 0.0, "avg_promised_min": 0.0,
        }

    gross_gmv = float(df["gmv"].sum())
    refunds = float(df["refund_amount"].sum())
    discounts = float(df["discount"].sum())
    net_gmv = float(df["net_gmv"].sum())
    ngm = float(df["net_goods_margin"].sum())
    fee = float(df["delivery_fee"].sum())
    net_rev = float(df["net_revenue"].sum())
    rider = float(df["rider_cost"].sum())
    pkg = float(df["packaging_cost"].sum())
    cm_pre_store = float(df["contribution_margin_pre_store"].sum())
    cm = cm_pre_store - overhead_inr

    valid_del = df[df["has_valid_delivery_time"]]
    on_time_pct = float((valid_del["delivered_minutes"] <= valid_del["promised_minutes"]).mean() * 100) if len(valid_del) else 0.0
    avg_del_min = float(valid_del["delivered_minutes"].mean()) if len(valid_del) else 0.0
    avg_prom_min = float(valid_del["promised_minutes"].mean()) if len(valid_del) else 0.0

    night_df = df[df["is_night"]]
    n_night = int(len(night_df))
    if n_night > 0:
        vc = night_df.groupby("customer_id")["order_id"].count()
        n_cust = int(len(vc))
        n_rep = int((vc >= 2).sum())
        rep_rate = n_rep / n_cust * 100
        avg_n_ord = n_night / n_cust
    else:
        n_cust = n_rep = 0
        rep_rate = avg_n_ord = 0.0

    return {
        "orders": n,
        "night_orders": n_night,
        "day_orders": n - n_night,
        "gross_gmv": gross_gmv,
        "net_gmv": net_gmv,
        "aov": gross_gmv / n,
        "discounts": discounts,
        "refunds": refunds,
        "refund_rate_pct": (refunds / gross_gmv * 100) if gross_gmv > 0 else 0.0,
        "net_goods_margin": ngm,
        "delivery_fee": fee,
        "net_revenue": net_rev,
        "rider_cost": rider,
        "packaging_cost": pkg,
        "overhead": overhead_inr,
        "cm_pre_store": cm_pre_store,
        "cm": cm,
        "cm_per_order": cm / n,
        "night_share_pct": n_night / n * 100,
        "on_time_pct": on_time_pct,
        "night_customers": n_cust,
        "night_repeaters": n_rep,
        "night_repeat_rate_pct": rep_rate,
        "avg_night_orders_per_buyer": avg_n_ord,
        "avg_delivered_min": avg_del_min,
        "avg_promised_min": avg_prom_min,
    }


def date_range_label(filters: Dict[str, Any]) -> str:
    dr = filters["date_range"]
    if isinstance(dr, (list, tuple)) and len(dr) == 2:
        return f"{dr[0].strftime('%d %b %Y')} – {dr[1].strftime('%d %b %Y')}"
    if isinstance(dr, (list, tuple)) and len(dr) == 1:
        return dr[0].strftime("%d %b %Y")
    return "28 Sep 2026 – 22 Nov 2026"
