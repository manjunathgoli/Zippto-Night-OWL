"""Page 9: Data Explorer — 'Show me the actual rows.'

Lets a reviewer open every cleaned table, see a column-level quality profile
(types, missing values, unique counts) and download the exact rows as CSV.
Order rows follow the global filters in the header.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.components import empty_state, page_header, section_heading, takeaway_box
from dashboard.data_service import filter_orders, get_filter_state, load_bundle

ROOT = Path(__file__).resolve().parents[2]
EXPLORER_ROW_LIMIT = 5_000  # on-screen preview; the download always has every filtered row


def _profile(df: pd.DataFrame) -> pd.DataFrame:
    """Column-level quality profile: type, missing count/share, unique values, example."""
    rows = []
    n = len(df)
    for col in df.columns:
        s = df[col]
        missing = int(s.isna().sum())
        example = next((v for v in s.dropna().head(1).tolist()), "")
        rows.append(
            {
                "Column": col,
                "Type": str(s.dtype),
                "Missing": missing,
                "Missing %": round(100 * missing / n, 2) if n else 0.0,
                "Unique values": int(s.nunique(dropna=True)),
                "Example": str(example)[:60],
            }
        )
    return pd.DataFrame(rows)


def render() -> None:
    bundle = load_bundle()

    page_header(
        kicker="Transparency",
        title="Explore the cleaned data",
        subtitle="Every table behind the dashboard, with a quality profile and CSV download. "
        "Order rows respect the global filters at the top of the page.",
        meta="Open · Check · Download",
    )

    takeaway_box(
        "Use the profile below to confirm the data is clean: no duplicate order IDs, no test orders, "
        "and no missing values in the core order fields."
    )

    tables = {
        "Cleaned orders (fact_orders)": ("fact_orders", bundle["fact_orders"]),
        "Store-nights with overhead (fact_store_nights)": ("fact_store_nights", bundle["fact_store_nights"]),
        "Refund transactions (fact_refunds)": ("fact_refunds", bundle["fact_refunds"]),
        "Cancelled orders (fact_cancelled)": ("fact_cancelled", bundle["fact_cancelled"]),
        "Experiment assignments (dim_experiment)": ("dim_experiment", bundle["dim_experiment"]),
        "Stores (dim_stores)": ("dim_stores", bundle["dim_stores"]),
        "Riders cost by hour (dim_rider_cost)": ("dim_rider_cost", bundle["dim_rider_cost"]),
        "Customers (dim_customers)": ("dim_customers", bundle["dim_customers"]),
    }
    audit_files = {
        "Data-quality issues (audit)": ROOT / "audit" / "data_quality_summary.csv",
        "City spelling map (audit)": ROOT / "audit" / "city_mapping_audit.csv",
        "Duplicate order groups (audit)": ROOT / "audit" / "duplicate_orders_audit.csv",
        "Reconciliation checks (audit)": ROOT / "reports" / "reconciliation_audit.csv",
        "Sensitivity scenarios (reports)": ROOT / "reports" / "sensitivity_scenarios.csv",
    }

    section_heading("Pick a table", "Start with the cleaned orders. Audit files show how every decision was made.")
    choice = st.selectbox(
        "Dataset",
        list(tables.keys()) + list(audit_files.keys()),
        key="explorer_choice",
    )

    if choice in tables:
        key, df = tables[choice]
        if key == "fact_orders":
            df = filter_orders(bundle, get_filter_state())
            st.caption(f"Filtered to the global selection: {len(df):,} order rows.")
    else:
        df = pd.read_csv(audit_files[choice])
        key = audit_files[choice].stem

    if df is None or df.empty:
        empty_state("This table has no rows for the current filters.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Rows", f"{len(df):,}")
    c2.metric("Columns", f"{df.shape[1]:,}")
    c3.metric("Cells missing", f"{int(df.isna().sum().sum()):,}")
    dup = int(df.duplicated().sum())
    c4.metric("Exact duplicate rows", f"{dup:,}")

    tab_preview, tab_profile = st.tabs(["Preview rows", "Quality profile"])
    with tab_preview:
        shown = df.head(EXPLORER_ROW_LIMIT)
        st.dataframe(shown, hide_index=True, width="stretch", height=480)
        if len(df) > EXPLORER_ROW_LIMIT:
            st.caption(f"Preview shows the first {EXPLORER_ROW_LIMIT:,} of {len(df):,} rows. Download for all rows.")
        st.download_button(
            "Download all rows as CSV",
            df.to_csv(index=False).encode("utf-8"),
            file_name=f"{key}.csv",
            mime="text/csv",
            key=f"dl_explorer_{key}",
            icon=":material/download:",
        )
    with tab_profile:
        st.dataframe(_profile(df), hide_index=True, width="stretch")
        st.caption("Missing % is the share of blank values per column. Unique values shows how many distinct values exist.")
