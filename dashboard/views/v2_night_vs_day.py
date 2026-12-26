"""Page 2 — Night vs Day: 'What changes after midnight?'"""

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
from dashboard.design_system import TOKENS, fmt_inr, fmt_inr_compact, fmt_num, fmt_pct, style_fig


def _segment_panel(title: str, tag: str, tone: str, s: dict, rider_note: str) -> None:
    accent = TOKENS["night"] if tone == "brand" else TOKENS["accent"]
    badge_cls = "zp-badge-brand" if tone == "brand" else "zp-badge-neutral"
    with st.container(border=True):
        st.markdown(
            f"<span class='zp-badge {badge_cls}'>{tag}</span>"
            f"<div class='zp-segment-heading' style='font-size:1.1rem;font-weight:700;color:#172033;margin-bottom:0.6rem;'>{title}</div>",
            unsafe_allow_html=True,
        )
        rows = [
            ("Delivered Orders", fmt_num(s["orders"])),
            ("Average Order Value (GMV)", fmt_inr(s["aov"])),
            ("Refund Rate (% of GMV)", fmt_pct(s["refund_rate_pct"], 2)),
            ("Delivered On Time", fmt_pct(s["on_time_pct"], 2)),
            ("Avg Delivery Time / Promise", f"{s['avg_delivered_min']:.1f}m / {s['avg_promised_min']:.0f}m"),
            ("Rider Cost / Order", rider_note),
            ("Money Left / Order (CM)", fmt_inr(s["cm_per_order"])),
        ]
        html = "".join(
            f"<div style='display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid #F0F2F6;font-size:0.86rem;'>"
            f"<span style='color:#687386;'>{k}</span>"
            f"<span style='font-weight:700;color:{(TOKENS['negative'] if (k.startswith('Money Left') and s['cm_per_order'] < 0) else (TOKENS['positive'] if k.startswith('Money Left') else '#172033'))};'>{v}</span>"
            f"</div>"
            for k, v in rows
        )
        st.markdown(f"<div style='border-top:2px solid {accent};padding-top:4px;'>{html}</div>", unsafe_allow_html=True)


def render() -> None:
    bundle = load_bundle()
    filters = get_filter_state()
    # Always load both Night and Day on this comparison page while respecting date/city/exp/band filters
    df = filter_orders(bundle, filters, ignore_types=True, ignore_bands=True)

    page_header(
        kicker="Time Comparison",
        title="Night vs Day: What changes after midnight?",
        subtitle="Compare customer demand, basket size, delivery speed, refunds, and profitability between 12 AM–4 AM and the rest of the day.",
        meta=f"Night = 00:00–03:59 IST · {date_range_label(filters)}",
    )

    if df.empty:
        empty_state()
        return

    oh_night, _ = compute_overhead_for_slice(df[df["is_night"]], bundle, filters, ignore_bands=True, include_night=True)
    s_day = summarize_orders(df[~df["is_night"]], 0.0)
    s_night = summarize_orders(df[df["is_night"]], oh_night)

    # Side-by-side Daytime vs Nighttime summary panels
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        _segment_panel("Daytime Operations", "● 04:00 AM – 11:59 PM IST", "neutral", s_day, "₹34 – ₹42 / order")
    with c2:
        _segment_panel("Nighttime Operations (Night Owl)", "● 12:00 AM – 03:59 AM IST", "brand", s_night, "₹58 / order")

    section_heading("Hourly Breakdown (24-Hour IST Clock)", "See when customers order most — and which exact hours actually make money.")

    hr = (
        df.groupby(["order_hour", "order_type"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            cm=("contribution_margin", "sum"),
            on_time_pct=("is_on_time", lambda s: s.mean() * 100),
            refund_amt=("refund_amount", "sum"),
        )
        .sort_values("order_hour")
    )
    hr["cm_per_order"] = hr["cm"] / hr["orders"]
    hr["refund_rate_pct"] = hr["refund_amt"] / hr["gmv"] * 100
    hr["hour_lbl"] = hr["order_hour"].apply(lambda h: f"{int(h):02d}:00")

    ch1, ch2 = st.columns(2, gap="medium")
    with ch1:
        with st.container(border=True):
            chart_header(
                "Which hours bring in the most order value?",
                "Total grocery value ordered (GMV in ₹ Lakh) by hour of day (IST).",
            )
            fig_gmv = go.Figure()
            for otype, col in [("Night", TOKENS["night"]), ("Day", TOKENS["day"])]:
                sub = hr[hr["order_type"] == otype]
                fig_gmv.add_bar(
                    name=otype, x=sub["order_hour"], y=sub["gmv"] / 1e5,
                    marker_color=col,
                    hovertemplate="<b>%{x:02d}:00 IST</b><br>GMV: ₹%{y:.2f} L<extra></extra>",
                )
            fig_gmv.update_xaxes(dtick=2, title="Hour of Day (IST)")
            fig_gmv.update_yaxes(title="Gross GMV (₹ Lakh)")
            st.plotly_chart(style_fig(fig_gmv, 300), width="stretch")
            peak_hr = hr.loc[hr["gmv"].idxmax()]
            takeaway_box(
                f"Peak sales occur at <b>{int(peak_hr['order_hour']):02d}:00 IST</b> ({fmt_inr_compact(peak_hr['gmv'])}). "
                f"Note that 04:00–05:59 IST has no orders in this dataset; midnight demand concentrates heavily in 00:00–01:59 IST."
            )

    with ch2:
        with st.container(border=True):
            chart_header(
                "Which hours actually make money?",
                "Average money left per delivery (CM in ₹) after rider, packaging & night overhead.",
            )
            fig_cm = go.Figure()
            for otype, col in [("Night", TOKENS["negative"]), ("Day", TOKENS["positive"])]:
                sub = hr[hr["order_type"] == otype]
                fig_cm.add_bar(
                    name="Night (Loss)" if otype == "Night" else "Day (Profit)",
                    x=sub["order_hour"], y=sub["cm_per_order"],
                    marker_color=col,
                    hovertemplate="<b>%{x:02d}:00 IST</b><br>Money left / order: ₹%{y:.2f}<extra></extra>",
                )
            fig_cm.add_hline(y=0, line_color=TOKENS["text"], line_width=1)
            fig_cm.update_xaxes(dtick=2, title="Hour of Day (IST)")
            fig_cm.update_yaxes(title="Money Left per Order (₹)")
            st.plotly_chart(style_fig(fig_cm, 300), width="stretch")
            n_hr = hr[hr["order_type"] == "Night"]
            if not n_hr.empty:
                worst_h = n_hr.loc[n_hr["cm_per_order"].idxmin()]
                takeaway_box(
                    f"Every single midnight hour (00:00–03:59) loses money — worst is <b>{int(worst_h['order_hour']):02d}:00 IST</b> "
                    f"at {fmt_inr(worst_h['cm_per_order'])}/order. Every daytime hour earns strong positive margin."
                )

    section_heading("Service Quality & Refunds", "Are late deliveries or missing items worse after midnight?")
    q1, q2 = st.columns(2, gap="medium")
    with q1:
        with st.container(border=True):
            chart_header(
                "Are deliveries arriving on time?",
                "Share of orders delivered within the promised time window.",
            )
            ot_df = pd.DataFrame([
                {"Segment": "Day (10-min promise)", "Rate": s_day["on_time_pct"], "Color": TOKENS["day"]},
                {"Segment": "Night (15-min promise)", "Rate": s_night["on_time_pct"], "Color": TOKENS["night"]},
            ])
            fig_ot = go.Figure(go.Bar(
                x=ot_df["Segment"], y=ot_df["Rate"], marker_color=ot_df["Color"], width=0.48,
                text=[fmt_pct(v, 1) for v in ot_df["Rate"]], textposition="outside",
            ))
            fig_ot.update_yaxes(range=[0, 105], title="On-Time Delivery (%)")
            st.plotly_chart(style_fig(fig_ot, 260, show_legend=False), width="stretch")
            takeaway_box(
                f"Night hits <b>{fmt_pct(s_night['on_time_pct'], 1)}</b> on-time largely because it has a 15-minute promise "
                f"(avg {s_night['avg_delivered_min']:.1f} min) versus Day's tighter 10-minute promise (avg {s_day['avg_delivered_min']:.1f} min)."
            )

    with q2:
        with st.container(border=True):
            chart_header(
                "What share of order value gets refunded?",
                "Refunded grocery value divided by original gross order value (attributed to order time).",
            )
            rf_df = pd.DataFrame([
                {"Segment": "Day", "Rate": s_day["refund_rate_pct"], "Color": TOKENS["day"]},
                {"Segment": "Night", "Rate": s_night["refund_rate_pct"], "Color": TOKENS["warning"]},
            ])
            fig_rf = go.Figure(go.Bar(
                x=rf_df["Segment"], y=rf_df["Rate"], marker_color=rf_df["Color"], width=0.48,
                text=[fmt_pct(v, 2) for v in rf_df["Rate"]], textposition="outside",
            ))
            fig_rf.update_yaxes(range=[0, max(rf_df["Rate"].max() * 1.38, 1)], title="Refund Rate (%)")
            st.plotly_chart(style_fig(fig_rf, 260, show_legend=False), width="stretch")
            ratio = (s_night["refund_rate_pct"] / s_day["refund_rate_pct"]) if s_day["refund_rate_pct"] > 0 else 0
            takeaway_box(
                f"Night orders have a <b>{ratio:.2f}× higher refund rate</b> ({fmt_pct(s_night['refund_rate_pct'], 2)} vs "
                f"{fmt_pct(s_day['refund_rate_pct'], 2)}), adding extra pressure to already thin midnight margins."
            )
