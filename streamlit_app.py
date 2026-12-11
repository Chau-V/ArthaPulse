"""Streamlit Community Cloud & local Streamlit entrypoint for ArthaPulse."""

from __future__ import annotations

import time
import streamlit as st
import streamlit.components.v1 as components

from arthapulse.config import ASSET_CLASSES, TIMEFRAMES, UNIVERSES_BY_ASSET
from arthapulse.engine import run_radar
from arthapulse.renderer import render_dashboard_html

st.set_page_config(
    page_title="ArthaPulse — Smart Money & Institutional Radar",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container { padding-top: 0.75rem; padding-bottom: 0.5rem; padding-left: 1rem; padding-right: 1rem; max-width: 100%; }
      header[data-testid="stHeader"] { background: rgba(5,8,15,0.85); }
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
    )


if "cache_buster" not in st.session_state:
    st.session_state.cache_buster = 0

with st.sidebar:
    st.title("ArthaPulse Controls")
    st.caption("Phase 1: Cloud-Safe Automated Radar")
    asset_class = st.selectbox("Asset Class", list(ASSET_CLASSES), index=0)
    universe = st.selectbox("Universe", list(UNIVERSES_BY_ASSET[asset_class]), index=0)
    timeframe = st.selectbox("Timeframe", list(TIMEFRAMES), index=0)
    auto_refresh = st.toggle("Auto Refresh", value=False)
    interval_sec = st.number_input("Refresh Interval (sec)", min_value=30, max_value=900, value=90, step=15)
    if st.button("Refresh Now", use_container_width=True, type="primary"):
        st.session_state.cache_buster += 1
        st.rerun()
    st.divider()
    st.info("Phase 2 (Local): Connect Read-Only Kite MCP for live Futures OI/basis, Option Chain OI Heatmap, PCR & MCX.")
    st.caption("Built by Chau · Educational analysis, not investment advice.")

snapshot = cached_radar(asset_class, universe, timeframe, st.session_state.cache_buster)
html_doc = render_dashboard_html(snapshot, live_api_base="", embed_mode=True)

if hasattr(st, "iframe"):
    st.iframe(html_doc, height=1620)
else:
    components.html(html_doc, height=1620, scrolling=True)

if auto_refresh:
    time.sleep(int(interval_sec))
    st.session_state.cache_buster += 1
    st.rerun()
