"""Streamlit Community Cloud & local Streamlit entrypoint for ArthaPulse."""

from __future__ import annotations

import time
import streamlit as st
import streamlit.components.v1 as components

from arthapulse.config import ASSET_CLASSES, TIMEFRAMES, UNIVERSES_BY_ASSET
from arthapulse.engine import run_radar
from arthapulse.renderer import render_dashboard_html

st.set_page_config(
    page_title="ArthaPulse — Agentic Multi-Asset Quantitative Engine",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container, [data-testid="stMainBlockContainer"] { padding-top: 3.1rem !important; padding-bottom: 0.75rem; padding-left: 1rem; padding-right: 1rem; max-width: 100%; }
      header[data-testid="stHeader"] { background: rgba(5,8,15,0.92); height: 2.75rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=120, show_spinner="Scanning markets, causal SMC & institutional flows...")
def cached_radar(asset_class: str, universe: str, timeframe: str, cache_buster: int) -> dict:
    return run_radar(
        asset_class=asset_class,
        universe=universe,
        timeframe=timeframe,
        refresh_institutional=True,
        force_institutional=cache_buster > 0,
    )


if "cache_buster" not in st.session_state:
    st.session_state.cache_buster = 0
if "active_params" not in st.session_state:
    st.session_state.active_params = ("Equity Cash", "NIFTY 50", "1D")

with st.sidebar:
    st.title("ArthaPulse Controls")
    st.caption("Phase 1: Cloud-Safe Automated Radar")
    asset_class = st.selectbox("Asset Class", list(ASSET_CLASSES), index=0)
    universe = st.selectbox("Universe", list(UNIVERSES_BY_ASSET[asset_class]), index=0)
    timeframe = st.selectbox("Timeframe", list(TIMEFRAMES), index=0)
    refresh_mode = st.selectbox("Refresh Mode", ["Manual", "Auto"], index=0)
    interval_sec = st.number_input("Refresh Interval (sec)", min_value=30, max_value=900, value=90, step=15)

    selected_params = (asset_class, universe, timeframe)
    if refresh_mode == "Auto":
        st.session_state.active_params = selected_params
    elif selected_params != st.session_state.active_params:
        st.warning("Pending changes — click Refresh Now to apply.")

    if st.button("Refresh Now", use_container_width=True, type="primary"):
        st.session_state.active_params = selected_params
        st.session_state.cache_buster += 1
        st.rerun()
    st.divider()
    st.info("Phase 2 (Local): Connect Read-Only Kite MCP for live Futures OI/basis, Option Chain OI Heatmap, PCR & MCX.")
    st.caption("Built by Chau · Delayed Market Data · Educational analysis, not investment advice.")

act_asset, act_univ, act_tf = st.session_state.active_params
snapshot = cached_radar(act_asset, act_univ, act_tf, st.session_state.cache_buster)
html_doc = render_dashboard_html(snapshot, live_api_base="", embed_mode=True)

if hasattr(st, "iframe"):
    st.iframe(html_doc, height=1620)
else:
    components.html(html_doc, height=1620, scrolling=True)

if refresh_mode == "Auto":
    time.sleep(int(interval_sec))
    st.session_state.cache_buster += 1
    st.rerun()
