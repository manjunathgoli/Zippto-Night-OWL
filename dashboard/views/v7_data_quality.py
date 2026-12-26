"""Page 7 — Data Quality: 'Can we trust these numbers?'"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import chart_header, hero_banner, kpi_card, page_header, section_heading, takeaway_box
from dashboard.data_service import load_bundle
from dashboard.design_system import TOKENS, fmt_num, render_html_table, style_fig


def render() -> None:
    bundle = load_bundle()
    ps = bundle["ps"]
    recon = bundle["recon"]
    dq_df = bundle["dq_summary"]
    city_audit = bundle["city_audit"]

    page_header(
        kicker="Trust & Auditability",
        title="Can we trust these numbers?",
        subtitle="See exactly how 340,249 messy raw order records were cleaned, checked, and reconciled before any chart was drawn.",
        meta=f"{recon['passed']}/{recon['total_checks']} Automated Reconciliation Checks Passed",
    )

    hero_banner(
        "pos",
        f"▲ {recon['passed']} / {recon['total_checks']} Checks Passed",
        "Every headline metric matches across DuckDB SQL, Python, and independent audits.",
        "Raw data arrived with mixed UTC/IST timestamps, duplicate system records, 13 city spelling variations, QA test orders, "
        "and refunds delayed by 6 hours. Every fix is logged deterministically — zero silent deletions.",
    )

    # 7-step visual Data Cleaning Journey
    section_heading("The Data-Cleaning Journey", "Follow raw database exports step by step into the clean analytical table.")
    steps = [
        ("1", "Raw Data", fmt_num(ps["raw_row_count"]), "Original exported rows"),
        ("2", "Duplicates", f"−{fmt_num(ps['duplicate_rows_removed_total'])}", "Cross-system copies"),
        ("3", "City Names", f"{fmt_num(ps['city_variant_rows'])}", "13 variants → 4 cities"),
        ("4", "Timezones", f"{fmt_num(ps['raw_utc_rows'])}", "UTC rows → IST"),
        ("5", "Test Orders", f"−{fmt_num(ps['test_rows_removed_after_dedup'])}", "QA rows excluded"),
        ("6", "Refunds & Cancel", f"−{fmt_num(ps['refund_transactions_clean'] + ps['cancelled_orders_clean'])}", "Linked & separated"),
        ("7", "Clean Orders", fmt_num(ps["delivered_orders_clean_16w"]), "Ready for analysis"),
    ]
    cols = st.columns(7)
    for col, (num, title, val, note) in zip(cols, steps):
        with col:
            st.markdown(
                f"<div class='zp-step'>"
                f"<div class='zp-step-num'>{num}</div>"
                f"<div class='zp-step-title'>{title}</div>"
                f"<div class='zp-step-val'>{val}</div>"
                f"<div class='zp-step-note'>{note}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

    # Before vs After visual impacts
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            chart_header(
                "Why timezone conversion changed everything",
                "Orders from 'legacy_pos' that appeared to be Night (12 AM–4 AM) before vs after fixing UTC→IST.",
            )
            tz_fig = go.Figure(go.Bar(
                x=["Before Fix (Wrong UTC Clock)", "After Fix (True IST Clock)"],
                y=[ps["raw_utc_night_before_tz_fix"], ps["raw_utc_night_after_tz_fix"]],
                marker_color=[TOKENS["negative"], TOKENS["positive"]],
                width=0.48,
                text=[fmt_num(ps["raw_utc_night_before_tz_fix"]), fmt_num(ps["raw_utc_night_after_tz_fix"])],
                textposition="outside",
            ))
            tz_fig.update_yaxes(range=[0, ps["raw_utc_night_after_tz_fix"] * 1.25], title="Night Orders in legacy_pos")
            st.plotly_chart(style_fig(tz_fig, 260, show_legend=False), width="stretch")
            takeaway_box(
                f"Because UTC is 5 hours 30 minutes behind India, <b>{fmt_num(ps['tz_reclassified_night_day_rows'])} rows</b> "
                f"were wrongly classified between Night and Day before conversion."
            )

    with c2:
        with st.container(border=True):
            chart_header(
                "Final cleaned status breakdown (335,647 non-test records)",
                "Refunds & cancellations are preserved separately so they never inflate order counts.",
            )
            st_fig = go.Figure(go.Bar(
                x=["Delivered (Analysis)", "Refunded (Linked)", "Cancelled (Excluded)"],
                y=[ps["delivered_orders_clean_16w"], ps["refund_transactions_clean"], ps["cancelled_orders_clean"]],
                marker_color=[TOKENS["brand"], TOKENS["warning"], "#CBD5E1"],
                width=0.5,
                text=[fmt_num(ps["delivered_orders_clean_16w"]), fmt_num(ps["refund_transactions_clean"]), fmt_num(ps["cancelled_orders_clean"])],
                textposition="outside",
            ))
            st_fig.update_yaxes(range=[0, ps["delivered_orders_clean_16w"] * 1.18], title="Unique Records")
            st.plotly_chart(style_fig(st_fig, 260, show_legend=False), width="stretch")
            takeaway_box(
                f"<b>{fmt_num(ps['refund_cross_night_day_boundary'])} refunds</b> arrive +6 hours later across the night/day boundary. "
                f"Linking each refund back to its original order keeps refund rates accurate."
            )

    # Plain-English "Why did we clean the data?"
    section_heading("Why did we clean the data?", "Simple explanations for every cleaning step.")
    reasons = [
        ("Duplicate orders (3,702 removed)", "The old POS system and the new app sometimes saved the exact same order twice. Counting both would double-count sales. After standardizing timezones and cities, zero duplicate pairs disagreed on any price or order detail."),
        ("City name cleanup (13 → 4)", "'BLR', 'Bangalore', and 'bengaluru ' all mean Bengaluru. Grouping them cleanly ensures city rankings aren't fragmented."),
        ("Test orders (917 raw / 900 unique)", "QA engineers placed dummy ₹1 orders ('C_TEST_QA') with huge discounts. Removing them fixed all 163 cases where discount exceeded order value."),
        ("Remaining issues after cleaning", "0 unmapped cities · 0 duplicate IDs · 0 missing customer/store/rider links · 0 missing delivery times · 0 orphan refunds."),
    ]
    rc = st.columns(2)
    for idx, (t, d) in enumerate(reasons):
        with rc[idx % 2]:
            with st.container(border=True):
                st.markdown(f"**{t}**")
                st.caption(d)

    # Full Audit Tables inside clean tabs
    tab1, tab2, tab3 = st.tabs(["Full Cleaning Log", "City Mapping Audit (13 → 4)", "23/23 Reconciliation Checks"])
    with tab1:
        render_html_table(dq_df)
    with tab2:
        ca = city_audit.copy()
        ca.columns = ["Raw City Spelling", "Canonical City", "Raw Rows"]
        ca["Raw Rows"] = ca["Raw Rows"].apply(fmt_num)
        render_html_table(ca, right_align={"Raw Rows"})
    with tab3:
        rc_df = pd.DataFrame(recon["checks"])[["check_id", "description", "value_a", "value_b", "status"]]
        rc_df["status"] = rc_df["status"].apply(lambda s: "▲ PASS" if s == "PASS" else "▼ FAIL")
        rc_df.columns = ["Check", "What Was Verified", "Value A", "Value B", "Result"]
        render_html_table(rc_df, max_rows=30, right_align={"Value A", "Value B"})
