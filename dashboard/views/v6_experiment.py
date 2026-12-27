"""Page 6 — Free Delivery Experiment: 'Did free delivery actually increase night orders?'"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import chart_with_table

from dashboard.components import chart_header, hero_banner, kpi_card, page_header, section_heading, takeaway_box
from dashboard.data_service import load_bundle
from dashboard.design_system import TOKENS, fmt_inr, fmt_num, fmt_pct, render_html_table, style_fig


def render() -> None:
    bundle = load_bundle()
    exp = bundle["exp"]
    srm = exp["randomization"]["srm"]
    out_map = {r["key"]: r for r in exp["outcomes"]}
    nov = pd.DataFrame(exp["weekly_novelty"])
    ntrend = exp["novelty_trend"]

    page_header(
        kicker="Controlled A/B Test (Intention-to-Treat · n = 42,000)",
        title="Did free delivery actually increase night orders?",
        subtitle="Compare all customers randomly offered free midnight delivery (₹0 fee) against the control group (₹25 fee).",
        meta="Always analyzed on full assigned population (W9–W16)",
    )

    # Objective Executive Summary Hero
    prim = out_map["night_orders_per_user"]
    cm_u = out_map["total_cm_per_user"]
    w1, w8 = nov.iloc[0], nov.iloc[-1]
    hero_banner(
        "warn",
        "● Short-Term Boost, Long-Term Loss",
        f"Free delivery lifted orders by +{prim['rel_lift_pct']:.1f}% overall — but the boost faded to {w8['freq_lift_pct']:+.2f}% by Week 8",
        f"The average increase looks exciting at first glance, yet it behaved like a temporary <b>novelty spike</b> "
        f"(<b>+{w1['freq_lift_pct']:.1f}%</b> in Week 1 → <b>{w8['freq_lift_pct']:+.2f}%</b> in Week 8, no longer distinguishable from zero). "
        f"Over the full 8 weeks, waiving the ₹25 delivery fee reduced profit by <b>{fmt_inr(abs(cm_u['abs_diff']))} per assigned customer</b>.",
    )

    # Side-by-side Free Delivery vs Control
    section_heading("Side-by-Side Comparison", "Every customer is counted in the group they were randomly assigned to — including non-buyers.")
    g1, g2 = st.columns(2, gap="medium")

    def arm_card(title: str, tag: str, tone: str, side: str, n_users: int) -> None:
        accent = TOKENS["brand"] if tone == "brand" else TOKENS["accent"]
        b_cls = "zp-badge-brand" if tone == "brand" else "zp-badge-neutral"
        with st.container(border=True):
            st.markdown(
                f"<span class='zp-badge {b_cls}'>{tag}</span>"
                f"<div style='font-size:1.12rem;font-weight:700;color:#172033;margin-bottom:0.55rem;'>{title}</div>",
                unsafe_allow_html=True,
            )
            items = [
                ("Assigned Customers", fmt_num(n_users)),
                ("Night Orders / Assigned User", f"{out_map['night_orders_per_user'][side]:.4f}"),
                ("Total Orders / Assigned User", f"{out_map['total_orders_per_user'][side]:.4f}"),
                ("Customers Placing 1+ Night Order", fmt_pct(out_map["night_conversion"][side] * 100, 2)),
                ("Customers Placing 1+ Order (Any)", fmt_pct(out_map["overall_conversion"][side] * 100, 2)),
                ("Avg Order Value (among buyers)*", fmt_inr(out_map["overall_aov_cond"][side])),
                ("Total Money Left / Assigned User", fmt_inr(out_map["total_cm_per_user"][side])),
                ("Night Money Left / Assigned User", fmt_inr(out_map["night_cm_per_user"][side])),
            ]
            html = "".join(
                f"<div style='display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid #F0F2F6;font-size:0.86rem;'>"
                f"<span style='color:#687386;'>{k}</span>"
                f"<span style='font-weight:700;color:#172033;'>{v}</span></div>"
                for k, v in items
            )
            st.markdown(f"<div style='border-top:2px solid {accent};padding-top:4px;'>{html}</div>", unsafe_allow_html=True)

    with g1:
        arm_card("Customers Offered Free Delivery", "● Treatment Group (₹0 Night Fee)", "brand", "treatment", srm["free_delivery_n"])
    with g2:
        arm_card("Customers Charged Normal Fee", "● Control Group (₹25 Night Fee)", "neutral", "control", srm["control_n"])
    st.caption("*Average order value is measured only among customers who placed an order, so differences should not be read as a pure randomized effect.")

    # Novelty effect — HERO CHART
    section_heading("Was the Increase Permanent or Temporary? (Novelty Effect)", "Track week-by-week results from Launch Week 1 (W9) through Week 8 (W16).")
    n1, n2 = st.columns(2, gap="medium")
    with n1:
        with st.container(border=True):
            chart_header("How many night orders does each customer place each week?", "Does the free-delivery line fall back to the control line over time?")
            fig_nv = go.Figure()
            fig_nv.add_trace(go.Scatter(
                x=nov["post_launch_week"], y=nov["treat_night_freq"],
                mode="lines+markers", name="Free Delivery (₹0)",
                line=dict(color=TOKENS["brand"], width=2.8), marker=dict(size=7),
            ))
            fig_nv.add_trace(go.Scatter(
                x=nov["post_launch_week"], y=nov["ctrl_night_freq"],
                mode="lines+markers", name="Control (₹25)",
                line=dict(color=TOKENS["text_muted"], width=2.3, dash="dash"), marker=dict(size=6),
            ))
            fig_nv.update_xaxes(dtick=1, title="Weeks Since Launch (1 = W9, 8 = W16)")
            fig_nv.update_yaxes(title="Night Orders / Assigned User")
            chart_with_table(fig_nv, 290)
            takeaway_box("Control demand stayed flat (~0.080–0.085/week), so the drop is fading excitement for free delivery — not a market slowdown.")

    with n2:
        with st.container(border=True):
            chart_header("Did free delivery's extra orders hold up week by week?", "When a bar crosses the 0% dashed line, there is no reliable difference.")
            fig_lf = go.Figure()
            fig_lf.add_trace(go.Scatter(
                x=nov["post_launch_week"], y=nov["freq_lift_pct"],
                mode="lines+markers", name="Weekly Lift % ± 95% CI",
                line=dict(color=TOKENS["negative"], width=2.4), marker=dict(size=7),
                error_y=dict(
                    type="data", symmetric=False,
                    array=nov["freq_lift_ci_high_pct"] - nov["freq_lift_pct"],
                    arrayminus=nov["freq_lift_pct"] - nov["freq_lift_ci_low_pct"],
                    thickness=1.6, width=4,
                ),
            ))
            fig_lf.add_hline(y=0, line_dash="dash", line_color=TOKENS["text"], line_width=1)
            fig_lf.update_xaxes(dtick=1, title="Weeks Since Launch (1 = W9, 8 = W16)")
            fig_lf.update_yaxes(title="Relative Lift vs Control (%)")
            chart_with_table(fig_lf, 290)
            takeaway_box(
                f"Lift fell by <b>{ntrend['slope_lift_pct_per_week']:.2f} pp/week</b> (R² = {ntrend['r_squared_lift']:.2f}, p = {ntrend['p_value_lift_trend']:.4f}). "
                f"By Week 8, the result was <b>{w8['freq_lift_pct']:+.2f}%</b> (p = {w8['freq_p_value']:.3f} — no reliable lift)."
            )

    # How certain are we? (Plain-English Statistics)
    section_heading("How Certain Are We About the Result?", "Statistical significance helps us judge whether a difference reflects a real effect rather than random luck.")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            chart_header("Which experiment results are statistically certain?", "95% confidence ranges from a customer-level bootstrap (5,000 resamples).")
            tbl_rows = []
            label_map = {
                "night_orders_per_user": "Night Orders / User (Primary)",
                "total_orders_per_user": "Total Orders / User",
                "day_orders_per_user": "Day Orders / User",
                "overall_conversion": "Overall Conversion (%)",
                "night_conversion": "Night Conversion (%)",
                "night_repeat_itt": "Night Repeat (2+ / assigned)",
                "total_cm_per_user": "Total Money Left / User (₹)",
                "night_cm_per_user": "Night Money Left / User (₹)",
            }
            for r in exp["outcomes"]:
                if r["key"] not in label_map:
                    continue
                lift = "—" if r["rel_lift_pct"] is None else fmt_pct(r["rel_lift_pct"], 2, signed=True)
                p_str = "< 0.001" if r["p_value"] < 0.001 else f"{r['p_value']:.3f}"
                verdict = "▲ Real gain" if (r["stat_significant_5pct"] and r["abs_diff"] > 0) else (
                    "▼ Real loss" if (r["stat_significant_5pct"] and r["abs_diff"] < 0) else "● Indistinguishable"
                )
                tbl_rows.append({
                    "Outcome": label_map[r["key"]],
                    "Diff (T − C)": f"{r['abs_diff']:+.4f}" if abs(r["abs_diff"]) < 1 else f"{r['abs_diff']:+.2f}",
                    "Lift %": lift,
                    "p-value": p_str,
                    "Verdict": verdict,
                })
            render_html_table(pd.DataFrame(tbl_rows), right_align={"Diff (T − C)", "Lift %", "p-value"})
            st.caption("Customer-level bootstrapping respects repeat orders from the same shopper. Secondary p-values are checked with Holm-Bonferroni correction to reduce false alarms.")

    with c2:
        with st.container(border=True):
            chart_header("Were the two groups fairly balanced before launch?", "Checks before launch confirm randomization worked properly.")
            st.markdown(
                f"- **Group split (SRM check):** {fmt_num(srm['free_delivery_n'])} vs {fmt_num(srm['control_n'])} "
                f"({srm['free_delivery_share_pct']:.2f}% / {srm['control_share_pct']:.2f}%, p = {srm['p_value']:.2f}) — **Fair split**\n"
                f"- **City balance:** χ² = {exp['randomization']['city_chi2']}, p = {exp['randomization']['city_p_value']:.2f} — **Balanced**\n"
                f"- **Pre-launch orders/user:** 3.408 vs 3.414 (SMD = −0.002) — **Nearly identical**\n"
                f"- **Pre-launch spend/user:** ₹1,962 vs ₹1,973 (SMD = −0.006) — **Nearly identical**"
            )
            st.divider()
            st.markdown("**Honest Limitations**")
            st.caption(
                "1. Only 8 post-launch weeks observed — longer-term loyalty past 2 months is unknown.\n"
                "2. Tested ₹0 vs ₹25 only — we did not test ₹15 or free-delivery minimums (e.g., orders >₹699).\n"
                "3. Contribution margin per order uses each order's store-night overhead allocation."
            )

    # Bottom Business Interpretation Box
    section_heading("Plain-English Bottom Line")
    bcols = st.columns(3)
    with bcols[0]:
        with st.container(border=True):
            st.markdown("<div class='zp-bottom-line-title'><b>What happened?</b></div>", unsafe_allow_html=True)
            st.caption("Free delivery initially boosted night orders sharply (+36.6%), then steadily faded back to normal control levels (0% difference by Week 8).")
    with bcols[1]:
        with st.container(border=True):
            st.markdown("<div class='zp-bottom-line-title'><b>Did it make Zippto richer?</b></div>", unsafe_allow_html=True)
            st.caption("No. Waiving ₹25 per order drove 82% (−₹5.19L) of total night losses and cut total money left per customer by ₹14.16.")
    with bcols[2]:
        with st.container(border=True):
            st.markdown("<div class='zp-bottom-line-title'><b>What should we do?</b></div>", unsafe_allow_html=True)
            st.caption("End blanket free night delivery. Test targeted rewards only if they beat the ₹25 subsidy cost over at least 12 weeks.")
