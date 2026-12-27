"""Zippto Night Owl — Midnight Delivery Intelligence (SaaS Multipage Shell).

Run locally:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from dashboard.bootstrap import ensure_dashboard_data
from dashboard.data_service import (
    ALL_EXP_GROUPS,
    ALL_HOUR_BANDS,
    ALL_TYPES,
    DEFAULT_END_DATE,
    DEFAULT_START_DATE,
    MAX_DATASET_DATE,
    MIN_DATASET_DATE,
    load_bundle,
)
from dashboard.design_system import inject_global_css
from dashboard.views import (
    v1_overview,
    v2_night_vs_day,
    v3_city_performance,
    v4_profitability,
    v5_customer_behaviour,
    v6_experiment,
    v7_data_quality,
    v8_recommendations,
    v9_data_explorer,
)

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="auto",  # collapsed on phones so the content is visible
)
inject_global_css()
st.logo(str(ROOT / "dashboard" / "assets" / "zippto_brand.svg"), size="large")

try:
    with st.spinner("Preparing the verified Zippto dataset on first launch..."):
        ensure_dashboard_data()
except Exception as exc:
    st.error("The dashboard could not prepare its analytics data. Check the deployment logs and dataset access.")
    st.exception(exc)
    st.stop()

bundle = load_bundle()
all_cities = bundle["cities"]

# Initialize persistent global filter state once
st.session_state.setdefault("g_date_range", (DEFAULT_START_DATE, DEFAULT_END_DATE))
st.session_state.setdefault("g_cities", list(all_cities))
st.session_state.setdefault("g_types", list(ALL_TYPES))
st.session_state.setdefault("g_bands", list(ALL_HOUR_BANDS))
st.session_state.setdefault("g_exp", list(ALL_EXP_GROUPS))

# Register clean 8-page SaaS navigation via st.navigation + st.Page
nav = st.navigation([
    st.Page(v1_overview.render, title="Overview", icon=":material/dashboard:", default=True),
    st.Page(v2_night_vs_day.render, title="Night vs Day", icon=":material/contrast:", url_path="night-vs-day"),
    st.Page(v3_city_performance.render, title="City Performance", icon=":material/location_city:", url_path="cities"),
    st.Page(v4_profitability.render, title="Profitability", icon=":material/account_balance_wallet:", url_path="profitability"),
    st.Page(v5_customer_behaviour.render, title="Customer Behaviour", icon=":material/group:", url_path="customers"),
    st.Page(v6_experiment.render, title="Free Delivery Experiment", icon=":material/science:", url_path="experiment"),
    st.Page(v7_data_quality.render, title="Data Quality", icon=":material/verified_user:", url_path="data-quality"),
    st.Page(v8_recommendations.render, title="Business Recommendations", icon=":material/lightbulb:", url_path="recommendations"),
    st.Page(v9_data_explorer.render, title="Explore the Data", icon=":material/table_view:", url_path="explore-data"),
])

# Keep the sidebar focused on page navigation and move the shared controls into
# the main canvas, where they are close to the charts and metrics they affect.
with st.sidebar:
    ps = bundle["ps"]
    recon = bundle["recon"]
    st.markdown(
        f"<div style='font-size:0.73rem;color:#687386;line-height:1.5;'>"
        f"<b>Coverage:</b> 3 Aug – 22 Nov 2026<br>"
        f"<b>Clean Orders:</b> {ps['delivered_orders_clean_16w']:,}<br>"
        f"<b>Audit Status:</b> <span style='color:#117A50;font-weight:600;'>{recon['passed']}/{recon['total_checks']} checks passed</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

st.markdown(
    "<div class='zp-filter-heading'>Explore the data</div>",
    unsafe_allow_html=True,
)
filter_cols = st.columns([1.05, 1.7, 1.0, 0.85], gap="small", vertical_alignment="bottom")
with filter_cols[0]:
    st.date_input(
        "Date range (IST)",
        min_value=MIN_DATASET_DATE,
        max_value=MAX_DATASET_DATE,
        format="DD/MM/YYYY",
        key="g_date_range",
        help="Default shows post-launch Weeks 9–16 (28 Sep – 22 Nov 2026).",
    )
with filter_cols[1]:
    st.multiselect("City", all_cities, key="g_cities")
with filter_cols[2]:
    st.multiselect(
        "Time of day",
        ALL_TYPES,
        key="g_types",
        help="Night = 12:00 AM–3:59 AM IST.",
    )
with filter_cols[3]:
    with st.popover("More filters", use_container_width=True):
        st.multiselect("Hour band (IST)", ALL_HOUR_BANDS, key="g_bands")
        st.multiselect(
            "Experiment group",
            ALL_EXP_GROUPS,
            key="g_exp",
            format_func=lambda g: "Free Delivery (₹0)" if g == "free_delivery" else "Control (₹25)",
        )

        def _reset_filters() -> None:
            st.session_state["g_date_range"] = (DEFAULT_START_DATE, DEFAULT_END_DATE)
            st.session_state["g_cities"] = list(all_cities)
            st.session_state["g_types"] = list(ALL_TYPES)
            st.session_state["g_bands"] = list(ALL_HOUR_BANDS)
            st.session_state["g_exp"] = list(ALL_EXP_GROUPS)

        st.button("Reset all filters", on_click=_reset_filters, width="stretch", icon=":material/restart_alt:")

nav.run()
