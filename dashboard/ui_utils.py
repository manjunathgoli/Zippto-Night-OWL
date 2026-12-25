"""Shared styling, formatting, and safe rendering helpers for the Streamlit dashboard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data_loader import AUDIT_DIR, REPORTS_DIR, load_processed_tables

# Cohesive BI color palette
PALETTE = {
    "navy": "#0F172A",
    "slate": "#475569",
    "muted": "#94A3B8",
    "border": "#E2E8F0",
    "bg": "#F8FAFC",
    "blue": "#2563EB",
    "violet": "#7C3AED",
    "emerald": "#059669",
    "crimson": "#DC2626",
    "amber": "#D97706",
    "sky": "#0EA5E9",
}

CITY_COLORS = {
    "Bengaluru": "#2563EB",
    "Mumbai": "#7C3AED",
    "Gurugram": "#D97706",
    "Hyderabad": "#DC2626",
}


def fmt_inr(val: float, decimals: int = 0) -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    if decimals == 0:
        return f"{sign}₹{av:,.0f}"
    return f"{sign}₹{av:,.{decimals}f}"


def fmt_inr_compact(val: float) -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 1e7:
        return f"{sign}₹{av / 1e7:.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av / 1e5:.2f} L"
    if av >= 1e3:
        return f"{sign}₹{av / 1e3:.1f} K"
    return f"{sign}₹{av:,.0f}"


def inject_css() -> None:
    st.markdown(
        """
        <style>
        .block-container {padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1400px;}
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.85rem 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
            height: 100%;
        }
        .kpi-label {
            font-size: 0.74rem;
            font-weight: 600;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 0.25rem;
        }
        .kpi-value {
            font-size: 1.45rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.74rem;
            color: #64748B;
            margin-top: 0.2rem;
        }
        .kpi-pos { color: #059669; font-weight: 600; }
        .kpi-neg { color: #DC2626; font-weight: 600; }
        .kpi-warn { color: #D97706; font-weight: 600; }
        .callout-box {
            background: #EFF6FF;
            border-left: 4px solid #2563EB;
            border-radius: 6px;
            padding: 0.75rem 1rem;
            margin: 0.6rem 0 1rem 0;
            font-size: 0.9rem;
            color: #1E293B;
        }
        .callout-warn {
            background: #FEF2F2;
            border-left: 4px solid #DC2626;
            border-radius: 6px;
            padding: 0.75rem 1rem;
            margin: 0.6rem 0 1rem 0;
            font-size: 0.9rem;
            color: #1E293B;
        }
        .badge-pass {
            background: #DCFCE7; color: #166534; padding: 2px 8px;
            border-radius: 999px; font-weight: 600; font-size: 0.75rem;
        }
        table.clean-tbl {
            width: 100%; border-collapse: collapse; font-size: 0.82rem;
            background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; overflow: hidden;
        }
        table.clean-tbl th {
            background: #F1F5F9; color: #0F172A; font-weight: 600;
            padding: 8px 10px; text-align: left; border-bottom: 1px solid #CBD5E1;
        }
        table.clean-tbl td {
            padding: 7px 10px; border-bottom: 1px solid #E2E8F0; color: #1E293B;
        }
        table.clean-tbl tr:hover td { background: #F8FAFC; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi(label: str, value: str, sub: str = "", tone: str = "") -> None:
    sub_cls = {"pos": "kpi-pos", "neg": "kpi-neg", "warn": "kpi-warn"}.get(tone, "")
    sub_html = f'<div class="kpi-sub {sub_cls}">{sub}</div>' if sub else ""
    st.markdown(
        f"""
        <div class="kpi-card">
          <div class="kpi-label">{label}</div>
          <div class="kpi-value">{value}</div>
          {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_html_table(df: pd.DataFrame, max_rows: int = 50) -> None:
    """Render a crisp HTML table (bypasses pyarrow DLL dependency on restricted Windows hosts)."""
    disp = df.head(max_rows).copy()
    html = disp.to_html(index=False, escape=True, classes="clean-tbl")
    st.markdown(f'<div style="overflow-x:auto;">{html}</div>', unsafe_allow_html=True)
    if len(df) > max_rows:
        st.caption(f"Showing first {max_rows:,} of {len(df):,} rows.")


def style_plotly(fig: go.Figure, height: int = 360, title: str = "") -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color=PALETTE["navy"])),
        height=height,
        template="plotly_white",
        margin=dict(l=40, r=20, t=48 if title else 24, b=40),
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color=PALETTE["navy"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


@st.cache_data(show_spinner=False)
def load_all_dashboard_data() -> Dict[str, Any]:
    tables = load_processed_tables()
    with open(AUDIT_DIR / "pipeline_summary.json", "r", encoding="utf-8") as fh:
        pipeline_summary = json.load(fh)
    dq_summary = pd.read_csv(AUDIT_DIR / "data_quality_summary.csv")
    city_audit = pd.read_csv(AUDIT_DIR / "city_mapping_audit.csv")
    with open(REPORTS_DIR / "unit_economics_results.json", "r", encoding="utf-8") as fh:
        ue = json.load(fh)
    with open(REPORTS_DIR / "experiment_results.json", "r", encoding="utf-8") as fh:
        exp = json.load(fh)
    with open(REPORTS_DIR / "forecast_results.json", "r", encoding="utf-8") as fh:
        fc = json.load(fh)
    with open(REPORTS_DIR / "reconciliation_audit.json", "r", encoding="utf-8") as fh:
        recon = json.load(fh)
    with open(REPORTS_DIR / "sql_results.json", "r", encoding="utf-8") as fh:
        sql_res = json.load(fh)
    return {
        "tables": tables,
        "pipeline_summary": pipeline_summary,
        "dq_summary": dq_summary,
        "city_audit": city_audit,
        "ue": ue,
        "exp": exp,
        "fc": fc,
        "recon": recon,
        "sql_res": sql_res,
    }
