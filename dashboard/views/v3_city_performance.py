"""Page 3 — City Performance: 'Where is Night Owl performing best?'"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import chart_header, empty_state, page_header, section_heading, takeaway_box
from dashboard.data_service import (
    compute_overhead_for_slice,
    date_range_label,
    filter_orders,
    get_filter_state,
    load_bundle,
    summarize_orders,
)
from dashboard.design_system import CITY_COLORS, TOKENS, fmt_inr, fmt_inr_compact, fmt_num, fmt_pct, render_html_table, style_fig


def render() -> None:
    bundle = load_bundle()
    filters = get_filter_state()
    df_all = filter_orders(bundle, filters, only_night=True, ignore_bands=True)

    page_header(
        kicker="Regional Analysis",
        title="Where is Night Owl performing best?",
        subtitle="Compare midnight demand, delivery speed, refunds, and profitability across all four launch cities.",
        meta=f"Midnight orders (12 AM–4 AM) · {date_range_label(filters)}",
    )

    if df_all.empty:
        empty_state("No midnight orders match the selected city, date, or experiment filters.")
        return

    city_stats = []
    for city in sorted(df_all["city"].unique()):
        cdf = df_all[df_all["city"] == city]
        oh, fsn_c = compute_overhead_for_slice(cdf, bundle, filters, city_override=[city], ignore_bands=True, include_night=True)
        cs = summarize_orders(cdf, oh)
        n_sn = max(1, len(fsn_c))
        city_stats.append({
            "city": city,
            **cs,
            "store_nights": len(fsn_c),
            "orders_per_sn": cs["orders"] / n_sn,
            "overhead_per_order": oh / cs["orders"] if cs["orders"] else 0.0,
        })
    cs_df = pd.DataFrame(city_stats).sort_values("cm_per_order", ascending=False)

    # 4 City Comparison Cards
    cols = st.columns(len(cs_df))
    for col, (_, r) in zip(cols, cs_df.iterrows()):
        tone = "pos" if r["cm_per_order"] >= 0 else ("warn" if r["cm_per_order"] >= -20 else "neg")
        b_txt = "▲ Profitable" if tone == "pos" else ("● Near break-even" if tone == "warn" else "▼ Heavy loss")
        b_cls = f"zp-badge-{tone}"
        with col:
            with st.container(border=True):
                st.markdown(
                    f"<div class='zp-city-summary' style='display:flex;justify-content:space-between;align-items:center;'>"
                    f"<span style='font-size:1.05rem;font-weight:700;color:#172033;'>{r['city']}</span>"
                    f"<span class='zp-badge {b_cls}' style='margin:0;'>{b_txt}</span></div>"
                    f"<div style='font-size:1.5rem;font-weight:700;color:{TOKENS['text']};margin:0.45rem 0 0.1rem 0;'>{fmt_inr(r['cm_per_order'])}</div>"
                    f"<div style='font-size:0.74rem;color:#687386;margin-bottom:0.55rem;'>Money left / night order · Total {fmt_inr_compact(r['cm'])}</div>",
                    unsafe_allow_html=True,
                )
                mini = [
                    ("Night Orders", fmt_num(r["orders"])),
                    ("Orders / Store-Night", f"{r['orders_per_sn']:.1f}"),
                    ("Net GMV", fmt_inr_compact(r["net_gmv"])),
                    ("Repeat Rate", fmt_pct(r["night_repeat_rate_pct"], 1)),
                    ("On-Time Rate", fmt_pct(r["on_time_pct"], 1)),
                    ("Refund Rate", fmt_pct(r["refund_rate_pct"], 2)),
                ]
                for k, v in mini:
                    st.markdown(
                        f"<div style='display:flex;justify-content:space-between;font-size:0.79rem;padding:3px 0;border-top:1px solid #F0F2F6;'>"
                        f"<span style='color:#687386;'>{k}</span><span style='font-weight:600;color:#172033;'>{v}</span></div>",
                        unsafe_allow_html=True,
                    )

    section_heading("City Comparisons", "Demand density drives profitability because store-night rent & staffing are fixed.")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            chart_header("Which city loses least (or earns most) per delivery?", "Ranked horizontal comparison of night contribution margin per order.")
            p = cs_df.sort_values("cm_per_order", ascending=True)
            fig = go.Figure(go.Bar(
                y=p["city"], x=p["cm_per_order"], orientation="h",
                marker_color=[TOKENS["positive"] if v >= 0 else (TOKENS["warning"] if v >= -20 else TOKENS["negative"]) for v in p["cm_per_order"]],
                text=[fmt_inr(v) for v in p["cm_per_order"]], textposition="outside",
            ))
            fig.add_vline(x=0, line_color=TOKENS["text"], line_width=1)
            fig.update_xaxes(range=[min(p["cm_per_order"].min() * 1.32, -8), max(p["cm_per_order"].max() * 1.25, 10)], title="Money Left per Night Order (₹)")
            st.plotly_chart(style_fig(fig, 260, show_legend=False), width="stretch")
            takeaway_box(
                f"<b>{p.iloc[0]['city']}</b> is the most unprofitable city at {fmt_inr(p.iloc[0]['cm_per_order'])}/order "
                f"because fixed store overhead is spread across fewer deliveries."
            )

    with c2:
        with st.container(border=True):
            chart_header("How busy are midnight stores in each city?", "Total night orders vs orders per store-night.")
            p = cs_df.sort_values("orders_per_sn", ascending=True)
            fig_v = go.Figure(go.Bar(
                y=p["city"], x=p["orders_per_sn"], orientation="h",
                marker_color=[CITY_COLORS.get(c, TOKENS["brand"]) for c in p["city"]],
                text=[f"{v:.1f} ord/sn ({fmt_num(t)} total)" for v, t in zip(p["orders_per_sn"], p["orders"])],
                textposition="outside",
            ))
            fig_v.add_vline(x=38.9, line_dash="dot", line_color=TOKENS["positive"], annotation_text="₹25-fee BE (38.9)", annotation_position="top")
            fig_v.add_vline(x=50.1, line_dash="dash", line_color=TOKENS["negative"], annotation_text="Mix BE (50.1)", annotation_position="bottom right")
            fig_v.update_xaxes(range=[0, max(p["orders_per_sn"].max() * 1.48, 56)], title="Average Orders per Store-Night")
            st.plotly_chart(style_fig(fig_v, 260, show_legend=False), width="stretch")
            takeaway_box("Bengaluru & Mumbai generate nearly 2× the nightly orders per store of Gurugram & Hyderabad.")

    # Heatmap & Reliability
    h1, h2 = st.columns(2, gap="medium")
    with h1:
        with st.container(border=True):
            chart_header("City × Hour Night Profitability Heatmap", "Money left per order (₹) across each midnight hour.")
            hm = df_all.pivot_table(index="city", columns="order_hour", values="contribution_margin", aggfunc="mean")
            hm.columns = [f"{int(c):02d}:00" for c in hm.columns]
            fig_hm = px.imshow(
                hm, text_auto=".1f", aspect="auto",
                color_continuous_scale=[[0.0, TOKENS["negative"]], [0.55, "#FDE8C8"], [1.0, TOKENS["accent"]]],
                labels={"color": "CM / Ord (₹)"},
            )
            st.plotly_chart(style_fig(fig_hm, 260, show_legend=False), width="stretch")
            takeaway_box("Losses are driven by city density, not a single bad hour — every city performs consistently from 00:00 to 03:59 IST.")

    with h2:
        with st.container(border=True):
            chart_header("Delivery reliability & refund rate by city", "On-time % (higher is better) and refund % (lower is better).")
            fig_rr = go.Figure()
            fig_rr.add_bar(name="On-Time %", x=cs_df["city"], y=cs_df["on_time_pct"], marker_color=TOKENS["accent"], text=[fmt_pct(v, 1) for v in cs_df["on_time_pct"]], textposition="outside")
            fig_rr.update_yaxes(range=[0, 105], title="On-Time Delivery (%)")
            st.plotly_chart(style_fig(fig_rr, 260), width="stretch")
            takeaway_box("Delivery reliability is evenly balanced across all four cities (~80% within the 15-minute night promise).")

    # Interactive City Drill-Down
    section_heading("City Deep Dive", "Inspect trends, best & worst hours, and store-level economics for any city.")
    sel_city = st.selectbox("Choose a city to inspect:", cs_df["city"].tolist(), key="city_dd_select")
    crow = cs_df[cs_df["city"] == sel_city].iloc[0]
    cdf = df_all[df_all["city"] == sel_city]

    # Dynamic city narrative (purely data-derived)
    best_oh_ratio = crow["overhead_per_order"]
    status_word = "making money" if crow["cm_per_order"] >= 0 else ("close to breaking even" if crow["cm_per_order"] >= -20 else "operating at a substantial loss")
    st.markdown(
        f"<div class='zp-hero {'zp-hero-pos' if crow['cm_per_order'] >= 0 else ('zp-hero-warn' if crow['cm_per_order'] >= -20 else 'zp-hero-neg')}'>"
        f"<div class='zp-hero-title'>What's happening in {sel_city}?</div>"
        f"<p class='zp-hero-body'>{sel_city} is currently <b>{status_word}</b> at <b>{fmt_inr(crow['cm_per_order'])}/night order</b> "
        f"(total {fmt_inr_compact(crow['cm'])} across {fmt_num(crow['orders'])} orders). "
        f"Each store averages <b>{crow['orders_per_sn']:.1f} orders/night</b>, so fixed store overhead adds "
        f"<b>{fmt_inr(best_oh_ratio)}/order</b>. Repeat rate stands at <b>{fmt_pct(crow['night_repeat_rate_pct'], 1)}</b>.</p></div>",
        unsafe_allow_html=True,
    )

    d1, d2 = st.columns(2, gap="medium")
    with d1:
        with st.container(border=True):
            chart_header(f"{sel_city}: Weekly night demand", "Completed midnight deliveries week by week.")
            wk_c = cdf.groupby("week_num", as_index=False)["order_id"].count()
            wk_c["wk"] = wk_c["week_num"].apply(lambda w: f"W{int(w)}")
            fig_wk = px.line(wk_c, x="wk", y="order_id", markers=True, color_discrete_sequence=[CITY_COLORS.get(sel_city, TOKENS["brand"])], labels={"order_id": "Night Orders", "wk": "Week"})
            fig_wk.update_traces(line=dict(width=2.5))
            fig_wk.update_yaxes(rangemode="tozero")
            st.plotly_chart(style_fig(fig_wk, 250, show_legend=False), width="stretch")

    with d2:
        with st.container(border=True):
            chart_header(f"{sel_city}: Store-by-store night breakdown", "Fixed overhead is ₹2,300 per enabled store per night.")
            st_rows = []
            for sid, sg in cdf.groupby("store_id"):
                oh_s = float(bundle["fact_store_nights"].loc[(bundle["fact_store_nights"]["store_id"] == sid) & (bundle["fact_store_nights"]["order_date_only"].isin(cdf["order_date_only"].unique())), "store_night_cost"].sum())
                cm_pre = float(sg["contribution_margin_pre_store"].sum())
                cm_s = cm_pre - oh_s
                st_rows.append({
                    "Store": sid,
                    "Orders": fmt_num(len(sg)),
                    "Overhead": fmt_inr(oh_s, 0),
                    "Money Left": fmt_inr(cm_s, 0),
                    "CM / Ord": fmt_inr(cm_s / len(sg), 2),
                })
            render_html_table(pd.DataFrame(st_rows), right_align={"Orders", "Overhead", "Money Left", "CM / Ord"})
