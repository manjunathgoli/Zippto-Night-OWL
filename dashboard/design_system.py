"""Zippto Night Owl — SaaS Design System (tokens, CSS, formatting & Plotly helpers)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Official design tokens
TOKENS = {
    "bg": "#F7F8FC",
    "surface": "#FFFFFF",
    "surface_alt": "#F2F4F8",
    "text": "#172033",
    "text_muted": "#687386",
    "text_subtle": "#8C95A6",
    "brand": "#635BFF",
    "brand_soft": "#EFEFFF",
    "positive": "#16A36A",
    "positive_soft": "#E9F8F1",
    "negative": "#E05252",
    "negative_soft": "#FDEEEE",
    "warning": "#E9A23B",
    "warning_soft": "#FEF6E9",
    "accent": "#16A6A1",
    "accent_soft": "#E8F7F6",
    "border": "#E8EAF0",
    "border_strong": "#D5D9E4",
    "night": "#635BFF",
    "day": "#16A6A1",
}

CITY_COLORS = {
    "Bengaluru": "#635BFF",
    "Mumbai": "#16A6A1",
    "Gurugram": "#E9A23B",
    "Hyderabad": "#E05252",
}


def fmt_inr(val: float, decimals: int = 2) -> str:
    sign = "−" if val < 0 else ""
    av = abs(val)
    if decimals == 0:
        return f"{sign}₹{av:,.0f}"
    return f"{sign}₹{av:,.{decimals}f}"


def fmt_inr_compact(val: float) -> str:
    sign = "−" if val < 0 else ""
    av = abs(val)
    if av >= 1e7:
        return f"{sign}₹{av / 1e7:.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av / 1e5:.2f} L"
    if av >= 1e3:
        return f"{sign}₹{av / 1e3:.1f}K"
    return f"{sign}₹{av:,.0f}"


def fmt_num(val: float) -> str:
    return f"{int(round(val)):,}"


def fmt_pct(val: float, decimals: int = 1, signed: bool = False) -> str:
    if signed:
        sign = "+" if val > 0 else ("−" if val < 0 else "")
        return f"{sign}{abs(val):.{decimals}f}%"
    return f"{val:.{decimals}f}%"


def inject_global_css() -> None:
    """Minimal, clean SaaS styling layered gently over native Streamlit."""
    st.markdown(
        """
        <style>
        /* Typography & layout spacing */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: #172033;
        }
        .stApp {
            background-color: #F7F8FC;
        }
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 2.8rem;
            padding-left: 2.2rem;
            padding-right: 2.2rem;
            max-width: 1360px;
        }
        /* Clean sidebar */
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E8EAF0;
        }
        section[data-testid="stSidebar"] hr {
            display: none;
        }
        section[data-testid="stSidebar"] [data-testid="stLogo"] img {
            max-height: 64px !important;
            width: auto !important;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.2rem;
        }
        /* Hide default Streamlit chrome clutter */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: rgba(247, 248, 252, 0.85);
            backdrop-filter: blur(8px);
        }
        /* Nav link styling */
        a[data-testid="stSidebarNavLink"],
        section[data-testid="stSidebar"] [role="radiogroup"] label {
            border-radius: 8px;
            padding: 6px 10px;
            font-size: 0.875rem;
            font-weight: 500;
            color: #172033;
            transition: background 0.15s ease;
        }
        /* Brand header */
        .zp-brand {
            padding: 0.25rem 0 0.85rem 0;
            border-bottom: 1px solid #E8EAF0;
            margin-bottom: 0.85rem;
        }
        .zp-brand-mark {
            display: inline-flex;
            align-items: center;
            gap: 9px;
        }
        .zp-logo-dot {
            width: 30px;
            height: 50px;
            border-radius: 15px;
            background: linear-gradient(135deg, #635BFF 0%, #16A6A1 100%);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.95rem;
            letter-spacing: -0.02em;
        }
        .zp-brand-name {
            font-size: 1.02rem;
            font-weight: 700;
            color: #172033;
            letter-spacing: 0.04em;
            line-height: 1.1;
        }
        .zp-brand-sub {
            font-size: 0.72rem;
            color: #687386;
            font-weight: 500;
        }
        /* Page Header */
        .zp-page-kicker {
            font-size: 0.72rem;
            font-weight: 600;
            color: #635BFF;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            margin-bottom: 0.2rem;
        }
        .zp-page-title {
            font-size: 1.75rem;
            font-weight: 700;
            color: #172033;
            letter-spacing: -0.025em;
            line-height: 1.2;
            margin: 0;
        }
        .zp-page-sub {
            font-size: 0.94rem;
            color: #687386;
            margin: 0.3rem 0 0 0;
            line-height: 1.45;
        }
        .zp-meta-pill {
            display: inline-block;
            background: #FFFFFF;
            border: 1px solid #E8EAF0;
            border-radius: 999px;
            padding: 4px 11px;
            font-size: 0.74rem;
            font-weight: 500;
            color: #687386;
            margin-top: 0.35rem;
        }
        .zp-filter-heading {
            color: #687386;
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            margin: 0.1rem 0 0.35rem 0.1rem;
            text-transform: uppercase;
        }
        /* Surface Card */
        .zp-card {
            background: #FFFFFF;
            border: 1px solid #E8EAF0;
            border-radius: 12px;
            padding: 1.15rem 1.25rem;
            height: 100%;
        }
        .zp-kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            color: #687386;
            margin-bottom: 0.35rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 6px;
        }
        .zp-kpi-tech {
            font-size: 0.68rem;
            font-weight: 500;
            color: #8C95A6;
            white-space: nowrap;   /* keep the small tag on one line; the main label wraps instead */
            flex-shrink: 0;
        }
        .zp-kpi-val {
            font-size: 1.65rem;
            font-weight: 700;
            color: #172033;
            letter-spacing: -0.02em;
            line-height: 1.15;
            margin-bottom: 0.35rem;
        }
        .zp-kpi-desc {
            font-size: 0.76rem;
            color: #687386;
            line-height: 1.38;
        }
        /* Status badges (text + icon, never color alone) */
        .zp-badge {
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 2px 8px;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 600;
            margin-bottom: 0.35rem;
        }
        .zp-badge-pos { background: #E9F8F1; color: #117A50; }
        .zp-badge-neg { background: #FDEEEE; color: #B83737; }
        .zp-badge-warn { background: #FEF6E9; color: #A66B14; }
        .zp-badge-brand { background: #EFEFFF; color: #4A42DB; }
        .zp-badge-neutral { background: #F2F4F8; color: #525E70; }
        /* Hero status banner */
        .zp-hero {
            border-radius: 14px;
            padding: 1.25rem 1.45rem;
            border: 1px solid #E8EAF0;
            margin: 0.9rem 0 1.2rem 0;
        }
        .zp-hero-pos { background: #F2FBF6; border-color: #C7ECDA; border-left: 4px solid #16A36A; }
        .zp-hero-neg { background: #FEF6F6; border-color: #F6D5D5; border-left: 4px solid #E05252; }
        .zp-hero-warn { background: #FFFAF1; border-color: #F6E2BA; border-left: 4px solid #E9A23B; }
        .zp-hero-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #172033;
            margin-bottom: 0.28rem;
        }
        .zp-hero-body {
            font-size: 0.89rem;
            color: #364152;
            line-height: 1.5;
            margin: 0;
        }
        /* Chart card header & takeaway */
        .zp-chart-title {
            font-size: 0.98rem;
            font-weight: 600;
            color: #172033;
            margin: 0 0 0.15rem 0;
        }
        .zp-chart-sub {
            font-size: 0.79rem;
            color: #687386;
            margin: 0 0 0.45rem 0;
        }
        .zp-takeaway {
            background: #F7F8FC;
            border: 1px solid #E8EAF0;
            border-radius: 8px;
            padding: 0.55rem 0.8rem;
            font-size: 0.79rem;
            color: #364152;
            line-height: 1.42;
            margin-top: 0.35rem;
        }
        /* Section heading */
        .zp-section-title {
            font-size: 1.12rem;
            font-weight: 700;
            color: #172033;
            letter-spacing: -0.015em;
            margin: 1.4rem 0 0.2rem 0;
        }
        .zp-section-sub {
            font-size: 0.84rem;
            color: #687386;
            margin: 0 0 0.75rem 0;
        }
        /* Clean HTML tables (no pyarrow DLL dependency) */
        .zp-table-wrap {
            overflow-x: auto;
            border: 1px solid #E8EAF0;
            border-radius: 10px;
            background: #FFFFFF;
        }
        table.zp-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.82rem;
        }
        table.zp-table th {
            background: #F7F8FC;
            color: #525E70;
            font-weight: 600;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid #E8EAF0;
            white-space: nowrap;
        }
        table.zp-table td {
            padding: 9px 12px;
            border-bottom: 1px solid #F0F2F6;
            color: #172033;
            vertical-align: middle;
        }
        table.zp-table tr:last-child td { border-bottom: none; }
        table.zp-table tr:hover td { background: #FAFBFD; }
        /* Pipeline stepper */
        .zp-step {
            background: #FFFFFF;
            border: 1px solid #E8EAF0;
            border-radius: 10px;
            padding: 0.8rem 0.75rem;
            text-align: center;
            height: 100%;
        }
        .zp-step-num {
            display: inline-block;
            width: 22px;
            height: 22px;
            line-height: 22px;
            border-radius: 999px;
            background: #EFEFFF;
            color: #635BFF;
            font-size: 0.72rem;
            font-weight: 700;
            margin-bottom: 0.35rem;
        }
        .zp-step-title {
            font-size: 0.76rem;
            font-weight: 700;
            color: #172033;
            margin-bottom: 0.18rem;
        }
        .zp-step-val {
            font-size: 0.92rem;
            font-weight: 700;
            color: #635BFF;
        }
        .zp-step-note {
            font-size: 0.69rem;
            color: #687386;
            margin-top: 0.15rem;
            line-height: 1.25;
        }
        /* Native container card border smoothing */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-color: #E8EAF0 !important;
            border-radius: 12px !important;
            background-color: #FFFFFF;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-kpi-label) {
            height: 100%;
        }
        .zp-kpi-badge-slot {
            min-height: 28px;
            margin: 0.1rem 0 0.25rem;
            display: flex;
            align-items: center;
        }
        /* Chart panels share one fixed height so panels in the same row end on the same line.
           Sized to fit the tallest panel: header + 300px chart + takeaway + data-table row. */
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-chart-title) {
            height: 600px;
            box-sizing: border-box;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-city-summary) {
            min-height: 282px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-segment-heading) {
            min-height: 420px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-action-title) {
            min-height: 254px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-bottom-line-title) {
            min-height: 132px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-city-summary) {
            min-height: 282px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-action-title) {
            min-height: 254px;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.zp-bottom-line-title) {
            min-height: 132px;
        }
        .zp-takeaway {
            min-height: 76px;
            box-sizing: border-box;
        }
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] {
            padding-top: 0.3rem;
        }
        /* Responsive tweaks for smaller screens */
        @media (max-width: 900px) {
            .block-container {
                padding-left: 1rem;
                padding-right: 1rem;
            }
            .zp-page-title { font-size: 1.38rem; }
            .zp-kpi-val { font-size: 1.32rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_fig(fig: go.Figure, height: int = 330, show_legend: bool = True) -> go.Figure:
    """Apply unified clean SaaS styling to every Plotly figure."""
    # A single chart height keeps two-column panels aligned across all pages.
    height = 300
    fig.update_layout(
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Inter, -apple-system, Segoe UI, sans-serif", size=12, color=TOKENS["text"]),
        margin=dict(l=16, r=16, t=18, b=28),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(size=11.5, color=TOKENS["text_muted"]),
            bgcolor="rgba(0,0,0,0)",
        ),
        hoverlabel=dict(
            bgcolor="#172033",
            bordercolor="#172033",
            font=dict(family="Inter, sans-serif", size=12, color="#FFFFFF"),
        ),
        xaxis=dict(
            showgrid=False,
            linecolor=TOKENS["border"],
            linewidth=1,
            tickfont=dict(color=TOKENS["text_muted"], size=11),
            title_font=dict(color=TOKENS["text_muted"], size=11.5),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#F0F2F6",
            gridwidth=1,
            zeroline=True,
            zerolinecolor=TOKENS["border_strong"],
            zerolinewidth=1,
            tickfont=dict(color=TOKENS["text_muted"], size=11),
            title_font=dict(color=TOKENS["text_muted"], size=11.5),
        ),
    )
    return fig


def render_html_table(df: pd.DataFrame, max_rows: int = 60, right_align: set[str] | None = None) -> None:
    """Render clean styled HTML table without pyarrow dependency."""
    disp = df.head(max_rows).copy()
    ra = right_align or set()
    thead = "".join(
        f"<th style='text-align:{'right' if c in ra else 'left'};'>{c}</th>"
        for c in disp.columns
    )
    rows_html = []
    for _, row in disp.iterrows():
        cells = "".join(
            f"<td style='text-align:{'right' if c in ra else 'left'};'>{row[c]}</td>"
            for c in disp.columns
        )
        rows_html.append(f"<tr>{cells}</tr>")
    st.markdown(
        f"<div class='zp-table-wrap'><table class='zp-table'><thead><tr>{thead}</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody></table></div>",
        unsafe_allow_html=True,
    )
    if len(df) > max_rows:
        st.caption(f"Showing first {max_rows:,} of {len(df):,} rows.")
