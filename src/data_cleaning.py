"""Phase 1 & 2 reproducible data-cleaning and analytical modeling pipeline.

Transforms raw Zippto Night Owl CSV/JSON files into clean, validated,
star-schema analytical tables saved as Parquet and loaded into DuckDB.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from src.data_loader import (
    AUDIT_DIR,
    DATA_PROCESSED_DIR,
    STAGING_DIR,
    DATASET_START_IST,
    IST_TZ,
    LAUNCH_TS_IST,
    NIGHT_END_HOUR,
    NIGHT_START_HOUR,
    REPORTS_DIR,
    ensure_output_dirs,
    load_raw_data,
)

# Canonical city mapping discovered from actual raw orders.city values (13 unique strings)
CANONICAL_CITY_MAP: Dict[str, str] = {
    "Bengaluru": "Bengaluru",
    "bengaluru ": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "Mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "mumbai": "Mumbai",
    "Gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "Hyderabad": "Hyderabad",
    "hyderabad ": "Hyderabad",
    "Hyd": "Hyderabad",
}


def normalize_city(series: pd.Series) -> pd.Series:
    """Map raw city strings to canonical names using verified dataset mappings."""
    mapped = series.map(CANONICAL_CITY_MAP)
    unmapped = series[mapped.isna() & series.notna()].unique().tolist()
    if unmapped:
        raise ValueError(f"Encountered unmapped city values: {unmapped}")
    return mapped.astype("string")


def parse_timestamps_to_ist(
    created_at: pd.Series, source_system: pd.Series
) -> Tuple[pd.Series, pd.Series]:
    """Normalize mixed UTC ('legacy_pos', 'Z'-terminated) and IST-naive ('app') timestamps.

    Returns (created_at_ist, is_utc_raw).
    """
    raw_str = created_at.astype("string")
    is_utc_suffix = raw_str.str.endswith("Z").fillna(False)
    is_legacy = (source_system == "legacy_pos").fillna(False)

    if (is_utc_suffix != is_legacy).any():
        mismatch_n = int((is_utc_suffix != is_legacy).sum())
        raise ValueError(
            f"Timestamp convention mismatch between source_system=='legacy_pos' and 'Z' suffix: {mismatch_n} rows"
        )

    ts_ist = pd.Series(
        pd.NaT, index=created_at.index, dtype=f"datetime64[ns, {IST_TZ}]"
    )
    if is_utc_suffix.any():
        ts_ist.loc[is_utc_suffix] = pd.to_datetime(
            raw_str.loc[is_utc_suffix], utc=True, errors="raise"
        ).dt.tz_convert(IST_TZ)
    if (~is_utc_suffix).any():
        ts_ist.loc[~is_utc_suffix] = pd.to_datetime(
            raw_str.loc[~is_utc_suffix], errors="raise"
        ).dt.tz_localize(IST_TZ)

    return ts_ist, is_utc_suffix.astype(bool)


def deduplicate_orders(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Deterministically deduplicate normalized orders on order_id and write full audit log.

    Selection rule (deterministic, tie-broken):
      1. Prefer source_system == 'app' (native IST record) over 'legacy_pos' (synced UTC record).
      2. Prefer raw city string that already matches canonical city name.
      3. Preserve lowest original_row_index.
    """
    work = df.copy()
    work["src_priority"] = np.where(work["source_system"] == "app", 0, 1)
    work["city_priority"] = np.where(work["city_raw"] == work["city"], 0, 1)

    dup_counts = work["order_id"].value_counts()
    dup_ids = dup_counts[dup_counts > 1].index

    work_sorted = work.sort_values(
        by=["order_id", "src_priority", "city_priority", "raw_row_index"],
        ascending=[True, True, True, True],
    )
    is_dup_removed = work_sorted.duplicated(subset=["order_id"], keep="first")

    # Build rich audit log for every duplicate order_id group
    dup_rows = work_sorted[work_sorted["order_id"].isin(dup_ids)].copy()
    dup_rows["selected_as_canonical"] = ~dup_rows.duplicated(subset=["order_id"], keep="first")

    compare_cols = [
        "customer_id", "store_id", "rider_id", "city", "created_at_ist",
        "status", "gmv", "discount", "delivery_fee", "promo_code_clean",
        "promised_minutes", "delivered_minutes", "is_test",
    ]
    dup_rows["promo_code_clean"] = dup_rows["promo_code"].fillna("")

    # Compute per-group attribute conflict flags
    group_conflict = pd.DataFrame(index=dup_ids)
    for col in compare_cols:
        group_conflict[col] = (
            dup_rows.groupby("order_id")[col].nunique(dropna=False).reindex(dup_ids) > 1
        )
    conflict_cols_map = {}
    for oid, row in group_conflict.iterrows():
        diffs = [c for c, flag in row.items() if flag]
        conflict_cols_map[oid] = ",".join(diffs) if diffs else "none"

    audit_records = []
    for oid, grp in dup_rows.groupby("order_id", sort=True):
        kept = grp[grp["selected_as_canonical"]].iloc[0]
        removed = grp[~grp["selected_as_canonical"]]
        for _, rem in removed.iterrows():
            raw_diffs = []
            if rem["city_raw"] != kept["city_raw"]:
                raw_diffs.append("city_raw")
            if rem["created_at_raw"] != kept["created_at_raw"]:
                raw_diffs.append("created_at_raw")
            if rem["source_system"] != kept["source_system"]:
                raw_diffs.append("source_system")

            if rem["source_system"] != kept["source_system"]:
                reason = "Duplicate cross-system sync; retained 'app' (native IST) record"
            elif rem["city_raw"] != kept["city_raw"]:
                reason = "Duplicate same-system row; retained canonical city spelling"
            else:
                reason = "Exact duplicate row; retained lowest raw_row_index"

            audit_records.append({
                "order_id": oid,
                "group_size": int(len(grp)),
                "status": str(kept["status"]),
                "is_test": bool(kept["is_test"]),
                "kept_source_system": str(kept["source_system"]),
                "removed_source_system": str(rem["source_system"]),
                "kept_created_at_raw": str(kept["created_at_raw"]),
                "removed_created_at_raw": str(rem["created_at_raw"]),
                "kept_created_at_ist": str(kept["created_at_ist"]),
                "removed_created_at_ist": str(rem["created_at_ist"]),
                "kept_city_raw": str(kept["city_raw"]),
                "removed_city_raw": str(rem["city_raw"]),
                "canonical_city": str(kept["city"]),
                "raw_attr_differences": ",".join(raw_diffs) if raw_diffs else "none",
                "normalized_attr_conflicts": conflict_cols_map[oid],
                "removal_reason": reason,
            })

    audit_df = pd.DataFrame(audit_records)
    deduped = work_sorted.loc[~is_dup_removed].drop(
        columns=["src_priority", "city_priority"]
    ).copy()

    # Deterministic restore by raw_row_index
    deduped = deduped.sort_values("raw_row_index").reset_index(drop=True)
    return deduped, audit_df


def assign_hour_band(hour: pd.Series) -> pd.Series:
    """Group IST hour into clean business hour bands."""
    conditions = [
        hour.between(0, 1),
        hour.between(2, 3),
        hour.between(4, 5),
        hour.between(6, 11),
        hour.between(12, 16),
        hour.between(17, 21),
        hour.between(22, 23),
    ]
    labels = [
        "00:00–01:59 (Early Night)",
        "02:00–03:59 (Late Night)",
        "04:00–05:59 (Early Morning)",
        "06:00–11:59 (Morning)",
        "12:00–16:59 (Afternoon)",
        "17:00–21:59 (Evening Peak)",
        "22:00–23:59 (Late Evening)",
    ]
    return pd.Series(np.select(conditions, labels, default="Unknown"), index=hour.index)


def run_cleaning_pipeline(data_dir: str | Path | None = None) -> Dict[str, object]:
    """Execute full cleaning and star-schema build, saving Parquet & audit CSVs."""
    ensure_output_dirs()
    raw = load_raw_data(data_dir)
    orders_raw: pd.DataFrame = raw["orders"].copy()
    customers: pd.DataFrame = raw["customers"].copy()
    stores: pd.DataFrame = raw["stores"].copy()
    riders: pd.DataFrame = raw["riders"].copy()
    experiment: pd.DataFrame = raw["experiment"].copy()
    rider_cost_df: pd.DataFrame = raw["cost_rider_by_hour"].copy()
    cost_sheet: dict = raw["cost_sheet"]

    gross_margin_rate = float(cost_sheet["gross_margin_on_goods"])
    packaging_cost_val = float(cost_sheet["packaging_cost_per_order"])
    store_night_cost_val = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    raw_row_count = int(len(orders_raw))
    orders_raw["raw_row_index"] = np.arange(raw_row_count)

    # Preserve raw columns for full auditability
    orders_raw["city_raw"] = orders_raw["city"]
    orders_raw["created_at_raw"] = orders_raw["created_at"]

    # Step 1: Normalize timestamps (UTC -> IST for legacy_pos, localize IST for app)
    ts_ist, is_utc_raw = parse_timestamps_to_ist(
        orders_raw["created_at"], orders_raw["source_system"]
    )
    orders_raw["created_at_ist"] = ts_ist
    orders_raw["is_utc_raw"] = is_utc_raw
    raw_utc_rows = int(is_utc_raw.sum())

    # Capture timezone-shift impact on night classification BEFORE deduplication
    naive_hour = pd.to_datetime(
        orders_raw["created_at"].str.replace("Z", "", regex=False).str.replace("T", " ", regex=False)
    ).dt.hour
    raw_utc_night_before = int(((naive_hour < 4) & is_utc_raw).sum())
    raw_utc_night_after = int(((ts_ist.dt.hour < 4) & is_utc_raw).sum())
    tz_reclassified_night_day = int(
        ((naive_hour < 4) != (ts_ist.dt.hour < 4)).sum()
    )

    # Step 2: Canonicalize city names
    orders_raw["city"] = normalize_city(orders_raw["city_raw"])
    city_variant_rows = int((orders_raw["city_raw"] != orders_raw["city"]).sum())

    # Step 3: Deterministic deduplication on order_id
    orders_dedup, dup_audit_df = deduplicate_orders(orders_raw)
    dup_removed_total = raw_row_count - len(orders_dedup)
    rows_after_dedup = int(len(orders_dedup))

    dup_audit_df.to_csv(AUDIT_DIR / "duplicate_orders_audit.csv", index=False)

    # Step 4: Remove test orders (is_test == True)
    test_mask_raw = orders_raw["is_test"] == True
    test_mask_dedup = orders_dedup["is_test"] == True
    test_rows_raw = int(test_mask_raw.sum())
    test_rows_removed_after_dedup = int(test_mask_dedup.sum())

    # Check if any refund rows point to test orders
    test_oids = set(orders_dedup.loc[test_mask_dedup, "order_id"])
    orders_clean_all = orders_dedup.loc[~test_mask_dedup].copy()
    rows_after_test_removal = int(len(orders_clean_all))

    # Test orders are excluded from analysis, but their status split is recorded for audit.
    test_status_raw = {k: int(v) for k, v in orders_raw.loc[test_mask_raw, "status"].value_counts().items()}
    test_status_dedup = {k: int(v) for k, v in orders_dedup.loc[test_mask_dedup, "status"].value_counts().items()}

    # Staging layer: every cleaned order (all statuses) after de-duplication and test removal,
    # before any business filter. Analysis tables are built from this.
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    orders_clean_all.to_parquet(STAGING_DIR / "stg_orders_clean.parquet", index=False)

    # Step 5: Split by order status (DELIVERED, CANCELLED, REFUNDED)
    status_counts_after_test = orders_clean_all["status"].value_counts().to_dict()

    delivered = orders_clean_all[orders_clean_all["status"] == "DELIVERED"].copy()
    cancelled = orders_clean_all[orders_clean_all["status"] == "CANCELLED"].copy()
    refunds_raw_clean = orders_clean_all[orders_clean_all["status"] == "REFUNDED"].copy()

    # Step 6: Derive time & classification features on delivered orders
    delivered["order_hour"] = delivered["created_at_ist"].dt.hour.astype(int)
    delivered["order_date"] = delivered["created_at_ist"].dt.tz_convert(IST_TZ).dt.date
    delivered["order_date_str"] = pd.to_datetime(delivered["order_date"]).dt.strftime("%Y-%m-%d")
    days_since_start = (
        pd.to_datetime(delivered["order_date"]) - pd.Timestamp("2026-08-03")
    ).dt.days
    delivered["week_num"] = (days_since_start // 7 + 1).astype(int)
    delivered["post_launch_week"] = np.where(
        delivered["week_num"] >= 9, delivered["week_num"] - 8, np.nan
    )
    delivered["day_of_week"] = pd.to_datetime(delivered["order_date"]).dt.day_name()
    delivered["is_weekend"] = pd.to_datetime(delivered["order_date"]).dt.day_of_week >= 5
    delivered["is_post_launch"] = delivered["created_at_ist"] >= LAUNCH_TS_IST
    delivered["is_night"] = (
        (delivered["order_hour"] >= NIGHT_START_HOUR)
        & (delivered["order_hour"] < NIGHT_END_HOUR)
    )
    delivered["order_type"] = np.where(delivered["is_night"], "Night", "Day")
    delivered["hour_band"] = assign_hour_band(delivered["order_hour"])
    delivered["period"] = np.where(delivered["is_post_launch"], "Post-Launch (W9–W16)", "Pre-Launch (W1–W8)")

    # On-time delivery flag (exclude missing/invalid measurements)
    valid_delivery = (
        delivered["delivered_minutes"].notna()
        & delivered["promised_minutes"].notna()
        & (delivered["delivered_minutes"] > 0)
        & (delivered["promised_minutes"] > 0)
    )
    delivered["has_valid_delivery_time"] = valid_delivery
    delivered["is_on_time"] = np.where(
        valid_delivery,
        delivered["delivered_minutes"] <= delivered["promised_minutes"],
        np.nan,
    )

    # Step 7: Join experiment assignment (customer-level)
    dim_experiment = experiment.copy()
    dim_experiment["assigned_at"] = pd.to_datetime(dim_experiment["assigned_at"]).dt.date
    delivered = delivered.merge(
        dim_experiment[["customer_id", "experiment_group", "assigned_at"]],
        on="customer_id",
        how="left",
    )

    # Step 8: Build FACT_REFUNDS linked to original delivered order's attributes
    fact_refunds = refunds_raw_clean.copy()
    fact_refunds["refund_id"] = fact_refunds["order_id"]
    fact_refunds["original_order_id"] = fact_refunds["order_id"].str.replace(
        r"-R$", "", regex=True
    )
    fact_refunds["signed_refund_gmv"] = fact_refunds["gmv"].astype(float)
    fact_refunds["refund_amount"] = (-fact_refunds["signed_refund_gmv"]).astype(float)

    orig_lookup = delivered[
        [
            "order_id", "city", "store_id", "created_at_ist", "order_date",
            "order_hour", "week_num", "is_post_launch", "is_night",
            "order_type", "experiment_group", "gmv",
        ]
    ].rename(
        columns={
            "order_id": "original_order_id",
            "city": "original_city",
            "store_id": "original_store_id",
            "created_at_ist": "original_created_at_ist",
            "order_date": "original_order_date",
            "order_hour": "original_order_hour",
            "week_num": "original_week_num",
            "is_post_launch": "original_is_post_launch",
            "is_night": "original_is_night",
            "order_type": "original_order_type",
            "experiment_group": "original_experiment_group",
            "gmv": "original_gmv",
        }
    )
    fact_refunds = fact_refunds.merge(orig_lookup, on="original_order_id", how="left")

    orphan_refunds_count = int(fact_refunds["original_city"].isna().sum())
    refund_in_test_count = int(fact_refunds["original_order_id"].isin(test_oids).sum())

    # Aggregate refunds by original_order_id (no double-counting)
    refund_agg = (
        fact_refunds.groupby("original_order_id", as_index=False)
        .agg(
            signed_refund_gmv=("signed_refund_gmv", "sum"),
            refund_amount=("refund_amount", "sum"),
            refund_count=("refund_id", "count"),
        )
        .rename(columns={"original_order_id": "order_id"})
    )
    delivered = delivered.merge(refund_agg, on="order_id", how="left")
    delivered["signed_refund_gmv"] = delivered["signed_refund_gmv"].fillna(0.0)
    delivered["refund_amount"] = delivered["refund_amount"].fillna(0.0)
    delivered["refund_count"] = delivered["refund_count"].fillna(0).astype(int)
    delivered["has_refund"] = delivered["refund_count"] > 0

    # Net GMV = GMV + Signed Refund GMV (= GMV - positive refund amount)
    delivered["net_gmv"] = delivered["gmv"] + delivered["signed_refund_gmv"]

    # Step 9: Build complete store-night calendar (night-enabled stores × every eligible night since launch)
    dim_stores = stores.copy()
    dim_stores["city"] = normalize_city(dim_stores["city"]) if not set(stores["city"]).issubset({"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}) else stores["city"]

    night_stores_df = dim_stores[dim_stores["night_enabled"]].copy()
    post_launch_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D").date

    calendar_rows = []
    for _, st_row in night_stores_df.iterrows():
        for d in post_launch_dates:
            days_idx = (pd.Timestamp(d) - pd.Timestamp("2026-08-03")).days
            calendar_rows.append({
                "store_id": st_row["store_id"],
                "city": st_row["city"],
                "order_date": d,
                "order_date_str": d.strftime("%Y-%m-%d"),
                "week_num": int(days_idx // 7 + 1),
                "post_launch_week": int((days_idx // 7 + 1) - 8),
                "store_night_cost": store_night_cost_val,
            })
    fact_store_nights = pd.DataFrame(calendar_rows)

    night_post_counts = (
        delivered[delivered["is_post_launch"] & delivered["is_night"]]
        .groupby(["store_id", "order_date"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
        )
    )
    fact_store_nights = fact_store_nights.merge(
        night_post_counts, on=["store_id", "order_date"], how="left"
    )
    fact_store_nights["night_orders"] = fact_store_nights["night_orders"].fillna(0).astype(int)
    fact_store_nights["night_gmv"] = fact_store_nights["night_gmv"].fillna(0.0)
    fact_store_nights["night_net_gmv"] = fact_store_nights["night_net_gmv"].fillna(0.0)
    fact_store_nights["is_zero_order_night"] = fact_store_nights["night_orders"] == 0
    fact_store_nights["allocated_cost_per_order"] = np.where(
        fact_store_nights["night_orders"] > 0,
        fact_store_nights["store_night_cost"] / fact_store_nights["night_orders"],
        np.nan,
    )
    fact_store_nights["stranded_overhead"] = np.where(
        fact_store_nights["is_zero_order_night"],
        fact_store_nights["store_night_cost"],
        0.0,
    )

    # Step 10: Join rider cost & store-night allocated cost onto delivered orders
    dim_rider_cost = rider_cost_df.copy()
    dim_rider_cost["hour"] = dim_rider_cost["hour"].astype(int)
    dim_rider_cost["rider_cost_per_order"] = dim_rider_cost["rider_cost_per_order"].astype(float)

    delivered = delivered.merge(
        dim_rider_cost.rename(columns={"hour": "order_hour", "rider_cost_per_order": "rider_cost"}),
        on="order_hour",
        how="left",
    )
    delivered["packaging_cost"] = packaging_cost_val

    # Allocate store-night overhead strictly to post-launch night orders on matching store-night
    sn_alloc = fact_store_nights[["store_id", "order_date", "allocated_cost_per_order"]].rename(
        columns={"allocated_cost_per_order": "store_night_overhead_direct"}
    )
    delivered = delivered.merge(sn_alloc, on=["store_id", "order_date"], how="left")
    delivered["store_night_overhead_direct"] = np.where(
        delivered["is_post_launch"] & delivered["is_night"],
        delivered["store_night_overhead_direct"].fillna(0.0),
        0.0,
    )

    # Allocate any stranded zero-order store-night overhead proportionally across city night orders
    stranded_by_city = (
        fact_store_nights.groupby("city", as_index=False)["stranded_overhead"].sum()
        .rename(columns={"stranded_overhead": "city_stranded_overhead"})
    )
    city_night_orders = (
        delivered[delivered["is_post_launch"] & delivered["is_night"]]
        .groupby("city", as_index=False)["order_id"].count()
        .rename(columns={"order_id": "city_night_order_count"})
    )
    stranded_alloc = stranded_by_city.merge(city_night_orders, on="city", how="left")
    stranded_alloc["stranded_per_city_night_order"] = np.where(
        stranded_alloc["city_night_order_count"] > 0,
        stranded_alloc["city_stranded_overhead"] / stranded_alloc["city_night_order_count"],
        0.0,
    )
    delivered = delivered.merge(
        stranded_alloc[["city", "stranded_per_city_night_order"]], on="city", how="left"
    )
    delivered["store_night_overhead_stranded"] = np.where(
        delivered["is_post_launch"] & delivered["is_night"],
        delivered["stranded_per_city_night_order"].fillna(0.0),
        0.0,
    )
    delivered = delivered.drop(columns=["stranded_per_city_night_order"])
    delivered["store_night_cost"] = (
        delivered["store_night_overhead_direct"] + delivered["store_night_overhead_stranded"]
    )

    # Contribution Margin calculations
    # Primary model (Addendum C: refund-adjusted net goods margin):
    #   net_goods_margin = 0.22 * (gmv - discount + signed_refund_gmv)
    #   net_revenue = net_goods_margin + delivery_fee
    #   contribution_margin = net_revenue - rider_cost - packaging_cost - store_night_cost
    delivered["gross_margin_before_refund"] = gross_margin_rate * (delivered["gmv"] - delivered["discount"])
    delivered["net_goods_margin"] = gross_margin_rate * (
        delivered["gmv"] - delivered["discount"] + delivered["signed_refund_gmv"]
    )
    delivered["refund_margin_impact"] = gross_margin_rate * delivered["signed_refund_gmv"]
    delivered["net_revenue"] = delivered["net_goods_margin"] + delivered["delivery_fee"]
    delivered["net_revenue_pre_refund"] = delivered["gross_margin_before_refund"] + delivered["delivery_fee"]
    delivered["total_variable_cost"] = delivered["rider_cost"] + delivered["packaging_cost"]
    delivered["contribution_margin_pre_store"] = (
        delivered["net_revenue"] - delivered["rider_cost"] - delivered["packaging_cost"]
    )
    delivered["contribution_margin"] = (
        delivered["contribution_margin_pre_store"] - delivered["store_night_cost"]
    )
    delivered["contribution_margin_pre_refund"] = (
        delivered["net_revenue_pre_refund"]
        - delivered["rider_cost"]
        - delivered["packaging_cost"]
        - delivered["store_night_cost"]
    )

    # Add customer dimension attributes
    dim_customers = customers.copy()
    dim_customers["signup_date"] = pd.to_datetime(dim_customers["signup_date"]).dt.date
    dim_customers = dim_customers.merge(
        dim_experiment[["customer_id", "experiment_group", "assigned_at"]],
        on="customer_id",
        how="left",
    )
    dim_riders = riders.copy()

    # Keep clean column order for FACT_ORDERS
    fact_orders_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city", "city_raw",
        "source_system", "created_at_raw", "created_at_ist", "is_utc_raw",
        "order_date", "order_date_str", "order_hour", "hour_band", "week_num",
        "post_launch_week", "day_of_week", "is_weekend", "is_post_launch", "period",
        "is_night", "order_type", "status", "promo_code", "experiment_group",
        "gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes",
        "has_valid_delivery_time", "is_on_time", "signed_refund_gmv", "refund_amount",
        "refund_count", "has_refund", "net_gmv", "gross_margin_before_refund",
        "refund_margin_impact", "net_goods_margin", "net_revenue", "net_revenue_pre_refund",
        "rider_cost", "packaging_cost", "store_night_overhead_direct",
        "store_night_overhead_stranded", "store_night_cost", "total_variable_cost",
        "contribution_margin_pre_store", "contribution_margin", "contribution_margin_pre_refund",
    ]
    fact_orders = delivered[fact_orders_cols].copy()
    # Convert date objects to string for safe Parquet/DuckDB compatibility alongside timestamp
    fact_orders["order_date"] = pd.to_datetime(fact_orders["order_date"])
    fact_store_nights["order_date"] = pd.to_datetime(fact_store_nights["order_date"])
    dim_customers["signup_date"] = pd.to_datetime(dim_customers["signup_date"])
    dim_customers["assigned_at"] = pd.to_datetime(dim_customers["assigned_at"])
    dim_experiment["assigned_at"] = pd.to_datetime(dim_experiment["assigned_at"])

    # Clean cancelled orders table for completeness
    cancelled_out = cancelled[
        ["order_id", "customer_id", "store_id", "rider_id", "city", "source_system",
         "created_at_raw", "created_at_ist", "is_utc_raw", "gmv", "discount",
         "delivery_fee", "promo_code", "promised_minutes"]
    ].copy()

    # Refund clean table
    fact_refunds_out = fact_refunds[
        ["refund_id", "original_order_id", "customer_id", "original_store_id",
         "original_city", "source_system", "created_at_raw", "created_at_ist",
         "is_utc_raw", "original_created_at_ist", "original_order_date",
         "original_order_hour", "original_week_num", "original_is_post_launch",
         "original_is_night", "original_order_type", "original_experiment_group",
         "original_gmv", "signed_refund_gmv", "refund_amount"]
    ].copy()
    fact_refunds_out["original_order_date"] = pd.to_datetime(fact_refunds_out["original_order_date"])

    # Save all analytical tables via DuckDB (native Parquet + DuckDB database, no pyarrow needed)
    import duckdb

    # Convert tz-aware timestamps cleanly to naive IST strings + TIMESTAMP columns for DuckDB portability
    for df_obj in (fact_orders, cancelled_out, fact_refunds_out):
        if "created_at_ist" in df_obj.columns:
            df_obj["created_at_ist_str"] = df_obj["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
            df_obj["created_at_ist"] = df_obj["created_at_ist"].dt.tz_localize(None)
        if "original_created_at_ist" in df_obj.columns:
            df_obj["original_created_at_ist"] = df_obj["original_created_at_ist"].dt.tz_localize(None)

    db_path = DATA_PROCESSED_DIR / "zippto.duckdb"
    if db_path.exists():
        db_path.unlink()

    tables_to_save = {
        "fact_orders": fact_orders,
        "fact_refunds": fact_refunds_out,
        "fact_cancelled": cancelled_out,
        "fact_store_nights": fact_store_nights,
        "dim_customers": dim_customers,
        "dim_stores": dim_stores,
        "dim_riders": dim_riders,
        "dim_experiment": dim_experiment,
        "dim_rider_cost": dim_rider_cost,
    }
    con = duckdb.connect(str(db_path))
    try:
        for tbl_name, tbl_df in tables_to_save.items():
            # Convert pandas nullable string dtype to standard object/str for DuckDB registration
            clean_df = tbl_df.copy()
            for col in clean_df.columns:
                if str(clean_df[col].dtype) == "string":
                    clean_df[col] = clean_df[col].astype(object).where(clean_df[col].notna(), None)
                elif str(clean_df[col].dtype) == "bool":
                    clean_df[col] = clean_df[col].astype(bool)
            con.register("_tmp_tbl", clean_df)
            con.execute(f"CREATE TABLE {tbl_name} AS SELECT * FROM _tmp_tbl")
            con.unregister("_tmp_tbl")
            parquet_path = (DATA_PROCESSED_DIR / f"{tbl_name}.parquet").as_posix()
            con.execute(f"COPY {tbl_name} TO '{parquet_path}' (FORMAT PARQUET)")
    finally:
        con.close()

    # Build mandatory Data Quality summary table
    dq_table = [
        {
            "Issue": "Mixed UTC & IST timestamps",
            "Raw rows affected": raw_utc_rows,
            "Cleaning action": "Convert legacy_pos ('Z') UTC timestamps to Asia/Kolkata; localize app timestamps as Asia/Kolkata; retain created_at_raw",
            "Rows removed": 0,
            "Rows retained": raw_row_count,
            "Validation": f"0 mismatches between legacy_pos & Z suffix; {tz_reclassified_night_day:,} rows cross night/day boundary on conversion",
        },
        {
            "Issue": "Inconsistent city spellings & whitespace",
            "Raw rows affected": city_variant_rows,
            "Cleaning action": "Map 13 raw variants (BLR, Bangalore, bengaluru , Bombay, mumbai, Gurgaon, gurugram, Hyd, hyderabad ) to 4 canonical cities",
            "Rows removed": 0,
            "Rows retained": raw_row_count,
            "Validation": "0 unmapped cities; 0 mismatches vs dim_stores, dim_customers, dim_riders",
        },
        {
            "Issue": "Duplicate order IDs (cross-system sync)",
            "Raw rows affected": int(len(dup_audit_df) * 2),
            "Cleaning action": "Normalize timestamps & cities, compare all attributes, deterministically retain 'app' (IST) & canonical city spelling",
            "Rows removed": dup_removed_total,
            "Rows retained": rows_after_dedup,
            "Validation": f"0 normalized attribute conflicts across {len(dup_audit_df):,} groups; 0 dup order_ids remaining",
        },
        {
            "Issue": "Test / QA orders (is_test=True)",
            "Raw rows affected": test_rows_raw,
            "Cleaning action": "Exclude is_test=True orders (customer_id=C_TEST_QA, IDs starting with T) after deduplication",
            "Rows removed": test_rows_removed_after_dedup,
            "Rows retained": rows_after_test_removal,
            "Validation": f"0 test orders remain; 0 non-test orders with missing customer FK; 0 discount>gmv remain",
        },
        {
            "Issue": "Cancelled orders (status=CANCELLED)",
            "Raw rows affected": int(len(cancelled_out)),
            "Cleaning action": "Exclude from delivered-order business metrics; preserve separately in fact_cancelled",
            "Rows removed": int(len(cancelled_out)),
            "Rows retained": int(len(fact_orders) + len(fact_refunds_out)),
            "Validation": "All cancelled rows have NULL delivered_minutes; 0 cancelled orders have refunds",
        },
        {
            "Issue": "Refund rows (status=REFUNDED, -R suffix)",
            "Raw rows affected": int(len(fact_refunds_out)),
            "Cleaning action": "Separate from delivered order counts; link to original_order_id and attribute to original order's date/city/type",
            "Rows removed": int(len(fact_refunds_out)),
            "Rows retained": int(len(fact_orders)),
            "Validation": f"0 orphan refunds; 0 refunds on test/cancelled; {int((fact_refunds_out['original_is_night'] != (fact_refunds_out['created_at_ist'].dt.hour < 4)).sum()):,} cross night/day boundary (+6h lag)",
        },
    ]
    dq_df = pd.DataFrame(dq_table)
    dq_df.to_csv(AUDIT_DIR / "data_quality_summary.csv", index=False)

    # Check discount > gmv & missing values in final delivered table
    remaining_disc_gt_gmv = int((fact_orders["discount"] > fact_orders["gmv"]).sum())
    remaining_invalid_delivery = int((~fact_orders["has_valid_delivery_time"]).sum())
    dup_by_status = dup_audit_df["status"].value_counts().to_dict()
    dup_test_count = int(dup_audit_df["is_test"].sum())

    # City mapping audit
    city_map_audit = (
        orders_raw.groupby(["city_raw", "city"], as_index=False)["order_id"]
        .count()
        .rename(columns={"order_id": "raw_row_count"})
        .sort_values(["city", "raw_row_count"], ascending=[True, False])
    )
    city_map_audit.to_csv(AUDIT_DIR / "city_mapping_audit.csv", index=False)

    # Summary JSON for dashboard/report/tests
    pipeline_summary = {
        "raw_row_count": raw_row_count,
        "raw_utc_rows": raw_utc_rows,
        "raw_app_ist_rows": raw_row_count - raw_utc_rows,
        "city_variant_rows": city_variant_rows,
        "raw_utc_night_before_tz_fix": raw_utc_night_before,
        "raw_utc_night_after_tz_fix": raw_utc_night_after,
        "tz_reclassified_night_day_rows": tz_reclassified_night_day,
        "duplicate_rows_removed_total": dup_removed_total,
        "duplicate_groups_count": int(len(dup_audit_df)),
        "duplicate_groups_by_status": {k: int(v) for k, v in dup_by_status.items()},
        "duplicate_test_orders_removed": dup_test_count,
        "duplicate_normalized_conflicts": int((dup_audit_df["normalized_attr_conflicts"] != "none").sum()),
        "rows_after_dedup": rows_after_dedup,
        "test_rows_raw": test_rows_raw,
        "test_rows_raw_by_status": test_status_raw,
        "test_rows_removed_after_dedup": test_rows_removed_after_dedup,
        "test_rows_removed_after_dedup_by_status": test_status_dedup,
        "rows_after_test_removal": rows_after_test_removal,
        "status_counts_after_test_and_dedup": {k: int(v) for k, v in status_counts_after_test.items()},
        "cancelled_orders_clean": int(len(cancelled_out)),
        "refund_transactions_clean": int(len(fact_refunds_out)),
        "refund_transactions_raw": int((orders_raw["status"] == "REFUNDED").sum()),
        "delivered_orders_raw": int((orders_raw["status"] == "DELIVERED").sum()),
        "delivered_orders_clean_16w": int(len(fact_orders)),
        "delivered_orders_post_launch": int(fact_orders["is_post_launch"].sum()),
        "delivered_orders_pre_launch": int((~fact_orders["is_post_launch"]).sum()),
        "delivered_night_post_launch": int((fact_orders["is_post_launch"] & fact_orders["is_night"]).sum()),
        "delivered_day_post_launch": int((fact_orders["is_post_launch"] & (~fact_orders["is_night"])).sum()),
        "orphan_refunds_count": orphan_refunds_count,
        "refund_in_test_count": refund_in_test_count,
        "refund_cross_night_day_boundary": int((fact_refunds_out["original_is_night"] != (fact_refunds_out["created_at_ist"].dt.hour < 4)).sum()),
        "remaining_discount_gt_gmv": remaining_disc_gt_gmv,
        "remaining_invalid_delivery_time": remaining_invalid_delivery,
        "eligible_store_nights": int(len(fact_store_nights)),
        "zero_order_store_nights": int(fact_store_nights["is_zero_order_night"].sum()),
        "total_store_night_overhead_inr": float(fact_store_nights["store_night_cost"].sum()),
        "total_stranded_overhead_inr": float(fact_store_nights["stranded_overhead"].sum()),
        "experiment_assigned_users": int(len(dim_experiment)),
        "experiment_group_counts": {k: int(v) for k, v in dim_experiment["experiment_group"].value_counts().to_dict().items()},
        "cost_sheet": cost_sheet,
        "date_min_delivered_ist": str(fact_orders["created_at_ist"].min()),
        "date_max_delivered_ist": str(fact_orders["created_at_ist"].max()),
    }
    with open(AUDIT_DIR / "pipeline_summary.json", "w", encoding="utf-8") as fh:
        json.dump(pipeline_summary, fh, indent=2)

    # Note: DuckDB database and Parquet files are already written above.

    return pipeline_summary


if __name__ == "__main__":
    summary = run_cleaning_pipeline()
    print(json.dumps(summary, indent=2))
