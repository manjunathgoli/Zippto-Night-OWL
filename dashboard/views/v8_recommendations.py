"""Page 8 — Business Recommendations: 'What should Zippto do next?' + Forecast & Ask the Data."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import chart_with_table

from dashboard.components import chart_header, hero_banner, insight_card, page_header, section_heading, takeaway_box
from dashboard.data_service import load_bundle
from dashboard.design_system import TOKENS, fmt_inr, fmt_inr_compact, fmt_num, render_html_table, style_fig
from src.ask_data import TEMPLATES, answer_question


def render() -> None:
    bundle = load_bundle()
    ue = bundle["ue"]
    exp = bundle["exp"]
    fc = bundle["fc"]
    sql_res = bundle["sql_res"]

    night_cm = ue["financial_summary"]["night"]["total_cm_inr"]
    night_cpo = ue["financial_summary"]["night"]["per_order"]["cm_inr"]
    city_map = {r["city"]: r for r in ue["city_night_ue"]}
    gur_hyd_loss = city_map["Gurugram"]["total_cm_inr"] + city_map["Hyderabad"]["total_cm_inr"]
    gur_hyd_share = abs(gur_hyd_loss) / abs(night_cm) * 100
    w1_lift = exp["weekly_novelty"][0]["freq_lift_pct"]
    w8_lift = exp["weekly_novelty"][-1]["freq_lift_pct"]
    rep_rate = sql_res["Q8"]["rows"][0]["night_repeat_rate_pct"]
    sc_map = {s["scenario"]: s for s in ue["sensitivity_scenarios"]}
    blr_mum_25 = sc_map["BLR + MUM Only | ₹25 fee, same vol"]
    blr_mum_hub = sc_map["BLR + MUM Only | ₹25 fee, 2 stores/city? (same vol, -50% OH)"]
    blr_mum_now = sc_map["BLR + MUM Only | Current fee mix"]
    blr_mum_25_vol = sc_map["BLR + MUM Only | ₹25 fee, -10% conservative vol"]
    cm_user = next(o for o in exp["outcomes"] if o["metric"].startswith("Total Contribution Margin per Assigned User"))
    cm_user_gap = cm_user["treatment"] - cm_user["control"]
    fc_week = fc["forecast_weekly"][0]["forecast_orders"]

    page_header(
        kicker="Executive Decision & Action Plan",
        title="What should Zippto do next?",
        subtitle="Turn eight weeks of real data into clear, measurable decisions — plus a 4-week demand forecast and quick SQL Q&A.",
        meta="Evidence-backed recommendations · Hypothetical impacts clearly labeled",
    )

    # Final Executive Decision Panel
    hero_banner(
        "pos",
        "● Recommended Decision: Optimise Before Expanding",
        "Continue Night Owl with targeted modifications — do NOT shut it down, and do NOT expand yet.",
        f"Midnight delivery earns positive variable margin (+₹48.71/order before fixed overhead) and keeps loyal repeat shoppers ({rep_rate:.1f}% repeat rate). "
        f"Fixing two clear leaks — <b>ending blanket free delivery</b> and <b>pausing low-density cities (Gurugram & Hyderabad)</b> — "
        f"For Bengaluru + Mumbai the outcome depends on the fee and on volume: at today's fee they lose "
        f"<b>{fmt_inr_compact(blr_mum_now['est_cm_inr'])}</b>; at a ₹25 fee with no volume loss (best case, hypothetical) they reach "
        f"<b>{fmt_inr_compact(blr_mum_25['est_cm_inr'])}</b>; with a 10% volume drop they are still at "
        f"<b>{fmt_inr_compact(blr_mum_25_vol['est_cm_inr'])}</b>. The fee change is only worth making if it is tested first.",
    )

    # Working vs Hurting side-by-side
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        section_heading("1. What Is Working?")
        insight_card(
            "▲ Proven strengths",
            "pos",
            "Strong repeat habits & reliable service",
            f"• <b>{rep_rate:.1f}%</b> of night buyers ordered 2+ times (7,687 loyal shoppers).<br>"
            f"• Night on-time delivery is <b>80.3%</b> (15-min promise), matching all 4 cities.<br>"
            f"• Variable order economics earn <b>+₹48.71/order</b> before fixed store overhead.<br>"
            f"• <b>Bengaluru (45.0 ord/sn)</b> & <b>Mumbai (40.1 ord/sn)</b> would clear the ₹25-fee break-even (~37 ord/sn), "
            f"but they still lose money at today's fee (per-order CM of −₹1.77 and −₹9.41).",
        )
    with c2:
        section_heading("2. What Is Hurting Profitability?")
        insight_card(
            "▼ Key profit leaks",
            "neg",
            "Low-density cities & temporary subsidy hype",
            f"• Night Owl loses <b>{fmt_inr_compact(abs(night_cm))}</b> ({fmt_inr(night_cpo)}/order) over 8 weeks.<br>"
            f"• <b>Gurugram & Hyderabad</b> cause <b>{gur_hyd_share:.0f}%</b> of losses ({fmt_inr_compact(gur_hyd_loss)} at ~23 ord/store-night).<br>"
            f"• Free delivery faded from <b>+{w1_lift:.1f}% (W1) → {w8_lift:+.2f}% (W8)</b> and left each assigned user "
            f"<b>₹{abs(cm_user_gap):.2f}</b> worse off in contribution margin.<br>"
            f"• Zero daytime halo: night shoppers buy the exact same daytime volume (3.44 vs 3.44 orders).",
        )

    # 3. Prioritised Action Plan
    section_heading("3. Recommended 90-Day Action Plan", "Every recommendation ties directly to observed data, risks, and measurable targets.")
    actions = [
        ("Priority 1 · Day 1", "End blanket free night delivery",
         f"Lift dropped from +{w1_lift:.1f}% to {w8_lift:+.2f}% by W8; total CM fell ₹14.16/user.",
         "Saves ₹3.94L in static waived fees per 8 weeks (actual savings depend on price elasticity).",
         "Volume may dip 5–15% when ₹25 fee returns. Test a free-delivery threshold only on large carts (>₹699).",
         "Switch off ₹0 night waiver; monitor weekly order volume & CM/order."),
        ("Priority 2 · Week 2", "Pause night ops in Gurugram & Hyderabad",
         f"Only ~23 orders/store-night vs 37.1–47.2 needed; accounts for {gur_hyd_share:.0f}% of total losses.",
         f"Avoids {fmt_inr_compact(abs(gur_hyd_loss))} in 8-week night CM losses (actual baseline).",
         "Competitor risk or PR disappointment among ~10K orders; mitigate via advance in-app notice.",
         "Pause 8 stores overnight; re-open only after local demand signals >40 ord/store-night."),
        ("Priority 3 · Week 4", "Pilot hub consolidation in Bengaluru & Mumbai",
         "BLR & MUM already clear ₹25-fee break-even at 4 stores/city; overhead is ₹51–57/order.",
         f"Hypothetical +{fmt_inr_compact(blr_mum_hub['est_cm_inr'])} (+{fmt_inr(blr_mum_hub['est_cm_per_order_inr'])}/ord) if 2 hubs/city serve same demand.",
         "Wider delivery radii could raise rider cost or slow delivery past the 15-min SLA.",
         "Run a 4-week pilot consolidating 4→2 dark stores/city while tracking on-time % ≥ 80%."),
        ("Priority 4 · Day 60–90", "Gate future expansion on strict CM targets",
         "Contribution margin ≠ company profit (excludes tech, marketing, corporate G&A).",
         "Prevents burning cash on premature city rollouts.",
         "Requires 8+ additional weeks of observation beyond launch hype.",
         "Expand only where 8 consecutive weeks hit ≥ +₹10 CM/order without blanket subsidies."),
    ]
    ac_cols = st.columns(2, gap="medium")
    for idx, (tag, title, ev, imp, risk, next_s) in enumerate(actions):
        with ac_cols[idx % 2]:
            with st.container(border=True):
                st.markdown(f"<span class='zp-badge zp-badge-brand'>{tag}</span>", unsafe_allow_html=True)
                st.markdown(f"<div class='zp-action-title' style='font-size:1rem;font-weight:700;color:#172033;margin-bottom:0.4rem;'>{title}</div>", unsafe_allow_html=True)
                st.markdown(
                    f"<div style='font-size:0.81rem;color:#364152;line-height:1.48;'>"
                    f"<b>Evidence:</b> {ev}<br>"
                    f"<b>Est. Impact:</b> {imp}<br>"
                    f"<b>Key Risk:</b> {risk}<br>"
                    f"<b>Next Step:</b> {next_s}</div>",
                    unsafe_allow_html=True,
                )

    # Secondary tools: Forecast + Ask the Data in sleek tabs
    section_heading("Planning Tools", "Forward-looking demand estimates and instant answers to common questions.")
    t_fc, t_ask, t_q12 = st.tabs(["4-Week Demand Forecast", "Ask the Data (Quick SQL)", "All 12 Case Study Answers"])

    with t_fc:
        hd = pd.DataFrame(fc["historical_daily"])
        fd = pd.DataFrame(fc["forecast_daily"])
        with st.container(border=True):
            chart_header("What will night demand look like over the next 4 weeks?", f"Model: {fc['best_model']} (status-quo pricing & footprint).")
            fig_fc = go.Figure()
            fig_fc.add_trace(go.Scatter(x=hd["order_date"], y=hd["actual_orders"], mode="lines+markers", name="Actual", line=dict(color=TOKENS["text"], width=2), marker=dict(size=4)))
            fig_fc.add_trace(go.Scatter(x=fd["order_date"], y=fd["hi_95"], mode="lines", line=dict(width=0), showlegend=False))
            fig_fc.add_trace(go.Scatter(x=fd["order_date"], y=fd["lo_95"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(99,91,255,0.12)", name="95% Range"))
            fig_fc.add_trace(go.Scatter(x=fd["order_date"], y=fd["forecast"], mode="lines", name="Forecast", line=dict(color=TOKENS["brand"], width=2.4, dash="dash")))
            fig_fc.update_yaxes(title="Daily Night Orders")
            chart_with_table(fig_fc, 290)
            takeaway_box(
                f"Holdout error (MAPE) for the chosen model is <b>{fc['backtest_metrics'][0]['MAPE_pct']:.2f}%</b>, "
                f"projecting ~<b>{fmt_num(fc_week)} night orders/week</b>. The model is picked on RMSE, and a naive "
                f"'repeat last day' forecast scores almost as well, so treat this as a rough guide. Only 8 weeks of history exist."
            )
        wfc = pd.DataFrame(fc["forecast_weekly"])
        wfc_disp = pd.DataFrame({
            "Week": wfc["week_label"],
            "Forecast Orders": wfc["forecast_orders"].apply(fmt_num),
            "80% Range": [f"{fmt_num(a)} – {fmt_num(b)}" for a, b in zip(wfc["lo_80"], wfc["hi_80"])],
            "95% Range": [f"{fmt_num(a)} – {fmt_num(b)}" for a, b in zip(wfc["lo_95"], wfc["hi_95"])],
        })
        render_html_table(wfc_disp, right_align={"Forecast Orders", "80% Range", "95% Range"})

    with t_ask:
        st.caption("Ask a question using safe, pre-validated DuckDB SQL templates (works 100% offline, no API key needed).")
        col1, col2 = st.columns([2, 1.2])
        with col1:
            q_txt = st.text_input("Type a question:", placeholder="e.g., Which city has the worst night contribution margin?")
        with col2:
            preset = st.selectbox("Or pick a ready-made question:", ["—"] + [t["title"] for t in TEMPLATES])
        final_q = q_txt.strip() if q_txt.strip() else (preset if preset != "—" else "")
        if final_q:
            tpl, res_df = answer_question(final_q)
            if tpl is None:
                st.info("No matching template found — try one of the ready-made questions in the dropdown.")
            else:
                st.markdown(f"**{tpl['title']}** — {tpl['summary']}")
                render_html_table(res_df)
                with st.expander("View exact SQL query"):
                    st.code(tpl["sql"].strip(), language="sql")

    with t_q12:
        ps = bundle["ps"]
        q_rows = pd.DataFrame([
            ("Q1", "Delivered orders after cleaning (all 16 weeks)", f"{ps['delivered_orders_clean_16w']:,}"),
            ("Q2", "Net GMV by city since launch (ranked)", "BLR ₹3.21 Cr | MUM ₹2.92 Cr | GUR ₹1.70 Cr | HYD ₹1.68 Cr"),
            ("Q3", "Share of orders since launch that are night", "16.89% (29,343 / 173,726)"),
            ("Q4", "Average order value (gross GMV)", "Night ₹475.08 | Day ₹575.30"),
            ("Q5", "On-time % (delivered ≤ promised)", "Night 80.31% (15m) | Day 66.58% (10m)"),
            ("Q6", "Contribution margin / order since launch", "Night −₹21.52 | Day +₹97.17 (refund-adjusted: −₹24.36 | +₹94.88)"),
            ("Q7", "City with most negative CM / night order", "Hyderabad (−₹52.14/ord; −₹2.64L total)"),
            ("Q8", "Night repeat rate (2+ / 1+ night buyers)", "85.72% (7,687 / 8,968)"),
            ("Q9", "Refund rate (% of gross GMV)", "Night 2.72% | Day 1.81%"),
            ("Q10", "Duplicate order rows removed", f"{ps['duplicate_rows_removed_total']:,}"),
            ("Q11", "Raw rows stamped in UTC", f"{ps['raw_utc_rows']:,}"),
            ("Q12", "Experiment night orders/user & % lift", "Free 0.7467 vs Ctrl 0.6501 (+14.85% lift, p=1.66e-10)"),
        ], columns=["#", "Business Question", "Verified SQL Answer"])
        render_html_table(q_rows)
