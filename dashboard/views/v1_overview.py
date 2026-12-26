"""Page 1 — Executive Overview: 'Is Night Owl making money?'"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import (
    chart_header,
    empty_state,
    glossary_strip,
    hero_banner,
    insight_card,
    kpi_card,
    page_header,
    section_heading,
    takeaway_box,
)
from dashboard.data_service import (
    compute_overhead_for_slice,
    date_range_label,
    filter_orders,
    get_filter_state,
    load_bundle,
    summarize_orders,
)
from dashboard.design_system import CITY_COLORS, TOKENS, fmt_inr, fmt_inr_compact, fmt_num, fmt_pct, style_fig


def render() -> None:
    bundle = load_bundle()
    filters = get_filter_state()
    df = filter_orders(bundle, filters)

    page_header(
        kicker="Executive Overview",
        title="Is Night Owl making money?",
        subtitle="Your business performance at a glance, comparing midnight deliveries (12 AM – 4 AM) with daytime operations.",
        meta=f"Data window: {date_range_label(filters)} · {len(filters['cities'])} cities",
    )

    if df.empty:
        empty_state()
        return

    include_night = "Night" in filters["order_types"]
    oh_total, fsn_sub = compute_overhead_for_slice(df, bundle, filters, include_night=include_night)
    s_all = summarize_orders(df, oh_total)

    # Separate Night & Day slices for dynamic hero & comparison
    n_df = df[df["is_night"]]
    d_df = df[~df["is_night"]]
    s_night = summarize_orders(n_df, oh_total if len(n_df) else 0.0)
    s_day = summarize_orders(d_df, 0.0)

    # Dynamic city profitability summary (based purely on filtered actuals)
    city_rows = []
    for city in sorted(df["city"].unique()):
        cdf = df[df["city"] == city]
        coh, _ = compute_overhead_for_slice(cdf, bundle, filters, city_override=[city], include_night=include_night)
        cs = summarize_orders(cdf, coh)
        cn_df = cdf[cdf["is_night"]]
        cns = summarize_orders(cn_df, coh if len(cn_df) else 0.0)
        city_rows.append({
            "city": city,
            "orders": cs["orders"],
            "night_orders": cns["orders"],
            "total_cm": cs["cm"],
            "night_cm": cns["cm"],
            "night_cm_per_order": cns["cm_per_order"],
            "cm_per_order": cs["cm_per_order"],
            "net_gmv": cs["net_gmv"],
        })
    city_df = pd.DataFrame(city_rows)

    # Dynamic hero verdict (never hardcoded)
    if s_night["orders"] == 0:
        hero_banner(
            "warn",
            "● Daytime Selection Only",
            "No midnight orders are included in your current filter.",
            f"Showing {fmt_num(s_day['orders'])} daytime deliveries generating {fmt_inr_compact(s_day['cm'])} "
            f"({fmt_inr(s_day['cm_per_order'])} left per order). Select 'Night' in the sidebar to evaluate midnight profitability.",
        )
    else:
        n_prof_cities = int((city_df["night_cm"] > 0).sum())
        n_total_cities = int(len(city_df))
        if s_night["cm"] > 0 and n_prof_cities == n_total_cities:
            hero_banner(
                "pos",
                "▲ Profitable",
                f"Night Owl is making money: +{fmt_inr_compact(s_night['cm'])} net left over",
                f"Across {fmt_num(s_night['orders'])} midnight deliveries, Zippto keeps {fmt_inr(s_night['cm_per_order'])} per order "
                f"after rider payouts, packaging, and store-night costs.",
            )
        elif n_prof_cities > 0:
            hero_banner(
                "warn",
                "● Mixed Profitability",
                f"Night delivery is profitable in {n_prof_cities} of {n_total_cities} selected cities",
                f"Combined midnight deliveries result in {fmt_inr_compact(s_night['cm'])} ({fmt_inr(s_night['cm_per_order'])} per order) "
                f"versus {fmt_inr(s_day['cm_per_order'])} per daytime order.",
            )
        else:
            worst_c = city_df.sort_values("night_cm_per_order").iloc[0]
            best_c = city_df.sort_values("night_cm_per_order", ascending=False).iloc[0]
            hero_banner(
                "neg",
                "▼ Operating at a Loss",
                f"Night delivery is currently losing {fmt_inr_compact(abs(s_night['cm']))} ({fmt_inr(s_night['cm_per_order'])} per order)",
                f"Every midnight delivery earns {fmt_inr(s_night['cm_pre_store'] / s_night['orders'])} before fixed store costs, "
                f"but keeping stores open overnight costs {fmt_inr(s_night['overhead'] / s_night['orders'])} per order. "
                f"<b>{best_c['city']}</b> is closest to break-even ({fmt_inr(best_c['night_cm_per_order'])}/order), "
                f"while <b>{worst_c['city']}</b> loses the most ({fmt_inr(worst_c['night_cm_per_order'])}/order). "
                f"Daytime stays strongly positive at {fmt_inr(s_day['cm_per_order'])}/order.",
            )

    # Primary 6 KPI Cards (2 clean rows of 3 for generous breathing room)
    r1 = st.columns(3)
    with r1[0]:
        kpi_card(
            "Delivered Orders",
            fmt_num(s_all["orders"]),
            f"{fmt_num(s_all['night_orders'])} night · {fmt_num(s_all['day_orders'])} day",
            tech_label="Orders",
            badge="● Clean & verified",
            badge_tone="brand",
        )
    with r1[1]:
        kpi_card(
            "Goods Value After Refunds",
            fmt_inr_compact(s_all["net_gmv"]),
            f"Before refunds: {fmt_inr_compact(s_all['gross_gmv'])} · Refunded: {fmt_inr_compact(s_all['refunds'])}",
            tech_label="Net GMV",
        )
    with r1[2]:
        cm_tone = "pos" if s_all["cm"] >= 0 else "neg"
        kpi_card(
            "Money Left (Total)",
            fmt_inr_compact(s_all["cm"]),
            "After goods cost, delivery payouts, packaging & night store costs.",
            tech_label="Contribution Margin",
            badge="▲ Positive" if s_all["cm"] >= 0 else "▼ Negative",
            badge_tone=cm_tone,
        )

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
    r2 = st.columns(3)
    with r2[0]:
        cpo_tone = "pos" if s_all["cm_per_order"] >= 0 else "neg"
        kpi_card(
            "Money Left per Delivery",
            fmt_inr(s_all["cm_per_order"]),
            "Average cash kept per completed order after included costs.",
            tech_label="CM / Order",
            badge="▲ Profitable" if s_all["cm_per_order"] >= 0 else "▼ Loss per order",
            badge_tone=cpo_tone,
        )
    with r2[1]:
        kpi_card(
            "Share of Midnight Orders",
            fmt_pct(s_all["night_share_pct"], 2),
            "Orders placed between 12:00 AM and 3:59 AM IST.",
            tech_label="Night Order Share",
            badge="● 12 AM – 4 AM IST",
            badge_tone="brand",
        )
    with r2[2]:
        rep_str = fmt_pct(s_all["night_repeat_rate_pct"], 1) if s_all["night_orders"] > 0 else "—"
        kpi_card(
            "Night Customers Who Ordered Again",
            rep_str,
            f"{fmt_num(s_all['night_repeaters'])} of {fmt_num(s_all['night_customers'])} night buyers ordered 2+ times."
            if s_all["night_orders"] > 0 else "Select 'Night' orders to view night repeat behaviour.",
            tech_label="Night Repeat Rate",
            badge="▲ Strong habit" if s_all["night_repeat_rate_pct"] >= 50 else "● Watch",
            badge_tone="pos" if s_all["night_repeat_rate_pct"] >= 50 else "neutral",
        )

    # Main visual row 1: Night vs Day comparison & Business trend
    section_heading("At-a-Glance Performance", "Compare midnight against daytime and spot how demand moves over time.")
    c_left, c_right = st.columns(2, gap="medium")

    with c_left:
        with st.container(border=True):
            chart_header(
                "How does Night compare with Day?",
                "Side-by-side comparison of order value, speed, refunds, and profit per delivery.",
            )
            if s_night["orders"] > 0 and s_day["orders"] > 0:
                comp_rows = [
                    ("Avg order value (₹)", s_day["aov"], s_night["aov"], fmt_inr(s_day["aov"], 0), fmt_inr(s_night["aov"], 0)),
                    ("Money left / order (₹)", s_day["cm_per_order"], s_night["cm_per_order"], fmt_inr(s_day["cm_per_order"], 2), fmt_inr(s_night["cm_per_order"], 2)),
                    ("Delivered on time (%)", s_day["on_time_pct"], s_night["on_time_pct"], fmt_pct(s_day["on_time_pct"], 1), fmt_pct(s_night["on_time_pct"], 1)),
                    ("Value refunded (%)", s_day["refund_rate_pct"], s_night["refund_rate_pct"], fmt_pct(s_day["refund_rate_pct"], 2), fmt_pct(s_night["refund_rate_pct"], 2)),
                ]
                # Normalized index bar (or clean readable mini-table + paired CM/AOV bars)
                fig_nd = go.Figure()
                labels = ["Avg Order Value (₹)", "Money Left / Order (₹)", "On-Time Rate (%)", "Refund Rate ×10"]
                d_vals = [s_day["aov"], s_day["cm_per_order"], s_day["on_time_pct"], s_day["refund_rate_pct"] * 10]
                n_vals = [s_night["aov"], s_night["cm_per_order"], s_night["on_time_pct"], s_night["refund_rate_pct"] * 10]
                fig_nd.add_bar(
                    name="Day (4 AM–12 AM)", y=labels, x=[s_day["aov"], s_day["cm_per_order"], s_day["on_time_pct"], s_day["refund_rate_pct"] * 10],
                    orientation="h", marker_color=TOKENS["day"],
                    text=[fmt_inr(s_day["aov"], 0), fmt_inr(s_day["cm_per_order"], 1), fmt_pct(s_day["on_time_pct"], 1), fmt_pct(s_day["refund_rate_pct"], 2)],
                    textposition="outside",
                    hovertemplate="%{y}<br>Day: %{text}<extra></extra>",
                )
                fig_nd.add_bar(
                    name="Night (12 AM–4 AM)", y=labels, x=n_vals,
                    orientation="h", marker_color=TOKENS["night"],
                    text=[fmt_inr(s_night["aov"], 0), fmt_inr(s_night["cm_per_order"], 1), fmt_pct(s_night["on_time_pct"], 1), fmt_pct(s_night["refund_rate_pct"], 2)],
                    textposition="outside",
                    hovertemplate="%{y}<br>Night: %{text}<extra></extra>",
                )
                fig_nd.update_layout(barmode="group", yaxis=dict(autorange="reversed"))
                fig_nd.update_xaxes(showticklabels=False, range=[-85, max(d_vals + n_vals) * 1.28])
                st.plotly_chart(style_fig(fig_nd, 275), width="stretch")
                takeaway_box(
                    f"Midnight baskets are {fmt_inr(abs(s_day['aov'] - s_night['aov']), 0)} smaller than daytime, "
                    f"refunds are higher ({fmt_pct(s_night['refund_rate_pct'], 2)} vs {fmt_pct(s_day['refund_rate_pct'], 2)}), "
                    f"and profit per order is {fmt_inr(s_night['cm_per_order'])} vs {fmt_inr(s_day['cm_per_order'])}. "
                    f"Note: refund bar is scaled ×10 for visual legibility; labels show exact values."
                )
            else:
                st.info("Include both Night and Day in the sidebar filter to view the side-by-side comparison.")

    with c_right:
        with st.container(border=True):
            hc1, hc2 = st.columns([3, 1.3], vertical_alignment="center")
            with hc1:
                chart_header(
                    "How are orders changing over time?",
                    "Switch between weekly totals and daily activity across your selected window.",
                )
            with hc2:
                gran = st.radio("View", ["Weekly", "Daily"], horizontal=True, label_visibility="collapsed", key="ov_gran")

            time_col = "week_num" if gran == "Weekly" else "order_date_only"
            tdf = (
                df.groupby([time_col, "order_type"], as_index=False)["order_id"]
                .count()
                .rename(columns={"order_id": "orders"})
            )
            if gran == "Weekly":
                tdf["x_label"] = tdf["week_num"].apply(lambda w: f"W{int(w)}")
                order_cats = [f"W{int(w)}" for w in sorted(tdf["week_num"].unique())]
                x_arg = "x_label"
            else:
                order_cats = None
                x_arg = "order_date_only"

            fig_t = px.line(
                tdf, x=x_arg, y="orders", color="order_type",
                color_discrete_map={"Night": TOKENS["night"], "Day": TOKENS["day"]},
                markers=(gran == "Weekly"),
                category_orders={"x_label": order_cats} if order_cats else None,
                labels={"orders": "Delivered Orders", "x_label": "Week", "order_date_only": "Date (IST)", "order_type": ""},
            )
            fig_t.update_traces(line=dict(width=2.5))
            fig_t.update_yaxes(rangemode="tozero")
            st.plotly_chart(style_fig(fig_t, 275), width="stretch")

            if s_night["orders"] > 0 and gran == "Weekly":
                nw = df[df["is_night"]].groupby("week_num")["order_id"].count().sort_index()
                if len(nw) >= 2:
                    chg = (nw.iloc[-1] - nw.iloc[0]) / nw.iloc[0] * 100
                    takeaway_box(
                        f"Night orders moved from {fmt_num(nw.iloc[0])} in W{int(nw.index[0])} to {fmt_num(nw.iloc[-1])} in W{int(nw.index[-1])} "
                        f"({fmt_pct(chg, 1, signed=True)}). Day orders stayed steady across the same period."
                    )
                else:
                    takeaway_box(f"{fmt_num(s_night['orders'])} midnight deliveries recorded in the selected week.")
            else:
                takeaway_box(f"Showing {fmt_num(s_all['orders'])} total completed deliveries across {gran.lower()} intervals.")

    # Main visual row 2: City CM ranking & Health Summary
    c_city, c_ins = st.columns(2, gap="medium")
    with c_city:
        with st.container(border=True):
            metric_col = "night_cm_per_order" if s_night["orders"] > 0 else "cm_per_order"
            chart_header(
                "Which cities perform best at night?" if s_night["orders"] > 0 else "Which cities perform best?",
                "Average money left per delivery after included costs (sorted best to worst).",
            )
            c_plot = city_df.sort_values(metric_col, ascending=True)
            bar_colors = [TOKENS["positive"] if v >= 0 else (TOKENS["warning"] if v >= -20 else TOKENS["negative"]) for v in c_plot[metric_col]]
            fig_c = go.Figure(go.Bar(
                y=c_plot["city"], x=c_plot[metric_col], orientation="h",
                marker_color=bar_colors,
                text=[fmt_inr(v, 2) for v in c_plot[metric_col]],
                textposition="outside",
                hovertemplate="<b>%{y}</b><br>Money left / order: %{text}<extra></extra>",
            ))
            xmin = min(c_plot[metric_col].min() * 1.32, -8) if c_plot[metric_col].min() < 0 else 0
            xmax = max(c_plot[metric_col].max() * 1.25, 10)
            fig_c.update_xaxes(range=[xmin, xmax], title="Money Left per Delivery (₹)")
            fig_c.add_vline(x=0, line_color=TOKENS["text"], line_width=1)
            st.plotly_chart(style_fig(fig_c, 250, show_legend=False), width="stretch")
            top_c = c_plot.iloc[-1]
            bot_c = c_plot.iloc[0]
            takeaway_box(
                f"<b>{top_c['city']}</b> leads at {fmt_inr(top_c[metric_col])}/order, while "
                f"<b>{bot_c['city']}</b> trails at {fmt_inr(bot_c[metric_col])}/order."
            )

    with c_ins:
        section_heading("Business Health Summary", "Three key signals pulled directly from your current view.")
        exp_out = {r["key"]: r for r in bundle["exp"]["outcomes"]}
        w1 = bundle["exp"]["weekly_novelty"][0]
        w8 = bundle["exp"]["weekly_novelty"][-1]

        insight_card(
            "▲ What is working",
            "pos",
            "Customers genuinely come back at night",
            f"<b>{fmt_pct(s_all['night_repeat_rate_pct'], 1)}</b> of night buyers placed 2+ orders "
            f"({fmt_num(s_all['night_repeaters'])} repeat buyers). On-time delivery at night is strong at "
            f"<b>{fmt_pct(s_night['on_time_pct'], 1)}</b> (15-min promise)."
            if s_night["orders"] > 0 else f"Daytime orders earn a healthy <b>{fmt_inr(s_day['cm_per_order'])}</b> per delivery.",
        )
        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        insight_card(
            "▼ What needs attention",
            "neg",
            "Low-volume stores absorb heavy fixed costs",
            f"Keeping 16 stores open overnight costs <b>{fmt_inr_compact(oh_total)}</b> in your selected window "
            f"(₹2,300/store-night). Cities with ~23 orders/store-night lose 5× more per order than Bengaluru (45/night).",
        )
        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        insight_card(
            "● What to investigate next",
            "warn",
            "Free delivery boost disappeared by Week 8",
            f"Across all 42,000 experiment users, free delivery lifted orders by <b>+{w1['freq_lift_pct']:.1f}%</b> in Week 1, "
            f"then faded to <b>{w8['freq_lift_pct']:+.2f}%</b> by Week 8 while lowering profit by <b>{fmt_inr(abs(exp_out['total_cm_per_user']['abs_diff']))}/user</b>.",
        )

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
    glossary_strip()
