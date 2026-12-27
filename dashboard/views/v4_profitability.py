"""Page 4 — Profitability: 'Are we making money on every delivery?'"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import chart_with_table

from dashboard.components import chart_header, empty_state, kpi_card, page_header, section_heading, takeaway_box
from dashboard.data_service import (
    compute_overhead_for_slice,
    date_range_label,
    filter_orders,
    get_filter_state,
    load_bundle,
    summarize_orders,
)
from dashboard.design_system import TOKENS, fmt_inr, fmt_inr_compact, fmt_num, render_html_table, style_fig


def render() -> None:
    bundle = load_bundle()
    filters = get_filter_state()
    df = filter_orders(bundle, filters, only_night=True)

    page_header(
        kicker="Unit Economics",
        title="Are we making money on every delivery?",
        subtitle="Trace every rupee from grocery margin and delivery fees down through rider payouts, packaging, and overnight store costs.",
        meta=f"Midnight economics (12 AM–4 AM) · {date_range_label(filters)}",
    )

    if df.empty:
        empty_state("No midnight orders match your current filters. Try enabling Night orders or expanding the date range.")
        return

    oh, fsn_sub = compute_overhead_for_slice(df, bundle, filters, include_night=True)
    s = summarize_orders(df, oh)
    n = s["orders"]

    # Top KPI strip
    k = st.columns(4)
    with k[0]:
        kpi_card("Revenue per Night Order", fmt_inr(s["net_revenue"] / n), "Goods margin (22%) + delivery fee.", tech_label="Net Revenue / Order")
    with k[1]:
        kpi_card("Before Store Overhead", fmt_inr(s["cm_pre_store"] / n), "After ₹58 rider & ₹7 packaging.", tech_label="Variable CM / Order", badge="▲ Positive" if s["cm_pre_store"] >= 0 else "▼ Negative", badge_tone="pos" if s["cm_pre_store"] >= 0 else "neg")
    with k[2]:
        kpi_card("Store-Night Cost / Order", fmt_inr(oh / n), "Fixed ₹2,300/store-night spread over orders.", tech_label="Fixed Overhead / Order", badge="● Fixed cost", badge_tone="warn")
    with k[3]:
        kpi_card("Final Money Left / Order", fmt_inr(s["cm_per_order"]), f"Total: {fmt_inr_compact(s['cm'])}", tech_label="Contribution Margin / Order", badge="▲ Profitable" if s["cm_per_order"] >= 0 else "▼ Loss", badge_tone="pos" if s["cm_per_order"] >= 0 else "neg")

    # Main Waterfall
    section_heading("Where Does the Money Go?", "Follow an average midnight order from gross margin to final cash left over.")
    with st.container(border=True):
        chart_header(
            "Where does the money from one night order go?",
            "Green adds cash, red subtracts costs, purple shows running subtotals (after discounts, per the cost-sheet formula).",
        )
        ngm_o = s["net_goods_margin"] / n
        fee_o = s["delivery_fee"] / n
        nr_o = s["net_revenue"] / n
        rid_o = s["rider_cost"] / n
        pkg_o = s["packaging_cost"] / n
        pre_o = s["cm_pre_store"] / n
        oh_o = oh / n
        cm_o = s["cm_per_order"]

        fig_wf = go.Figure(go.Waterfall(
            orientation="v",
            measure=["absolute", "relative", "total", "relative", "relative", "total", "relative", "total"],
            x=[
                "Goods Margin\n(22% net)", "+ Delivery\nFee", "Net\nRevenue",
                "− Rider\nPayout", "− Packaging\n(₹7)", "Before Store\nOverhead",
                "− Store-Night\nOverhead", "Final Money\nLeft / Order",
            ],
            y=[ngm_o, fee_o, 0, -rid_o, -pkg_o, 0, -oh_o, 0],
            text=[
                fmt_inr(ngm_o), f"+{fmt_inr(fee_o)}", fmt_inr(nr_o),
                f"−{fmt_inr(rid_o)}", f"−{fmt_inr(pkg_o)}", fmt_inr(pre_o),
                f"−{fmt_inr(oh_o)}", fmt_inr(cm_o),
            ],
            textposition="outside",
            connector=dict(line=dict(color=TOKENS["border_strong"], width=1.1)),
            increasing=dict(marker=dict(color=TOKENS["positive"])),
            decreasing=dict(marker=dict(color=TOKENS["negative"])),
            totals=dict(marker=dict(color=TOKENS["brand"])),
        ))
        fig_wf.update_yaxes(title="INR per Night Order (₹)", range=[min(cm_o - 22, -45), nr_o + 28])
        chart_with_table(fig_wf, 360, show_legend=False)
        takeaway_box(
            f"Each night order actually <b>contributes +{fmt_inr(pre_o)}</b> before fixed overhead — the loss comes because "
            f"<b>{fmt_inr(oh_o)}/order</b> of fixed store-night cost exceeds that margin by <b>{fmt_inr(abs(cm_o))}/order</b>."
        )

    # Cost Composition + Keeping Stores Open
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            chart_header("What is night operating cost made of?", "Where every rupee of night operating cost is spent.")
            cost_df = pd.DataFrame([
                {"Cost": "Store-Night Overhead (Fixed)", "INR": oh, "Type": "Fixed"},
                {"Cost": "Rider Payouts (Variable)", "INR": s["rider_cost"], "Type": "Variable"},
                {"Cost": "Packaging (Variable)", "INR": s["packaging_cost"], "Type": "Variable"},
            ]).sort_values("INR", ascending=True)
            fig_cb = go.Figure(go.Bar(
                y=cost_df["Cost"], x=cost_df["INR"] / 1e5, orientation="h",
                marker_color=[TOKENS["accent"], TOKENS["warning"], TOKENS["negative"]],
                text=[f"{fmt_inr_compact(v)} ({v / (oh + s['rider_cost'] + s['packaging_cost']) * 100:.0f}%)" for v in cost_df["INR"]],
                textposition="outside",
            ))
            fig_cb.update_xaxes(range=[0, max(cost_df["INR"].max() / 1e5 * 1.45, 5)], title="Total Cost (₹ Lakh)")
            chart_with_table(fig_cb, 250, show_legend=False)
            takeaway_box("Fixed store-night cost is the single largest expense — even ahead of rider payouts.")

    with c2:
        with st.container(border=True):
            chart_header("What does it cost to keep stores open at night?", "Night-enabled stores incur ₹2,300/night even if zero customers order.")
            n_sn = len(fsn_sub)
            zero_sn = int(fsn_sub["is_zero_order_night"].sum()) if n_sn else 0
            active_sn = n_sn - zero_sn
            zero_cost = float(fsn_sub["stranded_overhead"].sum()) if n_sn else 0.0
            oh_cols = st.columns(4)
            oh_metrics = [
                ("Eligible Nights", fmt_num(n_sn)),
                ("Nights w/ Orders", fmt_num(active_sn)),
                ("Zero-Order Nights", fmt_num(zero_sn)),
                ("Zero-Order Cost", fmt_inr(zero_cost, 0)),
            ]
            for oc, (lbl, val) in zip(oh_cols, oh_metrics):
                with oc:
                    st.markdown(
                        f"<div style='background:#F7F8FC;border:1px solid #E8EAF0;border-radius:8px;padding:0.55rem;text-align:center;'>"
                        f"<div style='font-size:0.68rem;color:#687386;font-weight:600;'>{lbl}</div>"
                        f"<div style='font-size:1.1rem;font-weight:700;color:#172033;margin-top:2px;'>{val}</div></div>",
                        unsafe_allow_html=True,
                    )
            st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
            city_oh = fsn_sub.groupby("city", as_index=False)["store_night_cost"].sum()
            city_oh_ord = df.groupby("city", as_index=False)["order_id"].count().rename(columns={"order_id": "orders"})
            coh_m = city_oh.merge(city_oh_ord, on="city", how="left").fillna(0)
            coh_m["Overhead / Ord"] = coh_m["store_night_cost"] / coh_m["orders"].replace(0, pd.NA)
            coh_disp = pd.DataFrame({
                "City": coh_m["city"],
                "Total Overhead": coh_m["store_night_cost"].apply(lambda v: fmt_inr(v, 0)),
                "Orders": coh_m["orders"].apply(fmt_num),
                "Overhead / Order": coh_m["Overhead / Ord"].apply(lambda v: fmt_inr(v) if pd.notna(v) else "—"),
            })
            render_html_table(coh_disp, right_align={"Total Overhead", "Orders", "Overhead / Order"})
            if zero_sn == 0:
                takeaway_box("Good news: all eligible store-nights received orders (10–66/night), so ₹0 was stranded on empty nights. We still track the full calendar so empty nights can never hide.")

    # Weekly Margin Trend & Volume Leverage
    section_heading("Trends & Break-Even Scenarios", "Does higher volume solve profitability? And what happens if we adjust fees or cities?")
    t1, t2 = st.columns(2, gap="medium")
    with t1:
        with st.container(border=True):
            chart_header("Is money left per night order improving each week?", "Track whether night economics improved or worsened since launch.")
            wk = df.groupby("week_num", as_index=False).agg(cm_pre=("contribution_margin_pre_store", "sum"), orders=("order_id", "count"))
            wk_oh = fsn_sub.groupby("week_num", as_index=False)["store_night_cost"].sum()
            wkm = wk.merge(wk_oh, on="week_num", how="left").fillna(0)
            wkm["cm_per_ord"] = (wkm["cm_pre"] - wkm["store_night_cost"]) / wkm["orders"]
            wkm["wk"] = wkm["week_num"].apply(lambda w: f"W{int(w)}")
            fig_w = go.Figure(go.Bar(
                x=wkm["wk"], y=wkm["cm_per_ord"],
                marker_color=[TOKENS["positive"] if v >= 0 else TOKENS["negative"] for v in wkm["cm_per_ord"]],
                text=[fmt_inr(v) for v in wkm["cm_per_ord"]], textposition="outside",
            ))
            fig_w.add_hline(y=0, line_color=TOKENS["text"], line_width=1)
            fig_w.update_yaxes(range=[min(wkm["cm_per_ord"].min() * 1.35, -10), max(wkm["cm_per_ord"].max() * 1.3, 10)], title="Money Left / Order (₹)")
            chart_with_table(fig_w, 260, show_legend=False)
            takeaway_box("Losses widened slightly after Launch Week 1 as the temporary free-delivery order spike faded.")

    with t2:
        with st.container(border=True):
            chart_header("Does more volume per store make night pay?", "Average money left per order by orders received at a store in one night.")
            vc = pd.DataFrame(bundle["ue"]["store_night_volume_curve"])
            fig_vc = go.Figure(go.Bar(
                x=vc["orders_bin"], y=vc["avg_cm_per_order_inr"],
                marker_color=[TOKENS["positive"] if v >= 0 else TOKENS["negative"] for v in vc["avg_cm_per_order_inr"]],
                text=[f"{fmt_inr(v, 1)}" for v in vc["avg_cm_per_order_inr"]], textposition="outside",
            ))
            fig_vc.add_hline(y=0, line_color=TOKENS["text"], line_width=1)
            fig_vc.update_xaxes(title="Orders at Store in One Night")
            fig_vc.update_yaxes(range=[min(vc["avg_cm_per_order_inr"].min() * 1.25, -15), max(vc["avg_cm_per_order_inr"].max() * 1.5, 15)], title="Avg Money Left / Order (₹)")
            chart_with_table(fig_vc, 260, show_legend=False)
            takeaway_box("Store-nights with <b>51–66 orders</b> are profitable <b>67.7%</b> of the time; those under 30 orders lose money 100% of the time.")

    with st.expander("Explore 'What-If' Sensitivity Scenarios (Hypothetical — Not Observed Results)"):
        st.caption("These scenarios illustrate directional trade-offs assuming current unit costs unless stated. They are NOT observed historical outcomes.")
        sc = pd.DataFrame(bundle["ue"]["sensitivity_scenarios"])
        sc_disp = pd.DataFrame({
            "Scenario": sc["scenario"],
            "Type": sc["label"],
            "Fee (₹)": sc["assumed_fee_inr"].apply(lambda v: f"₹{v:.0f}"),
            "Est. Total CM": sc["est_cm_inr"].apply(lambda v: fmt_inr(v, 0)),
            "Est. CM / Ord": sc["est_cm_per_order_inr"].apply(lambda v: fmt_inr(v, 2)),
        })
        render_html_table(sc_disp, right_align={"Fee (₹)", "Est. Total CM", "Est. CM / Ord"})
