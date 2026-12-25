"""Comprehensive Phase 1 raw-data audit and schema exploration script."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from src.data_loader import AUDIT_DIR, ensure_output_dirs, load_raw_data


def run_exploration() -> dict:
    ensure_output_dirs()
    raw = load_raw_data()
    orders: pd.DataFrame = raw["orders"]
    customers: pd.DataFrame = raw["customers"]
    stores: pd.DataFrame = raw["stores"]
    riders: pd.DataFrame = raw["riders"]
    exp: pd.DataFrame = raw["experiment"]
    cost_rider: pd.DataFrame = raw["cost_rider_by_hour"]
    cost_sheet: dict = raw["cost_sheet"]

    print(f"Raw data dir: {raw['raw_dir']}")
    print("\n=== TABLE SHAPES & NULLS ===")
    shapes = {}
    for name, df in [
        ("orders", orders),
        ("customers", customers),
        ("stores", stores),
        ("riders", riders),
        ("experiment_assignment", exp),
        ("cost_rider_by_hour", cost_rider),
    ]:
        nulls = df.isna().sum().to_dict()
        uniques = df.nunique(dropna=True).to_dict()
        exact_dups = int(df.duplicated().sum())
        shapes[name] = {
            "rows": int(len(df)),
            "cols": int(df.shape[1]),
            "columns": list(df.columns),
            "dtypes": {k: str(v) for k, v in df.dtypes.items()},
            "nulls": {k: int(v) for k, v in nulls.items()},
            "uniques": {k: int(v) for k, v in uniques.items()},
            "exact_full_row_duplicates": exact_dups,
        }
        print(f"\n[{name}] shape={df.shape}, exact_full_row_dups={exact_dups}")
        print("  nulls:", {k: int(v) for k, v in nulls.items() if v > 0})
        print("  uniques:", {k: int(v) for k, v in uniques.items()})

    print("\n=== ORDERS CATEGORICAL DISTRIBUTIONS ===")
    print("status:", orders["status"].value_counts(dropna=False).to_dict())
    print("source_system:", orders["source_system"].value_counts(dropna=False).to_dict())
    print("is_test:", orders["is_test"].value_counts(dropna=False).to_dict())
    print("city (raw exact):", orders["city"].value_counts(dropna=False).to_dict())
    print("promo_code:", orders["promo_code"].value_counts(dropna=False).head(20).to_dict())
    print("promised_minutes:", orders["promised_minutes"].value_counts(dropna=False).to_dict())

    print("\n=== TIMESTAMP FORMATS ===")
    ts = orders["created_at"].fillna("")
    has_z = ts.str.endswith("Z")
    has_t = ts.str.contains("T", regex=False)
    has_offset = ts.str.contains(r"[+-]\d{2}:?\d{2}$", regex=True)
    print(f"ends_with_Z: {int(has_z.sum())}")
    print(f"contains_T: {int(has_t.sum())}")
    print(f"has_numeric_offset: {int(has_offset.sum())}")
    print("source_system x ends_with_Z crosstab:")
    print(pd.crosstab(orders["source_system"].fillna("<NA>"), has_z, margins=True))
    print("Sample created_at by source_system:")
    for src in orders["source_system"].dropna().unique():
        print(f"  {src}:", orders.loc[orders["source_system"] == src, "created_at"].head(5).tolist())
    # Check unusual timestamp patterns
    pattern = ts.str.replace(r"\d", "d", regex=True)
    print("Timestamp patterns:", pattern.value_counts().to_dict())

    print("\n=== ORDER_ID & REFUND PATTERNS ===")
    oids = orders["order_id"].fillna("")
    ends_r = oids.str.endswith("-R")
    print(f"order_id ending in -R: {int(ends_r.sum())}")
    print("status x ends_with_-R crosstab:")
    print(pd.crosstab(orders["status"].fillna("<NA>"), ends_r, margins=True))
    print("order_id duplicate counts (raw):")
    oid_vc = orders["order_id"].value_counts()
    print("  unique order_ids:", int(oid_vc.size))
    print("  order_ids appearing >1 time:", int((oid_vc > 1).sum()))
    print("  total extra rows (sum(count-1)):", int((oid_vc - 1).clip(lower=0).sum()))
    print("  distribution of occurrences:", oid_vc.value_counts().sort_index().to_dict())
    print("  by status for duplicated order_ids:")
    dup_oids = oid_vc[oid_vc > 1].index
    dup_df = orders[orders["order_id"].isin(dup_oids)].sort_values(["order_id", "source_system"])
    print("  status counts in dup rows:", dup_df["status"].value_counts(dropna=False).to_dict())
    print("  source_system counts in dup rows:", dup_df["source_system"].value_counts(dropna=False).to_dict())
    print("  is_test counts in dup rows:", dup_df["is_test"].value_counts(dropna=False).to_dict())
    print("\n  Sample duplicate group (first 5 groups):")
    sample_oids = dup_df["order_id"].unique()[:5]
    print(dup_df[dup_df["order_id"].isin(sample_oids)].to_string())

    print("\n=== NUMERIC DISTRIBUTIONS (ORDERS) ===")
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        print(f"\n[{col}] overall:")
        print(orders[col].describe(percentiles=[0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).to_dict())
        for st in orders["status"].dropna().unique():
            sub = orders.loc[orders["status"] == st, col]
            print(
                f"  status={st}: count={sub.notna().sum()}, null={sub.isna().sum()}, "
                f"min={sub.min()}, max={sub.max()}, mean={sub.mean():.2f}, neg={(sub < 0).sum()}, zero={(sub == 0).sum()}"
            )

    print("\n=== REFUND INSPECTION ===")
    refunds = orders[orders["status"] == "REFUNDED"].copy()
    refunds["orig_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    print(f"Total REFUNDED rows: {len(refunds)}")
    print(f"Unique refund order_id: {refunds['order_id'].nunique()}")
    print(f"Unique orig_order_id: {refunds['orig_order_id'].nunique()}")
    print("Refunds per orig_order_id distribution:", refunds["orig_order_id"].value_counts().value_counts().sort_index().to_dict())
    print("Refund source_system:", refunds["source_system"].value_counts(dropna=False).to_dict())
    print("Refund is_test:", refunds["is_test"].value_counts(dropna=False).to_dict())
    non_ref_oids = set(orders.loc[orders["status"] != "REFUNDED", "order_id"].dropna())
    delivered_oids = set(orders.loc[orders["status"] == "DELIVERED", "order_id"].dropna())
    orphan_any = set(refunds["orig_order_id"]) - non_ref_oids
    orphan_del = set(refunds["orig_order_id"]) - delivered_oids
    print(f"Orphan refunds (not in any non-REFUNDED order): {len(orphan_any)}")
    print(f"Refunds whose orig_order_id is not DELIVERED: {len(orphan_del)}")
    if orphan_del:
        sample_orph = list(orphan_del)[:10]
        print("  Statuses of those orig_order_ids:", orders[orders["order_id"].isin(sample_orph)][["order_id", "status", "is_test"]].to_dict("records"))

    print("\n=== TEST ORDERS INSPECTION ===")
    tests = orders[orders["is_test"] == True]
    print(f"Total is_test==True rows: {len(tests)}")
    print("is_test==True x status:", tests["status"].value_counts(dropna=False).to_dict())
    print("is_test==True x source_system:", tests["source_system"].value_counts(dropna=False).to_dict())
    test_oids = set(tests["order_id"].dropna())
    ref_of_test = refunds["orig_order_id"].isin(test_oids).sum()
    print(f"Refunds linked to test orders: {int(ref_of_test)}")

    print("\n=== REFERENTIAL INTEGRITY ===")
    print("customers unique id:", customers["customer_id"].nunique(), "rows:", len(customers))
    print("customers city:", customers["city"].value_counts(dropna=False).to_dict())
    print("customers signup_date min/max:", customers["signup_date"].min(), customers["signup_date"].max())
    print("stores unique id:", stores["store_id"].nunique(), "rows:", len(stores))
    print("stores city x night_enabled:")
    print(pd.crosstab(stores["city"], stores["night_enabled"], margins=True))
    print("riders unique id:", riders["rider_id"].nunique(), "rows:", len(riders))
    print("riders city:", riders["city"].value_counts(dropna=False).to_dict())
    print("experiment unique id:", exp["customer_id"].nunique(), "rows:", len(exp))
    print("experiment_group:", exp["experiment_group"].value_counts(dropna=False).to_dict())
    print("experiment assigned_at:", exp["assigned_at"].value_counts(dropna=False).to_dict())

    fk_checks = {
        "orders_cust_not_in_customers": int((~orders["customer_id"].isin(set(customers["customer_id"]))).sum()),
        "orders_store_not_in_stores": int((~orders["store_id"].isin(set(stores["store_id"]))).sum()),
        "orders_rider_not_in_riders": int((~orders["rider_id"].dropna().isin(set(riders["rider_id"]))).sum()),
        "orders_rider_null": int(orders["rider_id"].isna().sum()),
        "orders_cust_not_in_exp": int((~orders["customer_id"].isin(set(exp["customer_id"]))).sum()),
        "exp_cust_not_in_customers": int((~exp["customer_id"].isin(set(customers["customer_id"]))).sum()),
        "cust_not_in_exp": int((~customers["customer_id"].isin(set(exp["customer_id"]))).sum()),
    }
    print("FK checks:", fk_checks)

    print("\n=== CHECK CANCELLED ROWS ===")
    canc = orders[orders["status"] == "CANCELLED"]
    print(f"Total CANCELLED rows: {len(canc)}")
    print("Cancelled is_test:", canc["is_test"].value_counts(dropna=False).to_dict())
    print("Cancelled dup order_ids:", int((canc["order_id"].value_counts() > 1).sum()))
    print("Cancelled delivered_minutes non-null:", int(canc["delivered_minutes"].notna().sum()))
    print("Cancelled rider_id null:", int(canc["rider_id"].isna().sum()))

    print("\n=== DELIVERED_MINUTES CHECK ON DELIVERED ===")
    deliv = orders[orders["status"] == "DELIVERED"]
    print("delivered_minutes null:", int(deliv["delivered_minutes"].isna().sum()))
    print("delivered_minutes <= 0:", int((deliv["delivered_minutes"] <= 0).sum()))
    print("delivered_minutes > 60:", int((deliv["delivered_minutes"] > 60).sum()))
    print("delivered_minutes > 120:", int((deliv["delivered_minutes"] > 120).sum()))
    print("promised_minutes null:", int(deliv["promised_minutes"].isna().sum()))
    print("discount > gmv:", int((deliv["discount"] > deliv["gmv"]).sum()))
    print("discount < 0:", int((deliv["discount"] < 0).sum()))
    print("gmv <= 0:", int((deliv["gmv"] <= 0).sum()))
    print("delivery_fee < 0:", int((deliv["delivery_fee"] < 0).sum()))
    print("delivery_fee values:", deliv["delivery_fee"].value_counts(dropna=False).sort_index().to_dict())

    print("\n=== CITY SPELLINGS ===")
    city_map_preview = orders["city"].value_counts(dropna=False)
    for k, v in city_map_preview.items():
        print(f"  {repr(k)}: {v}")

    print("\n=== CHECK DUPLICATE CONFLICTS AFTER NORMALIZATION ===")
    def parse_single_ts_to_ist(df_sub: pd.DataFrame) -> pd.Series:
        s = df_sub["created_at"].astype("string")
        is_utc = s.str.endswith("Z")
        out = pd.Series(pd.NaT, index=df_sub.index, dtype="datetime64[ns, Asia/Kolkata]")
        if is_utc.any():
            out.loc[is_utc] = pd.to_datetime(s.loc[is_utc], utc=True).dt.tz_convert("Asia/Kolkata")
        if (~is_utc).any():
            out.loc[~is_utc] = pd.to_datetime(s.loc[~is_utc]).dt.tz_localize("Asia/Kolkata")
        return out

    dup_check = dup_df.copy()
    dup_check["ts_ist"] = parse_single_ts_to_ist(dup_check)
    dup_check["city_norm"] = dup_check["city"].str.strip().str.title()
    cols_to_compare = [
        "customer_id", "store_id", "rider_id", "city_norm", "ts_ist",
        "status", "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes", "is_test",
    ]
    diff_summary = {}
    for col in cols_to_compare:
        if col == "promo_code":
            n_uniq = dup_check[col].fillna("").groupby(dup_check["order_id"]).nunique()
        else:
            n_uniq = dup_check.groupby("order_id")[col].nunique(dropna=False)
        diff_summary[col] = int((n_uniq > 1).sum())
    print("Number of duplicate order_id groups differing on normalized field:")
    print(diff_summary)

    # Check raw ts string & raw city diffs
    raw_diff = {
        "raw_city": int((dup_check.groupby("order_id")["city"].nunique(dropna=False) > 1).sum()),
        "raw_created_at": int((dup_check.groupby("order_id")["created_at"].nunique(dropna=False) > 1).sum()),
        "raw_source_system": int((dup_check.groupby("order_id")["source_system"].nunique(dropna=False) > 1).sum()),
    }
    print("Number of duplicate groups differing on raw field:", raw_diff)

    # Check IST date range of entire orders table
    orders_ts = parse_single_ts_to_ist(orders)
    print("\n=== IST TIMESTAMP DATE RANGE ===")
    print("min IST:", orders_ts.min())
    print("max IST:", orders_ts.max())
    print("n days:", (orders_ts.max().normalize() - orders_ts.min().normalize()).days + 1)
    print("null timestamps:", int(orders_ts.isna().sum()))

    # Check UTC vs IST by source_system & hour
    print("\n=== UTC TIMESTAMP CHECK ===")
    is_utc_col = orders["created_at"].str.endswith("Z")
    print("Total ends_with_Z:", int(is_utc_col.sum()))
    print("Total source_system=='legacy_pos':", int((orders["source_system"] == "legacy_pos").sum()))
    mismatch_src_z = (orders["source_system"] == "legacy_pos") != is_utc_col
    print("Mismatch between source_system=='legacy_pos' and ends_with_Z:", int(mismatch_src_z.sum()))

    # Store-level date range of night orders
    night_mask = (orders["status"] == "DELIVERED") & (orders["is_test"] == False) & (orders_ts.dt.hour < 4)
    print("\n=== NIGHT ORDERS DATE RANGE ===")
    print("First night order IST:", orders_ts[night_mask].min())
    print("Last night order IST:", orders_ts[night_mask].max())
    post_launch_mask = orders_ts >= pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
    print("Post-launch night delivered (pre-dedup):", int((night_mask & post_launch_mask).sum()))
    print("Pre-launch night delivered (pre-dedup):", int((night_mask & ~post_launch_mask).sum()))

    # Check which stores have night orders
    night_stores = orders.loc[night_mask & post_launch_mask, "store_id"].value_counts().sort_index()
    print("Stores with post-launch night orders:", len(night_stores))
    night_enabled_set = set(stores.loc[stores["night_enabled"], "store_id"])
    print("Night-enabled stores in stores.csv:", len(night_enabled_set))
    print("Night orders from non-night-enabled stores:", int((~orders.loc[night_mask & post_launch_mask, "store_id"].isin(night_enabled_set)).sum()))
    print("Night-enabled stores with 0 orders:", list(night_enabled_set - set(night_stores.index)))

    # Save summary JSON
    summary = {
        "shapes": shapes,
        "fk_checks": fk_checks,
        "diff_summary_dup_groups": diff_summary,
        "raw_diff_dup_groups": raw_diff,
        "utc_ends_with_Z": int(is_utc_col.sum()),
        "legacy_pos_rows": int((orders["source_system"] == "legacy_pos").sum()),
        "dup_extra_rows": int((oid_vc - 1).clip(lower=0).sum()),
        "test_rows": int(len(tests)),
        "refund_rows": int(len(refunds)),
        "cancelled_rows": int(len(canc)),
        "delivered_raw_rows": int(len(deliv)),
        "min_ist": str(orders_ts.min()),
        "max_ist": str(orders_ts.max()),
        "cost_sheet": cost_sheet,
    }
    with open(AUDIT_DIR / "raw_exploration_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(f"\nSaved exploration summary to {AUDIT_DIR / 'raw_exploration_summary.json'}")
    return summary


if __name__ == "__main__":
    run_exploration()
