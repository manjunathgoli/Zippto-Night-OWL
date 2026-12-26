"""Page 5 — Customer Behaviour: 'Who is ordering at night, and do they come back?'"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import chart_header, empty_state, kpi_card, page_header, section_heading, takeaway_box
from dashboard.data_service import date_range_label, filter_orders, get_filter_state, load_bundle
from dashboard.design_system import CITY_COLORS, TOKENS, fmt_inr, fmt_num, fmt_pct, render_html_table, style_fig


def render() -> None:
    bundle = load_bundle()
    filters = get_filter_state()
    df_night = filter_orders(bundle, filters, only_night=True, ignore_bands=True)
    df_day = filter_orders(bundle, filters, ignore_types=True, ignore_bands=True)
    df_day = df_day[~df_day["is_night"]]

    page_header(
        kicker="Customer Retention",
        title="Who is ordering at night, and do they come back?",
        subtitle="Understand repeat buying habits, how often customers return, and whether night shoppers also buy more during the day.",
        meta=f"Midnight buyers (12 AM–4 AM) · {date_range_label(filters)}",
    )

    if df_night.empty:
        empty_state("No midnight customer orders found for the current filters.")
        return

    cust_counts = df_night.groupby("customer_id")["order_id"].count()
    n_buyers = int(len(cust_counts))
    n_repeat = int((cust_counts >= 2).sum())
    n_one_time = n_buyers - n_repeat
    rep_rate = n_repeat / n_buyers * 100
    avg_ord = float(cust_counts.mean())

    ba = bundle["exp"]["bonus_a_daytime_behaviour"]

    # Plain-English KPI row
    k = st.columns(5)
    with k[0]:
        kpi_card("Unique Night Customers", fmt_num(n_buyers), "Customers with 1+ midnight order.")
    with k[1]:
        kpi_card("Repeat Night Customers", fmt_num(n_repeat), "Came back for a 2nd+ midnight order.", badge="▲ Loyal core", badge_tone="pos")
    with k[2]:
        kpi_card(
            "Customers Who Ordered Again", fmt_pct(rep_rate, 1),
            "Of all night buyers, share with 2+ orders.",
            tech_label="Night Repeat Rate",
        )
    with k[3]:
        kpi_card("Avg Orders / Night Buyer", f"{avg_ord:.2f}", "Completed midnight orders per buyer.")
    with k[4]:
        kpi_card(
            "Day Orders by Night Buyers", f"{ba['night_users_avg_day_orders']:.2f}",
            f"vs {ba['non_night_users_avg_day_orders']:.2f} for non-night buyers (full launch).",
            tech_label="Observational",
        )

    st.info("**What does Repeat Rate mean?** Out of every 100 customers who tried midnight delivery at least once in this window, "
            f"**{rep_rate:.0f} came back** and ordered again at least once more.")

    # Row 1: New vs Repeat + Orders per customer distribution
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            chart_header("One-time buyers vs repeat customers", "How many night shoppers stuck around for a second order?")
            nr_df = pd.DataFrame({
                "Type": ["Repeat Buyers (2+ orders)", "One-Time Buyers (1 order)"],
                "Customers": [n_repeat, n_one_time],
                "Color": [TOKENS["positive"], "#CBD5E1"],
            })
            fig_nr = go.Figure(go.Bar(
                x=nr_df["Type"], y=nr_df["Customers"], marker_color=nr_df["Color"], width=0.52,
                text=[f"{fmt_num(v)} ({v / n_buyers * 100:.1f}%)" for v in nr_df["Customers"]],
                textposition="outside",
            ))
            fig_nr.update_yaxes(range=[0, max(nr_df["Customers"]) * 1.25], title="Unique Customers")
            st.plotly_chart(style_fig(fig_nr, 280, show_legend=False), width="stretch")
            takeaway_box(f"Nearly 9 in 10 midnight shoppers ({fmt_pct(rep_rate, 1)}) ordered again — strong evidence of genuine repeat habit.")

    with c2:
        with st.container(border=True):
            chart_header("How many midnight orders does each customer place?", "Distribution of completed night orders per unique buyer.")
            freq = cust_counts.value_counts().sort_index().reset_index()
            freq.columns = ["orders_placed", "customers"]
            fig_f = go.Figure(go.Bar(
                x=freq["orders_placed"], y=freq["customers"], marker_color=TOKENS["brand"],
                text=freq["customers"], textposition="outside",
            ))
            fig_f.update_xaxes(dtick=1, title="Midnight Orders Placed")
            fig_f.update_yaxes(range=[0, freq["customers"].max() * 1.22], title="Unique Customers")
            st.plotly_chart(style_fig(fig_f, 280, show_legend=False), width="stretch")
            takeaway_box(f"The typical midnight buyer placed <b>{int(cust_counts.median())} orders</b> (max {int(cust_counts.max())} orders in the selected window).")

    # Row 2: Repeat rate by City & Weekly Active Repeat Share
    section_heading("Retention Across Cities & Weeks", "Check whether repeat habits are broad-based or driven by one city.")
    r1, r2 = st.columns(2, gap="medium")
    with r1:
        with st.container(border=True):
            chart_header("Repeat rate by city", "Share of night buyers in each city who placed 2+ midnight orders.")
            city_rep = []
            for city, cg in df_night.groupby("city"):
                vc = cg.groupby("customer_id")["order_id"].count()
                city_rep.append({"city": city, "repeat_pct": (vc >= 2).mean() * 100, "buyers": len(vc)})
            cr_df = pd.DataFrame(city_rep).sort_values("repeat_pct", ascending=True)
            fig_cr = go.Figure(go.Bar(
                y=cr_df["city"], x=cr_df["repeat_pct"], orientation="h",
                marker_color=[CITY_COLORS.get(c, TOKENS["brand"]) for c in cr_df["city"]],
                text=[f"{v:.1f}% ({fmt_num(b)} buyers)" for v, b in zip(cr_df["repeat_pct"], cr_df["buyers"])],
                textposition="outside",
            ))
            fig_cr.update_xaxes(range=[0, 118], title="Night Repeat Rate (%)")
            st.plotly_chart(style_fig(fig_cr, 255, show_legend=False), width="stretch")
            takeaway_box("Repeat buying is consistently high across all four cities — not just a Bengaluru phenomenon.")

    with r2:
        with st.container(border=True):
            chart_header("Do night users order more during the day?", "Observational comparison across all 42,000 customers (W9–W16, NOT causal).")
            comp_ba = pd.DataFrame([
                {"Segment": "Night Buyers (1+ night order)", "Day Orders": ba["night_users_avg_day_orders"], "Day GMV": ba["night_users_avg_day_gmv_inr"], "Day Repeat": ba["night_users_day_repeat_rate_among_buyers_pct"]},
                {"Segment": "Non-Night Users (0 night orders)", "Day Orders": ba["non_night_users_avg_day_orders"], "Day GMV": ba["non_night_users_avg_day_gmv_inr"], "Day Repeat": ba["non_night_users_day_repeat_rate_among_buyers_pct"]},
            ])
            fig_ba = go.Figure(go.Bar(
                x=comp_ba["Segment"], y=comp_ba["Day Orders"],
                marker_color=[TOKENS["brand"], TOKENS["accent"]], width=0.45,
                text=[f"{v:.3f} ord/user" for v in comp_ba["Day Orders"]], textposition="outside",
            ))
            fig_ba.update_yaxes(range=[0, 4.5], title="Avg Daytime Orders per Customer")
            st.plotly_chart(style_fig(fig_ba, 255, show_legend=False), width="stretch")
            takeaway_box(
                f"Virtually identical! Night buyers placed <b>{ba['night_users_avg_day_orders']:.2f}</b> daytime orders vs "
                f"<b>{ba['non_night_users_avg_day_orders']:.2f}</b> for non-night users (p = {ba['day_orders_p_value']}). "
                f"No daytime 'halo effect' is observed."
            )

    # Cohort retention heatmap (full post-launch cohorts)
    section_heading("Cohort Retention Over Time", "Track what percentage of customers from each launch week returned to order in later weeks.")
    with st.container(border=True):
        chart_header(
            "First-night-order cohort retention (%)",
            "Each row is customers whose very first midnight order happened in that week. Darker teal = more returned.",
        )
        coh_df = pd.DataFrame(bundle["exp"]["first_night_cohort_retention"])
        z_cols = [f"W+{i}" for i in range(8)]
        z_vals = coh_df[z_cols].to_numpy(dtype=float)
        text_mat = np.where(
            np.isnan(z_vals),
            "",
            np.char.add(np.round(np.nan_to_num(z_vals, nan=0.0), 0).astype(int).astype(str), "%"),
        )
        fig_coh = go.Figure(data=go.Heatmap(
            z=z_vals, x=[f"Week +{i}" for i in range(8)], y=coh_df["cohort_week"],
            colorscale=[[0.0, "#F2F4F8"], [0.35, "#BFE9E7"], [0.7, "#16A6A1"], [1.0, "#635BFF"]],
            zmin=0, zmax=100,
            text=text_mat, texttemplate="%{text}",
            hovertemplate="<b>%{y}</b><br>%{x}: %{z:.1f}% active<extra></extra>",
            hoverongaps=False,
        ))
        fig_coh.update_yaxes(autorange="reversed")
        st.plotly_chart(style_fig(fig_coh, 310, show_legend=False), width="stretch")
        takeaway_box("Roughly one in three early adopters (30–34%) stayed active every single subsequent week through Week 8 — showing genuine habitual retention among core users.")
