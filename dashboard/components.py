"""Reusable UI components with plain-English labels & subtle SaaS polish."""

from __future__ import annotations

import streamlit as st

from dashboard.design_system import TOKENS


def page_header(kicker: str, title: str, subtitle: str, meta: str = "") -> None:
    meta_html = f"<div class='zp-meta-pill'>{meta}</div>" if meta else ""
    st.markdown(
        f"""
        <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;margin-bottom:0.85rem;">
            <div>
                <div class="zp-page-kicker">{kicker}</div>
                <h1 class="zp-page-title">{title}</h1>
                <p class="zp-page-sub">{subtitle}</p>
            </div>
            <div>{meta_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def hero_banner(tone: str, status_tag: str, title: str, body: str) -> None:
    """Prominent executive status summary. tone in {'pos', 'neg', 'warn'}."""
    cls = {"pos": "zp-hero-pos", "neg": "zp-hero-neg", "warn": "zp-hero-warn"}.get(tone, "zp-hero-warn")
    badge_cls = {"pos": "zp-badge-pos", "neg": "zp-badge-neg", "warn": "zp-badge-warn"}.get(tone, "zp-badge-warn")
    st.markdown(
        f"""
        <div class="zp-hero {cls}">
            <span class="zp-badge {badge_cls}">{status_tag}</span>
            <div class="zp-hero-title">{title}</div>
            <p class="zp-hero-body">{body}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(
    label: str,
    value: str,
    description: str,
    *,
    tech_label: str = "",
    badge: str = "",
    badge_tone: str = "neutral",
) -> None:
    """Clean KPI card with a consistent height and no secondary controls."""
    badge_html = (
        f"<span class='zp-badge zp-badge-{badge_tone}'>{badge}</span>" if badge else ""
    )
    tech_html = f"<span class='zp-kpi-tech'>{tech_label}</span>" if tech_label else ""
    with st.container(border=True):
        st.markdown(f"<div class='zp-kpi-label'>{label} {tech_html}</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='zp-kpi-val'>{value}</div>", unsafe_allow_html=True)
        if badge_html:
            st.markdown(badge_html, unsafe_allow_html=True)
        st.markdown(f"<div class='zp-kpi-desc'>{description}</div>", unsafe_allow_html=True)


def section_heading(title: str, subtitle: str = "") -> None:
    sub_html = f"<p class='zp-section-sub'>{subtitle}</p>" if subtitle else ""
    st.markdown(f"<div class='zp-section-title'>{title}</div>{sub_html}", unsafe_allow_html=True)


def chart_header(title: str, subtitle: str) -> None:
    st.markdown(
        f"<div class='zp-chart-title'>{title}</div><div class='zp-chart-sub'>{subtitle}</div>",
        unsafe_allow_html=True,
    )


def takeaway_box(text: str) -> None:
    st.markdown(f"<div class='zp-takeaway'><b>Takeaway:</b> {text}</div>", unsafe_allow_html=True)


def insight_card(tag: str, tone: str, title: str, body: str) -> None:
    badge_cls = {"pos": "zp-badge-pos", "neg": "zp-badge-neg", "warn": "zp-badge-warn", "brand": "zp-badge-brand"}.get(tone, "zp-badge-neutral")
    st.markdown(
        f"""
        <div class="zp-card">
            <span class="zp-badge {badge_cls}">{tag}</span>
            <div style="font-size:0.95rem;font-weight:700;color:{TOKENS['text']};margin-bottom:0.3rem;">{title}</div>
            <div style="font-size:0.83rem;color:{TOKENS['text_muted']};line-height:1.48;">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def empty_state(message: str = "No data found for the selected filters. Try expanding your date range or selecting another city.") -> None:
    st.markdown(
        f"""
        <div style="background:#FFFFFF;border:1px dashed #D5D9E4;border-radius:14px;padding:2.5rem 1.5rem;text-align:center;margin:1.5rem 0;">
            <div style="font-size:1.05rem;font-weight:600;color:#172033;margin-bottom:0.35rem;">Nothing to show right now</div>
            <div style="font-size:0.88rem;color:#687386;">{message}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def glossary_strip() -> None:
    with st.expander("How to read this dashboard (plain-English guide)"):
        cols = st.columns(4)
        items = [
            ("Delivered Orders", "Successful deliveries completed and handed to customers (excludes cancelled & test orders)."),
            ("Goods Value (GMV)", "Total price of groceries ordered. Net GMV subtracts money returned as refunds."),
            ("Money Left (Contribution Margin)", "Cash remaining after goods cost, rider payout, ₹7 packaging, and night store operating cost."),
            ("Repeat Rate", "Of customers who ordered at least once at night, the share who came back and ordered 2 or more times."),
        ]
        for col, (t, d) in zip(cols, items):
            with col:
                st.markdown(f"**{t}**")
                st.caption(d)
