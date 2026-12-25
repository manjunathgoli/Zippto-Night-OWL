"""Zippto Night Owl — Interactive Executive Business Intelligence Dashboard.

Run locally:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.ui_utils import (
    CITY_COLORS,
    PALETTE,
    fmt_inr,
    fmt_inr_compact,
    inject_css,
    load_all_dashboard_data,
    render_html_table,
    render_kpi,
    style_plotly,
)
from src.ask_data import TEMPLATES, answer_question

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()

DATA = load_all_dashboard_data()
FO_ALL: pd.DataFrame = DATA["tables"]["fact_orders"]
FSN: pd.DataFrame = DATA["tables"]["fact_store_nights"]
FR: pd.DataFrame = DATA["tables"]["fact_refunds"]
DIM_EXP: pd.DataFrame = DATA["tables"]["dim_experiment"]
PS = DATA["pipeline_summary"]
UE = DATA["ue"]
EXP = DATA["exp"]
FC = DATA["fc"]
RECON = DATA["recon"]

# Filter reference domains
ALL_CITIES = sorted(FO_ALL["city"].unique().tolist())
ALL_WEEKS = sorted(FO_ALL["week_num"].unique().tolist())
POST_WEEKS = [w for w in ALL_WEEKS if w >= 9]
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


# ------------------------------------------------------------------
# Sidebar Navigation & Global Filters
# ------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🦉 Zippto Night Owl")
    st.caption("Business Performance, Unit Economics & Experimentation")
    page = st.radio(
        "Navigate",
        [
            "1. Executive Overview",
            "2. Data Quality & Audit",
            "3. Unit Economics",
            "4. Customer Behaviour",
            "5. Experiment Analysis",
            "6. Forecast & Ask the Data",
        ],
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown("### Global Filters")

    # Initialize filter state cleanly
    if "f_cities" not in st.session_state:
        st.session_state.f_cities = ALL_CITIES
    if "f_weeks" not in st.session_state:
        st.session_state.f_weeks = POST_WEEKS
    if "f_bands" not in st.session_state:
        st.session_state.f_bands = ALL_HOUR_BANDS
    if "f_exp" not in st.session_state:
        st.session_state.f_exp = ALL_EXP_GROUPS
    if "f_types" not in st.session_state:
        st.session_state.f_types = ALL_TYPES

    if st.button("↺ Reset Filters to Default (Post-Launch)", width="stretch"):
        st.session_state.f_cities = ALL_CITIES
        st.session_state.f_weeks = POST_WEEKS
        st.session_state.f_bands = ALL_HOUR_BANDS
        st.session_state.f_exp = ALL_EXP_GROUPS
        st.session_state.f_types = ALL_TYPES
        st.rerun()

    sel_cities = st.multiselect("City", ALL_CITIES, key="f_cities")
    sel_weeks = st.multiselect(
        "Week (W1–W8 Pre | W9–W16 Post-Launch)",
        ALL_WEEKS,
        key="f_weeks",
        format_func=lambda w: f"W{w} ({'Post' if w >= 9 else 'Pre'})",
    )
    sel_bands = st.multiselect("Hour Band (IST)", ALL_HOUR_BANDS, key="f_bands")
    sel_exp = st.multiselect("Experiment Group", ALL_EXP_GROUPS, key="f_exp")
    sel_types = st.multiselect("Order Type (Night / Day)", ALL_TYPES, key="f_types")

    st.divider()
    st.caption(
        f"**Data Source:** DuckDB (`zippto.duckdb`)  \n"
        f"**Orders:** {len(FO_ALL):,} clean delivered  \n"
        f"**Reconciliation:** {RECON['passed']}/{RECON['total_checks']} PASS"
    )
    if st.button("Refresh Cached Data", width="stretch"):
        st.cache_data.clear()
        st.rerun()


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    if not (sel_cities and sel_weeks and sel_bands and sel_exp and sel_types):
        return df.iloc[0:0].copy()
    mask = (
        df["city"].isin(sel_cities)
        & df["week_num"].isin(sel_weeks)
        & df["hour_band"].isin(sel_bands)
        & df["experiment_group"].isin(sel_exp)
        & df["order_type"].isin(sel_types)
    )
    return df.loc[mask].copy()


def is_full_store_night_scope() -> bool:
    """True when Overhead = store-night calendar (matches SQL cleanly)."""
    return set(sel_exp) == set(ALL_EXP_GROUPS) and set(sel_bands) == set(ALL_HOUR_BANDS) and "Night" in sel_types


def compute_scoped_overhead(filtered_df: pd.DataFrame) -> float:
    """Compute overhead consistent with filters (zero double-counting)."""
    if len(filtered_df) == 0 or "Night" not in sel_types:
        return 0.0
    if is_full_store_night_scope():
        post_wks = [w for w in sel_weeks if w >= 9]
        if not post_wks:
            return 0.0
        return float(
            FSN.loc[FSN["city"].isin(sel_cities) & FSN["week_num"].isin(post_wks), "store_night_cost"].sum()
        )
    return float(filtered_df.loc[filtered_df["is_night"], "store_night_cost"].sum())


fdf = apply_filters(FO_ALL)

# Title bar
st.markdown(
    "<h1 style='margin-bottom:0.15rem;color:#0F172A;'>Zippto Night Owl Analytics Dashboard</h1>"
    "<p style='color:#64748B;margin-top:0;'>"
    "16-week dataset (3 Aug – 22 Nov 2026) · Night launch: 28 Sep 2026 (W9–W16) · "
    "All timestamps normalized to IST (Asia/Kolkata)"
    "</p>",
    unsafe_allow_html=True,
)


def empty_guard(df: pd.DataFrame) -> bool:
    if len(df) == 0:
        st.warning("No orders match the current filter selection. Adjust sidebar filters or click **Reset Filters**.")
        return True
    return False


# ==================================================================
# PAGE 1: EXECUTIVE OVERVIEW
# ==================================================================
if page == "1. Executive Overview":
    if not empty_guard(fdf):
        st.markdown(
            "<div class='callout-warn'>"
            "<strong>Executive Verdict: Continue with Modifications (Do NOT Discontinue or Keep Unchanged).</strong> "
            "Night delivery (00:00–04:00 IST) currently loses <strong>₹7.15 Lakh</strong> in contribution margin "
            "(<strong>-₹24.36/order</strong> post-refund), driven by two solvable leaks: "
            "(1) Gurugram &amp; Hyderabad generate <strong>78%</strong> of total losses (-₹5.57L at ~23 orders/store-night vs 50 needed), and "
            "(2) the <strong>free-delivery subsidy</strong> (+14.85% aggregate lift) is a <strong>novelty effect that decays to -0.03% by Week 8</strong> "
            "while eroding contribution margin by <strong>-₹14.44/user</strong>. "
            "<em>Pause GUR/HYD and end free delivery → BLR + MUM project +₹98K CM positive (+₹5.15/order) at current volumes (hypothetical).</em>"
            "</div>",
            unsafe_allow_html=True,
        )

        # KPI Row
        n_ord = len(fdf)
        net_gmv = float(fdf["net_gmv"].sum())
        aov = float(fdf["gmv"].mean())
        total_oh = compute_scoped_overhead(fdf)
        total_cm = float(fdf["contribution_margin_pre_store"].sum()) - total_oh
        cm_per_ord = total_cm / n_ord
        night_cnt = int(fdf["is_night"].sum())
        night_share = night_cnt / n_ord * 100
        valid_del = fdf[fdf["has_valid_delivery_time"]]
        on_time = float((valid_del["delivered_minutes"] <= valid_del["promised_minutes"]).mean() * 100) if len(valid_del) else 0.0
        n_df = fdf[fdf["is_night"]]
        if len(n_df):
            nc_vc = n_df.groupby("customer_id")["order_id"].count()
            repeat_rate = float((nc_vc >= 2).mean() * 100)
        else:
            repeat_rate = 0.0

        cols = st.columns(7)
        with cols[0]:
            render_kpi("Delivered Orders", f"{n_ord:,}", f"{night_cnt:,} night | {n_ord - night_cnt:,} day")
        with cols[1]:
            render_kpi("Net GMV", fmt_inr_compact(net_gmv), f"Gross {fmt_inr_compact(fdf['gmv'].sum())}")
        with cols[2]:
            render_kpi("AOV (Gross GMV)", fmt_inr(aov, 2), "Filtered order mix")
        with cols[3]:
            render_kpi(
                "CM / Order", fmt_inr(cm_per_ord, 2),
                f"Total {fmt_inr_compact(total_cm)}",
                tone="pos" if cm_per_ord >= 0 else "neg",
            )
        with cols[4]:
            render_kpi("Night Share", f"{night_share:.2f}%", "00:00–04:00 IST")
        with cols[5]:
            render_kpi("Night Repeat Rate", f"{repeat_rate:.2f}%", "≥2 night orders / ≥1 buyer")
        with cols[6]:
            render_kpi("On-Time %", f"{on_time:.2f}%", "Delivered ≤ promised", tone="pos" if on_time >= 75 else "warn")

        st.markdown("### ")
        c1, c2 = st.columns([1.35, 1])

        with c1:
            wk = (
                fdf.groupby(["week_num", "order_type"], as_index=False)["order_id"].count()
                .rename(columns={"order_id": "orders"})
            )
            fig = px.bar(
                wk, x="week_num", y="orders", color="order_type",
                color_discrete_map={"Day": PALETTE["blue"], "Night": PALETTE["violet"]},
                barmode="stack",
                labels={"week_num": "Week Number", "orders": "Delivered Orders", "order_type": "Segment"},
            )
            fig.update_layout(xaxis=dict(dtick=1))
            if min(sel_weeks) < 9 <= max(sel_weeks):
                fig.add_vline(x=8.5, line_dash="dash", line_color=PALETTE["crimson"], annotation_text="Night Launch (W9)")
            st.plotly_chart(style_plotly(fig, 340, "Weekly Delivered Orders (Night vs Day)"), width="stretch")

        with c2:
            city_sum = (
                fdf.groupby("city", as_index=False)
                .agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"))
                .sort_values("net_gmv", ascending=True)
            )
            fig = px.bar(
                city_sum, x="net_gmv", y="city", orientation="h",
                color="city", color_discrete_map=CITY_COLORS,
                text=city_sum["net_gmv"].apply(fmt_inr_compact),
                labels={"net_gmv": "Net GMV (INR)", "city": ""},
            )
            fig.update_layout(showlegend=False)
            st.plotly_chart(style_plotly(fig, 340, "Net GMV by City (Filtered)"), width="stretch")

        c3, c4 = st.columns(2)
        with c3:
            daily = (
                fdf.groupby(["order_date", "order_type"], as_index=False)["order_id"].count()
                .rename(columns={"order_id": "orders"})
            )
            fig = px.line(
                daily, x="order_date", y="orders", color="order_type",
                color_discrete_map={"Day": PALETTE["blue"], "Night": PALETTE["violet"]},
                labels={"order_date": "IST Date", "orders": "Daily Delivered Orders", "order_type": "Segment"},
            )
            st.plotly_chart(style_plotly(fig, 310, "Daily Order Trend (IST)"), width="stretch")

        with c4:
            # Experiment summary chart (fixed ITT from full post-launch assigned users)
            exp_rows = [r for r in EXP["outcomes"] if r["key"] in ("night_orders_per_user", "total_orders_per_user")]
            edf = pd.DataFrame([
                {"Metric": "Night Orders / User", "Group": "Free Delivery", "Value": exp_rows[0]["treatment"]},
                {"Metric": "Night Orders / User", "Group": "Control", "Value": exp_rows[0]["control"]},
                {"Metric": "Total Orders / User", "Group": "Free Delivery", "Value": exp_rows[1]["treatment"]},
                {"Metric": "Total Orders / User", "Group": "Control", "Value": exp_rows[1]["control"]},
            ])
            fig = px.bar(
                edf, x="Metric", y="Value", color="Group", barmode="group",
                color_discrete_map={"Free Delivery": PALETTE["violet"], "Control": PALETTE["slate"]},
                text=edf["Value"].apply(lambda v: f"{v:.3f}"),
                labels={"Value": "Orders per Assigned User (ITT, 42k users)"},
            )
            st.plotly_chart(style_plotly(fig, 310, "Experiment Headline (Full Post-Launch ITT)"), width="stretch")

        # Master 12-question snapshot
        with st.expander("View Master Summary of All 12 Business Questions (Exact Post-Launch SQL Answers)"):
            q_rows = [
                ("Q1", "Delivered orders after cleaning (all 16 weeks)", f"{PS['delivered_orders_clean_16w']:,}"),
                ("Q2", "Net GMV by city since launch (ranked)", "BLR ₹3.21 Cr | MUM ₹2.92 Cr | GUR ₹1.70 Cr | HYD ₹1.68 Cr"),
                ("Q3", "Share of orders since launch that are night", "16.89% (29,343 / 173,726)"),
                ("Q4", "Average order value (gross GMV) since launch", "Night ₹475.08 | Day ₹575.30"),
                ("Q5", "On-time % since launch (delivered ≤ promised)", "Night 80.31% (15m SLA) | Day 66.58% (10m SLA)"),
                ("Q6", "Contribution margin / order since launch", "Night -₹24.36 (pre-refund -₹21.52) | Day +₹94.88"),
                ("Q7", "City with most negative CM per night order", "Hyderabad (-₹54.67/order; -₹2.77L total)"),
                ("Q8", "Night repeat rate (≥2 night orders / ≥1 buyer)", "85.72% (7,687 / 8,968 customers)"),
                ("Q9", "Refund rate (refunded GMV / gross GMV)", "Night 2.72% | Day 1.81%"),
                ("Q10", "Duplicate order rows removed", f"{PS['duplicate_rows_removed_total']:,} (3,477 DEL + 123 REF + 102 CAN)"),
                ("Q11", "Raw rows stamped in UTC (legacy_pos / 'Z')", f"{PS['raw_utc_rows']:,}"),
                ("Q12", "Experiment night orders/user & % lift", "Free Delivery 0.7467 vs Control 0.6501 (+14.85% lift, p=1.7e-10)"),
            ]
            render_html_table(pd.DataFrame(q_rows, columns=["#", "Business Question", "Validated Result"]))


# ==================================================================
# PAGE 2: DATA QUALITY & AUDIT
# ==================================================================
elif page == "2. Data Quality & Audit":
    st.markdown("### Phase 1 Data Quality & Cleaning Audit")
    st.markdown(
        "<div class='callout-box'>"
        "Every raw row is audited deterministically without silent drops. "
        "<strong>17,710 legacy_pos rows</strong> cross the midnight–4 AM night/day boundary upon UTC→IST conversion, "
        "and <strong>4,303 refunds</strong> cross the night/day boundary due to an exact +6 hour refund lag — "
        "proving why timezone normalization and original-order refund linkage are non-negotiable."
        "</div>",
        unsafe_allow_html=True,
    )

    k = st.columns(6)
    with k[0]:
        render_kpi("Raw Order Rows", f"{PS['raw_row_count']:,}", "15 columns")
    with k[1]:
        render_kpi("Duplicates Removed", f"{PS['duplicate_rows_removed_total']:,}", "0 attr conflicts post-norm", tone="warn")
    with k[2]:
        render_kpi("UTC Raw Rows", f"{PS['raw_utc_rows']:,}", "legacy_pos ('Z' suffix)")
    with k[3]:
        render_kpi("Test Rows (Raw)", f"{PS['test_rows_raw']:,}", f"{PS['test_rows_removed_after_dedup']} unique post-dedup")
    with k[4]:
        render_kpi("Clean Refunds", f"{PS['refund_transactions_clean']:,}", "0 orphans, 4,303 cross-boundary")
    with k[5]:
        render_kpi("Final Delivered (16w)", f"{PS['delivered_orders_clean_16w']:,}", f"{RECON['passed']}/{RECON['total_checks']} checks PASS", tone="pos")

    # Cleaning Waterfall
    wf_fig = go.Figure(go.Waterfall(
        orientation="v",
        measure=["absolute", "relative", "relative", "relative", "relative", "total"],
        x=["Raw Rows", "Duplicates", "Unique Test Orders", "Cancelled Orders", "Refund Rows (Separated)", "Clean Delivered (16w)"],
        y=[
            PS["raw_row_count"],
            -PS["duplicate_rows_removed_total"],
            -PS["test_rows_removed_after_dedup"],
            -PS["cancelled_orders_clean"],
            -PS["refund_transactions_clean"],
            PS["delivered_orders_clean_16w"],
        ],
        text=[
            f"{PS['raw_row_count']:,}",
            f"-{PS['duplicate_rows_removed_total']:,}",
            f"-{PS['test_rows_removed_after_dedup']:,}",
            f"-{PS['cancelled_orders_clean']:,}",
            f"-{PS['refund_transactions_clean']:,}",
            f"{PS['delivered_orders_clean_16w']:,}",
        ],
        textposition="outside",
        connector={"line": {"color": "#CBD5E1"}},
        increasing={"marker": {"color": PALETTE["emerald"]}},
        decreasing={"marker": {"color": PALETTE["crimson"]}},
        totals={"marker": {"color": PALETTE["blue"]}},
    ))
    st.plotly_chart(style_plotly(wf_fig, 340, "Row-Level Cleaning Waterfall (Raw → Analytical Population)"), width="stretch")

    st.markdown("#### Mandatory Data Quality Summary Table")
    render_html_table(DATA["dq_summary"])

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Canonical City Mapping Audit (13 Raw → 4 Clean)")
        render_html_table(DATA["city_audit"])
    with c2:
        st.markdown("#### Independent Reconciliation Checks (Addendum G)")
        recon_df = pd.DataFrame(RECON["checks"])[["check_id", "description", "value_a", "value_b", "status"]]
        render_html_table(recon_df, max_rows=30)

    # Timezone impact chart
    tz_df = pd.DataFrame([
        {"Classification": "Before UTC→IST Fix (Naive)", "Orders": PS["raw_utc_night_before_tz_fix"]},
        {"Classification": "After UTC→IST Fix (True IST)", "Orders": PS["raw_utc_night_after_tz_fix"]},
    ])
    fig_tz = px.bar(
        tz_df, x="Classification", y="Orders", color="Classification",
        color_discrete_sequence=[PALETTE["crimson"], PALETTE["emerald"]],
        text=tz_df["Orders"].apply(lambda x: f"{x:,}"),
    )
    fig_tz.update_layout(showlegend=False)
    st.plotly_chart(style_plotly(fig_tz, 280, "Impact of UTC→IST Conversion on legacy_pos Night Classification (Zero Overlap)"), width="stretch")


# ==================================================================
# PAGE 3: UNIT ECONOMICS
# ==================================================================
elif page == "3. Unit Economics":
    if not empty_guard(fdf):
        n_sub = fdf[fdf["is_night"]]
        d_sub = fdf[~fdf["is_night"]]

        # Waterfall (Post-launch Night from unit_economics_results.json OR filtered night)
        st.markdown("### Night Delivery Margin Waterfall & Store-Night Overhead Economics")
        k = st.columns(5)
        n_ue = UE["financial_summary"]["night"]
        d_ue = UE["financial_summary"]["day"]
        with k[0]:
            render_kpi("Night CM / Order (Post-Launch)", fmt_inr(n_ue["per_order"]["cm_inr"], 2), f"Total {fmt_inr_compact(n_ue['total_cm_inr'])}", tone="neg")
        with k[1]:
            render_kpi("Day CM / Order (Post-Launch)", fmt_inr(d_ue["per_order"]["cm_inr"], 2), f"Total {fmt_inr_compact(d_ue['total_cm_inr'])}", tone="pos")
        with k[2]:
            render_kpi("Store-Night Overhead", fmt_inr_compact(UE["breakeven"]["total_store_night_overhead_inr"]), f"896 store-nights × ₹2,300 (₹70.23/ord)")
        with k[3]:
            render_kpi("Break-Even (Current Mix)", f"{UE['breakeven']['current_mix_breakeven_orders_per_sn']} ord/sn", f"Actual avg: {UE['breakeven']['actual_avg_orders_per_store_night']} (+53% needed)", tone="warn")
        with k[4]:
            render_kpi("Break-Even (₹25 Fee)", f"{UE['breakeven']['fee25_breakeven_orders_per_sn']} ord/sn", "BLR (45.0) & MUM (40.1) clear it!", tone="pos")

        # Per-order Night Waterfall
        c1, c2 = st.columns([1.25, 1])
        with c1:
            po = n_ue["per_order"]
            fig_wf = go.Figure(go.Waterfall(
                orientation="v",
                measure=["absolute", "relative", "total", "relative", "relative", "total", "relative", "total"],
                x=["Net Goods Margin<br>(22% post-disc & ref)", "Delivery Fee<br>(avg mix)", "Net Revenue", "Rider Cost<br>(Night)", "Packaging", "Pre-OH CM", "Store-Night OH<br>(₹2,300/sn)", "Final CM<br>per Order"],
                y=[po["net_goods_margin_inr"], po["delivery_fee_inr"], 0, -po["rider_cost_inr"], -po["packaging_cost_inr"], 0, -po["store_night_overhead_inr"], 0],
                text=[f"₹{po['net_goods_margin_inr']:.2f}", f"+₹{po['delivery_fee_inr']:.2f}", f"₹{po['net_revenue_inr']:.2f}", f"-₹{po['rider_cost_inr']:.2f}", f"-₹{po['packaging_cost_inr']:.2f}", f"+₹{po['cm_pre_store_inr']:.2f}", f"-₹{po['store_night_overhead_inr']:.2f}", f"-₹{abs(po['cm_inr']):.2f}"],
                textposition="outside",
                increasing={"marker": {"color": PALETTE["emerald"]}},
                decreasing={"marker": {"color": PALETTE["crimson"]}},
                totals={"marker": {"color": PALETTE["blue"]}},
            ))
            st.plotly_chart(style_plotly(fig_wf, 360, "Per-Order Night Contribution Margin Waterfall (Post-Launch)"), width="stretch")

        with c2:
            exp_ue_df = pd.DataFrame(UE["night_by_experiment_group"])
            fig_eg = go.Figure()
            fig_eg.add_bar(name="Pre-Overhead CM / Order", x=exp_ue_df["experiment_group"], y=exp_ue_df["avg_cm_pre_store_inr"], marker_color=PALETTE["emerald"], text=exp_ue_df["avg_cm_pre_store_inr"].apply(lambda v: f"₹{v:.2f}"), textposition="outside")
            fig_eg.add_bar(name="Final CM / Order (incl. OH)", x=exp_ue_df["experiment_group"], y=exp_ue_df["avg_cm_inr"], marker_color=PALETTE["crimson"], text=exp_ue_df["avg_cm_inr"].apply(lambda v: f"₹{v:.2f}"), textposition="outside")
            fig_eg.update_layout(barmode="group", yaxis_title="INR per Night Order")
            st.plotly_chart(style_plotly(fig_eg, 360, "Night CM: Control (₹25 Fee) vs Free Delivery (₹0)"), width="stretch")

        # Filtered City & Hour-Band charts
        c3, c4 = st.columns(2)
        with c3:
            city_cm_rows = []
            for city in sorted(fdf["city"].unique()):
                sub = fdf[fdf["city"] == city]
                oh = compute_scoped_overhead(sub) if is_full_store_night_scope() else float(sub.loc[sub["is_night"], "store_night_cost"].sum())
                cm = float(sub["contribution_margin_pre_store"].sum()) - oh
                city_cm_rows.append({"city": city, "orders": len(sub), "total_cm": cm, "cm_per_order": cm / len(sub)})
            cdf = pd.DataFrame(city_cm_rows).sort_values("cm_per_order")
            fig_c = px.bar(
                cdf, x="city", y="cm_per_order", color="cm_per_order",
                color_continuous_scale=[PALETTE["crimson"], "#FDE68A", PALETTE["emerald"]],
                text=cdf["cm_per_order"].apply(lambda v: f"₹{v:.2f}"),
                labels={"cm_per_order": "CM / Order (INR)", "city": ""},
            )
            fig_c.add_hline(y=0, line_color=PALETTE["navy"], line_width=1)
            fig_c.update_layout(coloraxis_showscale=False)
            st.plotly_chart(style_plotly(fig_c, 320, "Contribution Margin / Order by City (Filtered)"), width="stretch")

        with c4:
            hr_df = (
                fdf.groupby(["order_hour", "order_type"], as_index=False)
                .agg(orders=("order_id", "count"), cm_per_order=("contribution_margin", "mean"))
            )
            fig_h = px.bar(
                hr_df, x="order_hour", y="cm_per_order", color="order_type",
                color_discrete_map={"Day": PALETTE["blue"], "Night": PALETTE["violet"]},
                labels={"order_hour": "Hour of Day (IST)", "cm_per_order": "CM / Order (INR)"},
            )
            fig_h.add_hline(y=0, line_color=PALETTE["navy"], line_width=1)
            fig_h.update_layout(xaxis=dict(dtick=1))
            st.plotly_chart(style_plotly(fig_h, 320, "CM / Order by IST Hour (Filtered)"), width="stretch")

        # City x Hour-Band Heatmap
        hm = fdf.pivot_table(index="city", columns="hour_band", values="contribution_margin", aggfunc="mean")
        fig_hm = px.imshow(
            hm, text_auto=".1f", aspect="auto",
            color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
            labels={"color": "CM / Order (₹)"},
        )
        st.plotly_chart(style_plotly(fig_hm, 280, "City × Hour-Band Contribution Margin Matrix (INR / Order)"), width="stretch")

        # Store-night volume curve & City break-even table
        c5, c6 = st.columns(2)
        with c5:
            vc_df = pd.DataFrame(UE["store_night_volume_curve"])
            fig_vc = px.bar(
                vc_df, x="orders_bin", y="avg_cm_per_order_inr",
                color="avg_cm_per_order_inr",
                color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
                text=vc_df["avg_cm_per_order_inr"].apply(lambda v: f"₹{v:.1f}"),
                labels={"orders_bin": "Orders per Store-Night", "avg_cm_per_order_inr": "Avg CM / Order (₹)"},
            )
            fig_vc.add_hline(y=0, line_color=PALETTE["navy"])
            fig_vc.update_layout(coloraxis_showscale=False)
            st.plotly_chart(style_plotly(fig_vc, 300, "Fixed Overhead Leverage: Volume vs CM / Order"), width="stretch")

        with c6:
            st.markdown("#### City Night Break-Even Table")
            be_df = pd.DataFrame(UE["city_night_ue"])[[
                "city", "night_orders", "orders_per_store_night", "cm_per_order_inr",
                "breakeven_orders_per_sn_current_mix", "breakeven_orders_per_sn_fee25",
                "hypothetical_cm_if_all_fee25_same_vol_inr",
            ]]
            be_df.columns = ["City", "Night Orders", "Ord/Store-Night", "CM/Ord (₹)", "BE (Mix)", "BE (₹25 Fee)", "Hyp. CM (₹25 Fee)"]
            render_html_table(be_df)

        st.markdown("#### Hypothetical Sensitivity Scenarios (NOT Observed Results)")
        sc_df = pd.DataFrame(UE["sensitivity_scenarios"])[[
            "scenario", "label", "cities", "assumed_fee_inr", "assumed_volume_mult", "est_cm_inr", "est_cm_per_order_inr"
        ]]
        sc_df.columns = ["Scenario", "Type", "Cities", "Fee (₹)", "Vol Mult", "Est. Total CM (₹)", "Est. CM/Ord (₹)"]
        render_html_table(sc_df)

        # Drill-down: City -> Store -> Sample Individual Orders
        st.markdown("#### Drill-Down: City → Store → Individual Orders")
        d1, d2 = st.columns(2)
        with d1:
            dd_city = st.selectbox("Select City for Drill-Down", sorted(fdf["city"].unique()))
        with d2:
            avail_stores = sorted(fdf.loc[fdf["city"] == dd_city, "store_id"].unique())
            dd_store = st.selectbox("Select Store", avail_stores)
        dd_orders = fdf[(fdf["city"] == dd_city) & (fdf["store_id"] == dd_store)][[
            "order_id", "created_at_ist_str", "order_type", "experiment_group",
            "gmv", "discount", "delivery_fee", "refund_amount", "rider_cost",
            "store_night_cost", "contribution_margin", "is_on_time",
        ]].head(25)
        render_html_table(dd_orders, max_rows=25)


# ==================================================================
# PAGE 4: CUSTOMER BEHAVIOUR
# ==================================================================
elif page == "4. Customer Behaviour":
    if not empty_guard(fdf):
        n_df = fdf[fdf["is_night"]]
        d_df = fdf[~fdf["is_night"]]

        st.markdown("### Customer Habits, Cohorts, Refunds & SLA Performance")
        c_rep = float((n_df.groupby("customer_id")["order_id"].count() >= 2).mean() * 100) if len(n_df) else 0.0
        n_cust = int(n_df["customer_id"].nunique())
        n_ref_rate = float(n_df["refund_amount"].sum() / n_df["gmv"].sum() * 100) if len(n_df) else 0.0
        d_ref_rate = float(d_df["refund_amount"].sum() / d_df["gmv"].sum() * 100) if len(d_df) else 0.0
        n_ot = float((n_df["delivered_minutes"] <= n_df["promised_minutes"]).mean() * 100) if len(n_df) else 0.0
        d_ot = float((d_df["delivered_minutes"] <= d_df["promised_minutes"]).mean() * 100) if len(d_df) else 0.0

        k = st.columns(5)
        with k[0]:
            render_kpi("Night Repeat Rate", f"{c_rep:.2f}%", f"{n_cust:,} unique night buyers", tone="pos")
        with k[1]:
            render_kpi("Night Refund Rate", f"{n_ref_rate:.2f}%", "vs Day " + f"{d_ref_rate:.2f}%", tone="warn")
        with k[2]:
            render_kpi("Night On-Time %", f"{n_ot:.2f}%", "15-min promised SLA", tone="pos")
        with k[3]:
            render_kpi("Day On-Time %", f"{d_ot:.2f}%", "10-min promised SLA", tone="warn")
        with k[4]:
            render_kpi("Avg Night Ord / Buyer", f"{(len(n_df)/n_cust):.2f}" if n_cust else "0", "Over filtered period")

        c1, c2 = st.columns(2)
        with c1:
            freq_df = pd.DataFrame(EXP["night_frequency_distribution"])
            fig_f = px.bar(
                freq_df, x="night_orders_placed", y="customers",
                color_discrete_sequence=[PALETTE["violet"]],
                text="customers",
                labels={"night_orders_placed": "Night Orders Placed (Post-Launch)", "customers": "Customers"},
            )
            fig_f.update_layout(xaxis=dict(dtick=1))
            st.plotly_chart(style_plotly(fig_f, 330, "Night Order Frequency Distribution (Post-Launch)"), width="stretch")

        with c2:
            # Refund rate & On-time comparison by City
            cs = fdf.groupby(["city", "order_type"], as_index=False).agg(
                gmv=("gmv", "sum"),
                refund=("refund_amount", "sum"),
                on_time_pct=("is_on_time", lambda s: s.mean() * 100),
            )
            cs["refund_rate_pct"] = cs["refund"] / cs["gmv"] * 100
            fig_r = px.bar(
                cs, x="city", y="refund_rate_pct", color="order_type", barmode="group",
                color_discrete_map={"Day": PALETTE["blue"], "Night": PALETTE["violet"]},
                text=cs["refund_rate_pct"].apply(lambda v: f"{v:.2f}%"),
                labels={"refund_rate_pct": "GMV Refund Rate (%)", "city": ""},
            )
            st.plotly_chart(style_plotly(fig_r, 330, "GMV Refund Rate by City & Segment (Filtered)"), width="stretch")

        # Cohort Retention Heatmap
        st.markdown("#### First-Night-Order Cohort Retention (% Active in Subsequent Launch Weeks)")
        coh_df = pd.DataFrame(EXP["first_night_cohort_retention"])
        z_cols = [f"W+{i}" for i in range(8)]
        z_vals = coh_df[z_cols].to_numpy(dtype=float)
        fig_coh = go.Figure(data=go.Heatmap(
            z=z_vals, x=z_cols, y=coh_df["cohort_week"],
            colorscale="Blues", text=np.where(np.isnan(z_vals), "", np.char.add(np.round(z_vals, 1).astype(str), "%")),
            texttemplate="%{text}", hoverongaps=False,
        ))
        st.plotly_chart(style_plotly(fig_coh, 320, "Weekly Night Repeat Retention by First-Order Cohort"), width="stretch")

        # Bonus A: Daytime behaviour of night users
        st.markdown("#### Bonus A: Do Night Users Order More During the Day? *(Observational — Not Causal)*")
        ba = EXP["bonus_a_daytime_behaviour"]
        ba_df = pd.DataFrame([
            {"Segment": "Night Users (≥1 night order)", "Customers": ba["night_users_n"], "Avg Day Orders": ba["night_users_avg_day_orders"], "Avg Day GMV (₹)": ba["night_users_avg_day_gmv_inr"], "Day Repeat Rate (%)": ba["night_users_day_repeat_rate_among_buyers_pct"], "Weekly Day Freq": ba["night_users_weekly_day_freq"]},
            {"Segment": "Non-Night Users (0 night orders)", "Customers": ba["non_night_users_n"], "Avg Day Orders": ba["non_night_users_avg_day_orders"], "Avg Day GMV (₹)": ba["non_night_users_avg_day_gmv_inr"], "Day Repeat Rate (%)": ba["non_night_users_day_repeat_rate_among_buyers_pct"], "Weekly Day Freq": ba["non_night_users_weekly_day_freq"]},
        ])
        render_html_table(ba_df)
        st.caption(
            f"Welch t-test p-value for daytime orders = **{ba['day_orders_p_value']}**; "
            f"daytime GMV = **{ba['day_gmv_p_value']}**. "
            "No halo effect or cannibalization is detected — daytime demand is virtually identical."
        )


# ==================================================================
# PAGE 5: EXPERIMENT ANALYSIS
# ==================================================================
elif page == "5. Experiment Analysis":
    st.markdown("### Randomized Free-Delivery Experiment Analysis (ITT, n = 42,000 Assigned Users)")
    st.markdown(
        "<div class='callout-warn'>"
        "<strong>Key Finding:</strong> Free delivery generated a statistically significant "
        "<strong>+14.85% headline lift</strong> in night orders/user (p = 1.66e-10) — "
        "<strong>BUT the weekly lift decayed monotonically from +36.57% (W1) to -0.03% (W8, p = 0.994)</strong> "
        "(slope = -4.26 pp/week, p = 0.002). Meanwhile, it reduced total CM by <strong>-₹14.44/user</strong> "
        "(95% CI [-₹20.53, -₹8.52], p = 3.9e-6). <strong>Subsidizing night delivery is value-destructive.</strong>"
        "</div>",
        unsafe_allow_html=True,
    )

    srm = EXP["randomization"]["srm"]
    k = st.columns(5)
    with k[0]:
        render_kpi("SRM Check (χ²)", f"p = {srm['p_value']}", f"{srm['free_delivery_n']:,} vs {srm['control_n']:,} (PASS)", tone="pos")
    with k[1]:
        render_kpi("Primary Lift (W9–W16)", "+14.85%", "0.7467 vs 0.6501 ord/user", tone="pos")
    with k[2]:
        render_kpi("Week 1 → Week 8 Lift", "+36.6% → -0.03%", "W8 p = 0.994 (faded!)", tone="neg")
    with k[3]:
        render_kpi("Total CM Diff / User", "-₹14.44", "95% CI [-₹20.53, -₹8.52]", tone="neg")
    with k[4]:
        render_kpi("Night CM Diff / User", "-₹19.43", "3.7× larger night loss", tone="neg")

    # Weekly Novelty Effect Chart
    nov_df = pd.DataFrame(EXP["weekly_novelty"])
    c1, c2 = st.columns(2)
    with c1:
        fig_nv = go.Figure()
        fig_nv.add_trace(go.Scatter(
            x=nov_df["post_launch_week"], y=nov_df["treat_night_freq"],
            mode="lines+markers", name="Free Delivery (₹0)", line=dict(color=PALETTE["violet"], width=3),
        ))
        fig_nv.add_trace(go.Scatter(
            x=nov_df["post_launch_week"], y=nov_df["ctrl_night_freq"],
            mode="lines+markers", name="Control (₹25)", line=dict(color=PALETTE["slate"], width=3, dash="dash"),
        ))
        fig_nv.update_layout(xaxis_title="Post-Launch Week (1 = W9, 8 = W16)", yaxis_title="Night Orders / Assigned User")
        st.plotly_chart(style_plotly(fig_nv, 340, "Weekly Night Frequency: Treatment Decays to Control"), width="stretch")

    with c2:
        fig_lift = go.Figure()
        fig_lift.add_trace(go.Scatter(
            x=nov_df["post_launch_week"], y=nov_df["freq_lift_pct"],
            mode="lines+markers", name="Lift % (with 95% CI)",
            line=dict(color=PALETTE["crimson"], width=2.5),
            error_y=dict(
                type="data", symmetric=False,
                array=nov_df["freq_lift_ci_high_pct"] - nov_df["freq_lift_pct"],
                arrayminus=nov_df["freq_lift_pct"] - nov_df["freq_lift_ci_low_pct"],
            ),
        ))
        fig_lift.add_hline(y=0, line_dash="dash", line_color=PALETTE["navy"])
        fig_lift.update_layout(xaxis_title="Post-Launch Week (1 = W9, 8 = W16)", yaxis_title="Relative Lift vs Control (%)")
        st.plotly_chart(style_plotly(fig_lift, 340, "Weekly % Lift Decay (Slope = -4.26 pp/wk, R² = 0.81)"), width="stretch")

    st.markdown("#### Full Intention-to-Treat Outcomes (B = 5,000 Customer-Level Bootstrap, seed = 42)")
    out_df = pd.DataFrame(EXP["outcomes"])[[
        "metric", "role", "treatment", "control", "abs_diff", "rel_lift_pct",
        "ci_95_low", "ci_95_high", "p_value", "p_value_holm_adjusted", "stat_significant_5pct",
    ]]
    out_df["p_value"] = out_df["p_value"].apply(lambda p: f"{p:.2e}" if p < 0.001 else f"{p:.4f}")
    out_df["p_value_holm_adjusted"] = out_df["p_value_holm_adjusted"].apply(
        lambda p: "—" if pd.isna(p) else (f"{p:.2e}" if p < 0.001 else f"{p:.4f}")
    )
    out_df["rel_lift_pct"] = out_df["rel_lift_pct"].apply(lambda v: "N/A (neg base)" if pd.isna(v) else f"{v:+.2f}%")
    render_html_table(out_df)
    st.caption("Note: Conditional AOV and conditional night repeat rate are order-/buyer-conditional metrics subject to selection bias; primary causal inference uses ITT metrics across all 42,000 assigned users.")

    c3, c4 = st.columns(2)
    with c3:
        st.markdown("#### City-Level Treatment Heterogeneity")
        ce_df = pd.DataFrame(EXP["city_treatment_effects"])
        fig_ce = go.Figure(go.Bar(
            x=ce_df["city"], y=ce_df["rel_lift_pct"],
            marker_color=[CITY_COLORS[c] for c in ce_df["city"]],
            text=ce_df["rel_lift_pct"].apply(lambda v: f"{v:+.1f}%"), textposition="outside",
        ))
        fig_ce.update_layout(yaxis_title="Night Orders Lift vs Control (%)")
        st.plotly_chart(style_plotly(fig_ce, 300, "Treatment Lift by City (Free Delivery vs Control)"), width="stretch")

    with c4:
        st.markdown("#### Randomization Balance (Pre-Launch Covariates)")
        bal_df = pd.DataFrame(EXP["randomization"]["covariate_balance"])
        render_html_table(bal_df)
        st.caption(f"City distribution χ² = {EXP['randomization']['city_chi2']}, p = {EXP['randomization']['city_p_value']} (balanced). All SMDs << 0.10.")


# ==================================================================
# PAGE 6: FORECAST & ASK THE DATA
# ==================================================================
elif page == "6. Forecast & Ask the Data":
    st.markdown("### Bonus B: 4-Week Night Demand Forecast (Chronological Holdout Backtest)")
    hist_d = pd.DataFrame(FC["historical_daily"])
    fc_d = pd.DataFrame(FC["forecast_daily"])

    fig_fc = go.Figure()
    fig_fc.add_trace(go.Scatter(
        x=hist_d["order_date"], y=hist_d["actual_orders"],
        mode="lines+markers", name="Actual Daily Night Orders",
        line=dict(color=PALETTE["navy"], width=2),
    ))
    fig_fc.add_trace(go.Scatter(
        x=fc_d["order_date"], y=fc_d["hi_95"],
        mode="lines", line=dict(width=0), showlegend=False,
    ))
    fig_fc.add_trace(go.Scatter(
        x=fc_d["order_date"], y=fc_d["lo_95"],
        mode="lines", line=dict(width=0), fill="tonexty",
        fillcolor="rgba(124, 58, 237, 0.15)", name="95% Prediction Interval",
    ))
    fig_fc.add_trace(go.Scatter(
        x=fc_d["order_date"], y=fc_d["hi_80"],
        mode="lines", line=dict(width=0), showlegend=False,
    ))
    fig_fc.add_trace(go.Scatter(
        x=fc_d["order_date"], y=fc_d["lo_80"],
        mode="lines", line=dict(width=0), fill="tonexty",
        fillcolor="rgba(124, 58, 237, 0.28)", name="80% Prediction Interval",
    ))
    fig_fc.add_trace(go.Scatter(
        x=fc_d["order_date"], y=fc_d["forecast"],
        mode="lines", name=f"Forecast ({FC['best_model']})",
        line=dict(color=PALETTE["violet"], width=2.5, dash="dash"),
    ))
    st.plotly_chart(style_plotly(fig_fc, 360, "Daily Night Order Demand: 8-Week History + 4-Week Forecast"), width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Model Backtest Comparison (Holdout: Weeks 15–16)")
        render_html_table(pd.DataFrame(FC["backtest_metrics"]))
    with c2:
        st.markdown("#### 4-Week Aggregated Forecast (Status Quo)")
        render_html_table(pd.DataFrame(FC["forecast_weekly"]))

    with st.expander("Forecast Methodology & Honest Limitations"):
        st.write(f"**Split:** {FC['holdout_split']}")
        for lim in FC["limitations"]:
            st.markdown(f"- {lim}")

    st.divider()
    st.markdown("### Bonus C: Ask the Data *(Safe Predefined DuckDB SQL Templates)*")
    st.caption("100% offline, validated SQL execution — no arbitrary SQL injection or API credentials required.")

    quick_qs = [t["title"] for t in TEMPLATES]
    col_q1, col_q2 = st.columns([2, 1])
    with col_q1:
        user_q = st.text_input(
            "Ask a business question:",
            placeholder="e.g., Which city has the worst night contribution margin?",
        )
    with col_q2:
        preset = st.selectbox("Or choose a validated question:", ["—"] + quick_qs)

    final_q = user_q.strip() if user_q.strip() else (preset if preset != "—" else "")
    if final_q:
        tpl, res_df = answer_question(final_q)
        if tpl is None:
            st.info("Could not match that phrasing to a validated template. Try one of the preset questions above.")
        else:
            st.markdown(f"**Matched Template:** {tpl['title']}")
            st.caption(tpl["summary"])
            render_html_table(res_df)
            with st.expander("View Executed DuckDB SQL"):
                st.code(tpl["sql"].strip(), language="sql")
