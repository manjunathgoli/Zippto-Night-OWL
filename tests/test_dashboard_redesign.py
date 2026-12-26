"""Automated AppTest & KPI reconciliation tests for the redesigned 8-page dashboard."""

from __future__ import annotations

import pytest
from pathlib import Path
from streamlit.testing.v1 import AppTest

from dashboard.data_service import (
    ALL_EXP_GROUPS,
    ALL_HOUR_BANDS,
    ALL_TYPES,
    DEFAULT_END_DATE,
    DEFAULT_START_DATE,
    compute_overhead_for_slice,
    filter_orders,
    load_bundle,
    summarize_orders,
)
from dashboard import bootstrap

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_cloud_first_launch_rejects_python_314_with_actionable_message(monkeypatch, tmp_path):
    monkeypatch.setattr(bootstrap, "READY_FILES", (tmp_path / "missing.parquet",))
    monkeypatch.setattr(bootstrap.sys, "version_info", (3, 14, 0))
    with pytest.raises(RuntimeError, match="verified on Python 3.12"):
        bootstrap.ensure_dashboard_data()


def test_app_shell_boots_cleanly():
    at = AppTest.from_file(str(REPO_ROOT / "dashboard" / "app.py"), default_timeout=60).run()
    assert len(at.exception) == 0, [e.message for e in at.exception]


@pytest.mark.parametrize(
    "module_name",
    [
        "dashboard.views.v1_overview",
        "dashboard.views.v2_night_vs_day",
        "dashboard.views.v3_city_performance",
        "dashboard.views.v4_profitability",
        "dashboard.views.v5_customer_behaviour",
        "dashboard.views.v6_experiment",
        "dashboard.views.v7_data_quality",
        "dashboard.views.v8_recommendations",
    ],
)
def test_every_page_renders_without_exception(module_name: str):
    code = (
        f"import sys; sys.path.insert(0, {str(REPO_ROOT)!r}); "
        f"import {module_name} as m; m.render()"
    )
    at = AppTest.from_string(code, default_timeout=60).run()
    assert len(at.exception) == 0, f"{module_name}: {[e.message for e in at.exception]}"


@pytest.mark.parametrize(
    "module_name",
    [
        "dashboard.views.v1_overview",
        "dashboard.views.v2_night_vs_day",
        "dashboard.views.v3_city_performance",
        "dashboard.views.v4_profitability",
        "dashboard.views.v5_customer_behaviour",
    ],
)
def test_empty_filter_state_is_graceful(module_name: str):
    code = (
        f"import sys; sys.path.insert(0, {str(REPO_ROOT)!r}); "
        "import streamlit as st; st.session_state['g_cities'] = []; "
        f"import {module_name} as m; m.render()"
    )
    at = AppTest.from_string(code, default_timeout=60).run()
    assert len(at.exception) == 0, f"{module_name} empty: {[e.message for e in at.exception]}"


def test_dashboard_kpis_match_duckdb_sql_exact():
    bundle = load_bundle()
    filters = {
        "date_range": (DEFAULT_START_DATE, DEFAULT_END_DATE),
        "cities": bundle["cities"],
        "order_types": ALL_TYPES,
        "hour_bands": ALL_HOUR_BANDS,
        "exp_groups": ALL_EXP_GROUPS,
    }
    df = filter_orders(bundle, filters)
    oh, fsn = compute_overhead_for_slice(df, bundle, filters)
    s_all = summarize_orders(df, oh)
    s_night = summarize_orders(df[df["is_night"]], oh)
    s_day = summarize_orders(df[~df["is_night"]], 0.0)

    assert s_all["orders"] == 173726
    assert s_night["orders"] == 29343
    assert s_day["orders"] == 144383
    assert len(fsn) == 896
    assert abs(s_night["cm"] - (-714893.05)) < 0.10
    assert abs(s_night["cm_per_order"] - (-24.36)) < 0.02
    assert abs(s_day["cm_per_order"] - 94.88) < 0.02
    assert abs(s_night["night_repeat_rate_pct"] - 85.72) < 0.02
    assert abs(s_night["refund_rate_pct"] - 2.72) < 0.02
    assert abs(s_night["on_time_pct"] - 80.31) < 0.02
