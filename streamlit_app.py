"""Streamlit Community Cloud & local Streamlit entrypoint for ArthaPulse."""

from __future__ import annotations

from html import escape
import time

import streamlit as st
import streamlit.components.v1 as components

from arthapulse.cache_utils import atomic_read_json
from arthapulse.config import ASSET_CLASSES, SNAPSHOT_MTF_CACHE_PATH, TIMEFRAMES, UNIVERSES_BY_ASSET
from arthapulse.engine import run_radar
from arthapulse.renderer import render_engine_html

st.set_page_config(
    page_title="ArthaPulse — Agentic Multi-Asset Quantitative Engine",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      [data-testid="stSidebar"], [data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"] {
        display: none !important;
      }
      .block-container, [data-testid="stMainBlockContainer"] {
        padding-top: 2.8rem !important;
        padding-bottom: 0.75rem;
        padding-left: 1rem;
        padding-right: 1rem;
        max-width: 1620px;
      }
      header[data-testid="stHeader"] {
        background: rgba(5,8,15,0.92);
        height: 2.6rem;
      }
      div[data-testid="stVerticalBlockBorderWrapper"] {
        background: linear-gradient(180deg, rgba(12,19,32,0.96), rgba(8,12,21,0.96));
        border: 1px solid rgba(148,163,184,0.16) !important;
        border-radius: 12px !important;
        padding: 0.75rem 1rem 0.65rem !important;
        margin-bottom: 0.35rem !important;
        box-shadow: 0 10px 30px rgba(0,0,0,0.45);
      }
      div[data-testid="stButton"] > button[kind="primary"] {
        background: linear-gradient(135deg, rgba(16,185,129,0.32), rgba(6,182,212,0.26));
        border: 1px solid rgba(52,211,153,0.6);
        color: #ecfdf5;
        font-weight: 600;
        height: 38px;
        border-radius: 8px;
      }
      div[data-testid="stButton"] > button[kind="primary"]:hover {
        border-color: #22d3ee;
        background: linear-gradient(135deg, rgba(16,185,129,0.45), rgba(6,182,212,0.38));
      }
      div[data-testid="stButton"] > button[kind="secondary"] {
        background: linear-gradient(135deg, rgba(139,92,246,0.26), rgba(6,182,212,0.22));
        border: 1px solid rgba(139,92,246,0.5);
        color: #e2e8f0;
        font-weight: 600;
        height: 38px;
        border-radius: 8px;
      }
      div[data-testid="stButton"] > button[kind="secondary"]:hover {
        border-color: #22d3ee;
        background: linear-gradient(135deg, rgba(139,92,246,0.4), rgba(6,182,212,0.34));
      }
      .ap-hdr {
        display: flex; align-items: center; justify-content: space-between;
        flex-wrap: wrap; gap: 10px 18px; width: 100%; margin-bottom: 4px;
      }
      .ap-brand-row { display: flex; align-items: center; gap: 10px; }
      .ap-dot {
        width: 12px; height: 12px; border-radius: 50%;
        background: #34d399; box-shadow: 0 0 14px #34d399;
      }
      .ap-title {
        font-size: 25px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.15;
        background: linear-gradient(90deg, #f8fafc, #34d399, #38bdf8);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      }
      .ap-pills {
        display: flex; align-items: center; justify-content: flex-end;
        gap: 9px; flex-wrap: wrap; margin-left: auto;
      }
      .ap-pill {
        display: inline-flex; align-items: center;
        padding: 5px 12px; border-radius: 999px;
        font-size: 11px; font-weight: 600; font-family: 'JetBrains Mono', monospace;
        border: 1px solid rgba(148,163,184,0.22); background: rgba(15,23,42,0.85); color: #e2e8f0;
      }
      .ap-pill-bull { color: #34d399; border-color: rgba(16,185,129,0.45); background: rgba(16,185,129,0.12); }
      .ap-pill-bear { color: #f87171; border-color: rgba(239,68,68,0.45); background: rgba(239,68,68,0.12); }
      .ap-pill-amber { color: #fbbf24; border-color: rgba(245,158,11,0.45); background: rgba(245,158,11,0.12); }
      .ap-sub {
        font-size: 13.5px; color: #94a3b8; line-height: 1.45;
        padding-bottom: 10px; margin-bottom: 10px;
        border-bottom: 1px solid rgba(148,163,184,0.12);
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def _try_load_warmup(asset_class: str, universe: str, timeframe: str) -> dict | None:
    """Return Streamlit's multi-TF disk-cached snapshot (< 30 min old) when matching the requested slice."""
    if not SNAPSHOT_MTF_CACHE_PATH.exists():
        return None
    try:
        if time.time() - SNAPSHOT_MTF_CACHE_PATH.stat().st_mtime >= 1800:
            return None
        snap = atomic_read_json(SNAPSHOT_MTF_CACHE_PATH)
        m = snap.get("meta", {})
        if (
            m.get("asset_class") == asset_class
            and m.get("universe") == universe
            and m.get("timeframe") == timeframe
        ):
            d_vals = list((snap.get("drilldowns") or {}).values())
            if any(len((d.get("timeframes") or {})) >= 2 for d in d_vals[:5]):
                return snap
    except Exception:
        return None
    return None


@st.cache_data(ttl=180, show_spinner="Scanning markets, causal market structure & institutional flows...")
def cached_radar(asset_class: str, universe: str, timeframe: str, cache_buster: int) -> dict:
    if cache_buster == 0:
        warm = _try_load_warmup(asset_class, universe, timeframe)
        if warm is not None:
            return warm
    return run_radar(
        asset_class=asset_class,
        universe=universe,
        timeframe=timeframe,
        refresh_institutional=True,
        force_institutional=False,
        preload_intraday_modals=True,
    )


if "cache_buster" not in st.session_state:
    st.session_state.cache_buster = 0
if "replay_nonce" not in st.session_state:
    st.session_state.replay_nonce = 0
if "active_params" not in st.session_state:
    st.session_state.active_params = ("Equity Cash", "NIFTY 50", "1D")
if "active_refresh_mode" not in st.session_state:
    st.session_state.active_refresh_mode = "Manual"
if "active_interval" not in st.session_state:
    st.session_state.active_interval = 60


def _build_header_html(snapshot: dict) -> str:
    meta = snapshot.get("meta", {})
    reg = snapshot.get("regime", {})
    inst = snapshot.get("institutional", {})
    reg_score = reg.get("risk_score", 0)
    reg_cls = "ap-pill-bull" if reg_score <= 35 else ("ap-pill-bear" if reg_score >= 60 else "ap-pill-amber")
    reg_text = (
        f"REGIME: {str(reg.get('label', 'NEUTRAL')).upper()} "
        f"({reg_score}/100 · {reg.get('exposure_ceiling_pct', 50)}% CAP)"
    )
    vix = inst.get("india_vix") or {}
    if vix.get("value") is not None:
        chg = vix.get("change", 0) or 0
        vix_text = f"INDIA VIX: {vix['value']} ({'+' if chg >= 0 else ''}{chg})"
    else:
        vix_text = "INDIA VIX: N/A"
    sess_text = f"{meta.get('market_status', 'SESSION')} · {meta.get('generated_at', '')}"
    sub_text = meta.get("subtitle", "")
    return (
        f'<div class="ap-hdr">'
        f'  <div class="ap-brand-row"><span class="ap-dot"></span>'
        f'    <span class="ap-title">{escape(str(meta.get("title", "ArthaPulse")))}</span></div>'
        f'  <div class="ap-pills">'
        f'    <span class="ap-pill {reg_cls}">{escape(reg_text)}</span>'
        f'    <span class="ap-pill ap-pill-amber">{escape(vix_text)}</span>'
        f'    <span class="ap-pill">{escape(sess_text)}</span>'
        f'  </div>'
        f'</div>'
        f'<div class="ap-sub">{escape(str(sub_text))}</div>'
    )


def _render_app_body() -> None:
    act_asset, act_univ, act_tf = st.session_state.active_params
    auto_tick = (
        int(time.time() // max(15, st.session_state.active_interval))
        if st.session_state.active_refresh_mode == "Auto"
        else 0
    )
    snapshot = cached_radar(act_asset, act_univ, act_tf, st.session_state.cache_buster + auto_tick)

    with st.container(border=True):
        st.markdown(_build_header_html(snapshot), unsafe_allow_html=True)

        c1, c2, c3, c4, c5, c6, c7 = st.columns(
            [1.3, 1.75, 0.8, 0.9, 0.78, 1.25, 1.45],
            vertical_alignment="bottom",
        )
        with c1:
            asset_class = st.selectbox("ASSET CLASS", list(ASSET_CLASSES), index=0)
        with c2:
            universe = st.selectbox(
                "UNIVERSE",
                list(UNIVERSES_BY_ASSET[asset_class]),
                index=0,
                key=f"univ_{asset_class}",
            )
        with c3:
            timeframe = st.selectbox("TIMEFRAME", list(TIMEFRAMES), index=0)
        with c4:
            refresh_mode = st.selectbox("REFRESH", ["Manual", "Auto"], index=0)
        with c5:
            interval_sec = st.number_input("SEC", min_value=15, max_value=900, value=60, step=15)
        with c6:
            apply_clicked = st.button("Apply & Refresh", use_container_width=True, type="primary")
        with c7:
            replay_clicked = st.button("Replay Flow Animation", use_container_width=True, type="secondary")

        selected_params = (asset_class, universe, timeframe)
        pending = (
            selected_params != st.session_state.active_params
            or refresh_mode != st.session_state.active_refresh_mode
            or int(interval_sec) != st.session_state.active_interval
        )

        if apply_clicked:
            st.session_state.active_params = selected_params
            st.session_state.active_refresh_mode = refresh_mode
            st.session_state.active_interval = int(interval_sec)
            st.session_state.cache_buster += 1
            st.rerun()

        if replay_clicked:
            st.session_state.replay_nonce += 1

        if pending:
            st.caption(
                ":orange[Pending changes — click **Apply & Refresh** to update the radar view and refresh mode.]"
            )
        elif st.session_state.active_refresh_mode == "Auto":
            st.caption(
                f":green[Auto-refresh active every **{st.session_state.active_interval}s** · Active: "
                f"{act_asset} · {act_univ} · {act_tf}]"
            )

    html_doc = (
        render_engine_html(snapshot, live_api_base="", embed_mode=True)
        + f"\n<!-- replay:{st.session_state.replay_nonce} -->"
    )
    if hasattr(st, "iframe"):
        st.iframe(html_doc, height="content")
    else:
        components.html(html_doc, height=1880, scrolling=False)


run_every = st.session_state.active_interval if st.session_state.active_refresh_mode == "Auto" else None
if hasattr(st, "fragment"):
    st.fragment(run_every=run_every)(_render_app_body)()
else:
    _render_app_body()
    if st.session_state.active_refresh_mode == "Auto":
        time.sleep(int(st.session_state.active_interval))
        st.session_state.cache_buster += 1
        st.rerun()
