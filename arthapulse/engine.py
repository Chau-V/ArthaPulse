"""Core ArthaPulse orchestration engine powering all delivery surfaces."""

from __future__ import annotations

import json
import logging
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd

from . import __author__, __subtitle__, __title__, __version__
from .cache_utils import atomic_write_text
from .causal_smc import compute_causal_smc
from .config import (
    ASSET_CLASSES,
    BENCHMARKS,
    SNAPSHOT_CACHE_PATH,
    SNAPSHOT_MTF_CACHE_PATH,
    TIMEFRAMES,
    UNIVERSES_BY_ASSET,
)
from .data_loader import batch_download_ohlcv, fetch_benchmarks_and_sectors
from .institutional_feeds import get_institutional_context
from .quant_ml import (
    compute_21_sector_matrix,
    compute_displacement_curve,
    compute_dot_matrix,
    compute_exhaustion_badge,
    compute_mad_volume_zscore,
    compute_market_regime,
    extract_anomaly_features,
    score_isolation_forest,
)
from .universes import resolve_universe

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))


def _market_session_status() -> str:
    now = datetime.now(IST)
    if now.weekday() >= 5:
        return "WEEKEND CLOSED"
    hm = now.hour * 60 + now.minute
    if 9 * 60 <= hm < 9 * 60 + 15:
        return "PRE-OPEN CALL AUCTION"
    if 9 * 60 + 15 <= hm <= 15 * 60 + 30:
        return "NSE/BSE LIVE SESSION"
    if 15 * 60 + 30 < hm <= 16 * 60:
        return "POST-CLOSE SESSION"
    return "AFTER HOURS (EOD)"


def _build_candles_payload(df: pd.DataFrame, intraday: bool, limit: int = 120) -> list[dict[str, Any]]:
    if df is None or df.empty:
        return []
    sub = df.tail(limit)
    out = []
    for ts, r in sub.iterrows():
        t = int(ts.timestamp()) if (intraday and isinstance(ts, pd.Timestamp)) else (
            ts.strftime("%Y-%m-%d") if isinstance(ts, pd.Timestamp) else str(ts)
        )
        out.append(
            {
                "time": t,
                "open": round(float(r["open"]), 2),
                "high": round(float(r["high"]), 2),
                "low": round(float(r["low"]), 2),
                "close": round(float(r["close"]), 2),
                "volume": int(float(r.get("volume", 0) or 0)),
            }
        )
    return out


def _assemble_drilldown(
    symbol: str,
    yf_symbol: str,
    meta_info: dict[str, Any],
    inst_ctx: dict[str, Any],
    preloaded_dfs: dict[str, pd.DataFrame],
    bar_limit: int = 120,
) -> dict[str, Any]:
    """Assemble candlestick + causal market structure + sidebar metrics from available DataFrames."""
    tfs_out: dict[str, Any] = {}
    for tf in ("1D", "1H", "15m"):
        df = preloaded_dfs.get(tf)
        if df is None or df.empty:
            continue
        intraday = tf != "1D"
        swing_len = 4 if intraday else 5
        smc_res = compute_causal_smc(df, swing_length=swing_len, intraday=intraday)
        tfs_out[tf] = {
            "candles": _build_candles_payload(df, intraday=intraday, limit=bar_limit),
            "order_blocks": smc_res["order_blocks"],
            "fvgs": smc_res["fvgs"],
            "bos_events": smc_res["bos_events"],
            "liquidity_pools": smc_res["liquidity_pools"],
            "vwap_series": smc_res["vwap_series"],
            "vol_delta_series": smc_res["vol_delta_series"],
            "pdh": smc_res["pdh"],
            "pdl": smc_res["pdl"],
            "orh": smc_res["orh"],
            "orl": smc_res["orl"],
            "latest_vwap": smc_res["latest_vwap"],
            "latest_vol_delta": smc_res["latest_vol_delta"],
            "structure": smc_res["latest_structure"],
            "structure_label": smc_res["latest_structure_label"],
            "bias": smc_res["bias"],
            "nearest_ob": smc_res.get("nearest_ob"),
            "nearest_fvg": smc_res.get("nearest_fvg"),
            "nearest_liq": smc_res.get("nearest_liq"),
            "liq_status": smc_res["liq_status"],
            "st_dist_pct": smc_res["st_dist_pct"],
        }

    deliv = inst_ctx.get("delivery_by_symbol", {}).get(symbol, {})
    deals = inst_ctx.get("deals_by_symbol", {}).get(symbol, {})
    return {
        "symbol": symbol,
        "yf_symbol": yf_symbol,
        "display": meta_info.get("display", symbol),
        "sector": meta_info.get("sector", ""),
        "price": meta_info.get("price"),
        "change_pct": meta_info.get("change_pct"),
        "unit": meta_info.get("unit", "INR"),
        "mad_vol_z": meta_info.get("mad_vol_z", 0.0),
        "anomaly_score": meta_info.get("anomaly_score", 0),
        "climax_score": meta_info.get("climax_score", 0),
        "exhaustion_alert": meta_info.get("exhaustion_alert"),
        "delivery_pct": deliv.get("delivery_pct"),
        "delivery_delta": deliv.get("delivery_delta"),
        "turnover_cr": deliv.get("turnover_cr"),
        "deal_net_cr": deals.get("net_cr"),
        "deal_clients": deals.get("top_clients", []),
        "fii_net_cr": inst_ctx.get("fii_net_cr"),
        "dii_net_cr": inst_ctx.get("dii_net_cr"),
        "fii_idx_fut_long_pct": inst_ctx.get("fii_idx_fut_long_pct"),
        "timeframes": tfs_out,
    }


def build_symbol_drilldown(
    symbol: str,
    yf_symbol: str,
    meta_info: dict[str, Any],
    inst_ctx: dict[str, Any],
    preloaded_dfs: dict[str, pd.DataFrame] | None = None,
) -> dict[str, Any]:
    """Build 15m / 1H / 1D interactive candlestick + causal market structure + 4-section sidebar payload."""
    preloaded_dfs = dict(preloaded_dfs or {})
    for tf in ("1D", "1H", "15m"):
        if tf not in preloaded_dfs:
            fetched = batch_download_ohlcv([yf_symbol], timeframe=tf)
            if yf_symbol in fetched:
                preloaded_dfs[tf] = fetched[yf_symbol]
    return _assemble_drilldown(symbol, yf_symbol, meta_info, inst_ctx, preloaded_dfs, bar_limit=120)


def _compute_conviction_and_score(
    item: dict[str, Any],
    smc_res: dict[str, Any],
    sector_quad_map: dict[str, str],
) -> tuple[int, float, str]:
    """Compute signed radar score and 1-5 dot conviction."""
    chg = item["change_pct"]
    vol_z = item["mad_vol_z"]
    anom = item["anomaly_score"]
    s_dir = smc_res["latest_structure_dir"]
    deliv_pct = item.get("delivery_pct") or 0.0
    deliv_delta = item.get("delivery_delta") or 0.0
    sec_q = sector_quad_map.get(item["sector"], "Mixed")

    # Directional momentum + causal structure + institutional volume footprint
    dir_sign = 1 if (chg > 0.15 or (abs(chg) <= 0.15 and s_dir > 0)) else (-1 if (chg < -0.15 or s_dir < 0) else 0)
    if dir_sign == 0:
        dir_sign = 1 if item["displacement_curve"][-1] >= 0 else -1

    base_mag = abs(chg) * 8.5 + max(0.0, vol_z) * 7.5 + (anom / 100.0) * 18.0
    if s_dir == dir_sign:
        base_mag += 14.0
    if deliv_pct >= 50.0 and deliv_delta > 0:
        base_mag += 8.0
    if dir_sign > 0 and sec_q in ("Leading", "Improving"):
        base_mag += 7.0
    elif dir_sign < 0 and sec_q in ("Lagging", "Weakening"):
        base_mag += 7.0
    if item.get("deal_net_cr"):
        if (dir_sign > 0 and item["deal_net_cr"] > 0) or (dir_sign < 0 and item["deal_net_cr"] < 0):
            base_mag += 6.0

    # 1-5 dots
    conv = 1
    if base_mag >= 22:
        conv = 2
    if base_mag >= 35:
        conv = 3
    if base_mag >= 48:
        conv = 4
    if base_mag >= 64:
        conv = 5

    direction = "BULLISH" if dir_sign > 0 else "BEARISH"
    return conv, round(dir_sign * base_mag, 2), direction


def _analyze_instrument_task(
    task: tuple[
        dict[str, Any],
        pd.DataFrame | None,
        pd.DataFrame | None,
        bool,
        int,
        dict[str, Any],
        dict[str, Any],
        bool,
        Any,
    ],
) -> tuple[dict[str, Any], str] | None:
    """Compute causal structure, robust Z-scores, exhaustion & ML features for one instrument."""
    it, df_daily, df_active, intraday_mode, swing_len, deliv, deal, in_fno_ban, corp_action = task
    if df_active is None or len(df_active) < 15:
        df_active = df_daily
    if df_active is None or len(df_active) < 15:
        return None

    sym = it["symbol"]
    yfs = it["yf_symbol"]
    close_now = float(df_active["close"].iloc[-1])
    open_now = float(df_active["open"].iloc[-1])
    if intraday_mode and df_daily is not None and len(df_daily) >= 2:
        prev_close = (
            float(df_daily["close"].iloc[-2])
            if df_daily.index[-1].date() == df_active.index[-1].date()
            else float(df_daily["close"].iloc[-1])
        )
    else:
        prev_close = float(df_active["close"].iloc[-2]) if len(df_active) >= 2 else close_now
    chg_pct = round(((close_now / prev_close) - 1.0) * 100.0, 2) if prev_close > 0 else 0.0
    open_chg_pct = round(((close_now / open_now) - 1.0) * 100.0, 2) if open_now > 0 else chg_pct

    ts_str = ""
    last_ts = df_active.index[-1]
    if isinstance(last_ts, pd.Timestamp):
        ts_str = last_ts.strftime("%Y-%m-%d %H:%M") if intraday_mode else last_ts.strftime("%Y-%m-%d")

    smc_res = compute_causal_smc(df_active, swing_length=swing_len, intraday=intraday_mode)
    mad_z = compute_mad_volume_zscore(df_active["volume"], window=60)
    disp_curve = compute_displacement_curve(df_active, points=24)
    dots = compute_dot_matrix(df_active, bars=12)
    exh = (
        compute_exhaustion_badge(df_daily, sym, it.get("is_fno", False))
        if df_daily is not None and len(df_daily) >= 35
        else {"climax_score": 0, "stage": "not extended", "alert": None}
    )
    ml_feat = extract_anomaly_features(df_active, mad_z, deliv.get("delivery_delta", 0.0))
    latest_bos_dt = smc_res["bos_events"][-1]["date"] if smc_res["bos_events"] else ""

    item_dict = {
        "symbol": sym,
        "yf_symbol": yfs,
        "display": it["display"],
        "sector": it["sector"],
        "is_fno": it.get("is_fno", False),
        "unit": it.get("unit", "INR"),
        "price": round(close_now, 2),
        "change_pct": chg_pct,
        "open_chg_pct": open_chg_pct,
        "structure": smc_res["latest_structure"],
        "structure_label": smc_res["latest_structure_label"],
        "structure_dir": smc_res["latest_structure_dir"],
        "structure_date": latest_bos_dt,
        "st_dist_pct": smc_res["st_dist_pct"],
        "ob_dist_pct": smc_res["nearest_ob_pct"],
        "fvg_dist_pct": smc_res["nearest_fvg_pct"],
        "liq_dist_pct": smc_res["nearest_liq_pct"],
        "liq_status": smc_res["liq_status"],
        "mad_vol_z": mad_z,
        "delivery_pct": deliv.get("delivery_pct"),
        "delivery_delta": deliv.get("delivery_delta"),
        "turnover_cr": deliv.get("turnover_cr"),
        "deal_net_cr": deal.get("net_cr"),
        "climax_score": exh["climax_score"],
        "exhaustion_stage": exh["stage"],
        "exhaustion_alert": exh["alert"],
        "fno_ban": in_fno_ban,
        "corp_action": corp_action,
        "dot_matrix": dots,
        "displacement_curve": disp_curve,
        "_ml_features": ml_feat,
        "_smc": smc_res,
        "_daily_df": df_daily,
        "_active_df": df_active,
    }
    return item_dict, ts_str


def _execute_symbol_tasks(
    tasks: list[tuple[Any, ...]],
    max_workers: int | None = None,
    parallel_mode: str | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Run per-symbol feature & structure tasks via thread/process pool or sequential fallback."""
    if not tasks:
        return [], ""

    mode = (parallel_mode or os.environ.get("ARTHAPULSE_PARALLEL_MODE", "thread")).strip().lower()
    env_workers = os.environ.get("ARTHAPULSE_CPU_WORKERS")
    workers = max_workers if max_workers is not None else (
        int(env_workers) if env_workers and env_workers.isdigit() else min(4, max(2, os.cpu_count() or 2))
    )

    results: list[tuple[dict[str, Any], str] | None] = []
    if mode == "process" and workers > 1 and len(tasks) >= 8:
        try:
            with ProcessPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(_analyze_instrument_task, tasks))
        except Exception as exc:
            logger.debug("ProcessPoolExecutor fallback to threads: %s", exc)
            results = []

    if not results:
        if workers > 1 and len(tasks) >= 8 and mode != "serial":
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="quant-scan") as pool:
                results = list(pool.map(_analyze_instrument_task, tasks))
        else:
            results = [_analyze_instrument_task(t) for t in tasks]

    scanned: list[dict[str, Any]] = []
    last_bar_date = ""
    for res in results:
        if res is None:
            continue
        item_dict, ts_str = res
        scanned.append(item_dict)
        if ts_str > last_bar_date:
            last_bar_date = ts_str
    return scanned, last_bar_date


def run_radar(
    asset_class: str = "Equity Cash",
    universe: str = "NIFTY 50",
    timeframe: str = "1D",
    refresh_institutional: bool = True,
    force_institutional: bool = False,
    preload_intraday_modals: bool = True,
    drilldown_limit_each: int = 12,
    max_workers: int | None = None,
    parallel_mode: str | None = None,
) -> dict[str, Any]:
    """Run the complete ArthaPulse Phase 1 radar scan and return a JSON-safe snapshot."""
    if asset_class not in ASSET_CLASSES:
        asset_class = "Equity Cash"
    valid_universes = UNIVERSES_BY_ASSET[asset_class]
    if universe not in valid_universes:
        universe = valid_universes[0]
    if timeframe not in TIMEFRAMES:
        timeframe = "1D"

    # Fetch institutional context, benchmarks/sectors, and universe constituents concurrently
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="radar-io") as io_pool:
        f_inst = io_pool.submit(get_institutional_context, refresh_institutional, force_institutional)
        f_bench = io_pool.submit(fetch_benchmarks_and_sectors, timeframe)
        f_univ = io_pool.submit(resolve_universe, asset_class, universe, True)
        inst_ctx = f_inst.result()
        bench_sec = f_bench.result()
        instruments = f_univ.result()

    # 1. Market Regime (NIFTY with NIFTYBEES proxy + India VIX)
    vix_val = (inst_ctx.get("india_vix") or {}).get("value")
    nifty_daily = bench_sec["daily_benchmarks"].get("^NSEI")
    niftybees_daily = bench_sec["daily_benchmarks"].get("NIFTYBEES.NS")
    regime_read = (
        compute_market_regime(nifty_daily, name="NIFTY", proxy_df=niftybees_daily, vix_val=vix_val)
        if nifty_daily is not None
        else {
            "label": "Unavailable",
            "risk_score": 50,
            "exposure_ceiling_pct": 50,
            "max_new_positions": 2,
            "stance": "Market data pending",
            "dd_d25": 0,
            "dd_d5": 0,
            "ftd_state": "unknown",
            "volume_mode": "price-only",
            "volume_source": "none",
            "as_of": "",
        }
    )

    # 2. Universe OHLCV (daily for structure/exhaustion + active timeframe concurrently if intraday)
    yf_syms = [it["yf_symbol"] for it in instruments]
    if timeframe == "1D":
        daily_map = batch_download_ohlcv(yf_syms, timeframe="1D", period_override="1y")
        tf_map = daily_map
    else:
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="ohlcv-tf") as dl_pool:
            f_daily = dl_pool.submit(batch_download_ohlcv, yf_syms, "1D", "1y")
            f_tf = dl_pool.submit(batch_download_ohlcv, yf_syms, timeframe)
            daily_map = f_daily.result()
            tf_map = f_tf.result()

    deliv_map = inst_ctx.get("delivery_by_symbol", {})
    deals_map = inst_ctx.get("deals_by_symbol", {})
    ban_set = set(inst_ctx.get("fno_ban_list", []))
    corp_map = {c["symbol"]: c for c in inst_ctx.get("corporate_actions", []) if c.get("symbol")}

    intraday_mode = timeframe != "1D"
    swing_len = 4 if intraday_mode else 5

    tasks = []
    for it in instruments:
        sym = it["symbol"]
        yfs = it["yf_symbol"]
        df_daily = daily_map.get(yfs)
        df_active = tf_map.get(yfs) if timeframe != "1D" else df_daily
        tasks.append((
            it,
            df_daily,
            df_active,
            intraday_mode,
            swing_len,
            deliv_map.get(sym, {}),
            deals_map.get(sym, {}),
            sym in ban_set,
            corp_map.get(sym),
        ))

    scanned, last_bar_date = _execute_symbol_tasks(
        tasks, max_workers=max_workers, parallel_mode=parallel_mode
    )

    # 3. Cross-sectional IsolationForest Anomaly Scoring
    score_isolation_forest(scanned)

    # 4. Compute preliminary direction for sector breadth & 21-sector RRG matrix
    for it in scanned:
        it["direction"] = "BULLISH" if it["change_pct"] >= 0 else "BEARISH"
        it["signed_score"] = round(it["change_pct"] * 10.0 + it["mad_vol_z"] * 6.0, 1)

    sector_matrix = compute_21_sector_matrix(
        sector_dfs=bench_sec["sector_dfs"],
        bench_df=nifty_daily,
        stock_items=scanned,
    )
    sector_quad_map = {s["key"]: s["quadrant"] for s in sector_matrix["sectors"]}

    # 5. Final conviction & signed radar score
    for it in scanned:
        conv, signed_score, direction = _compute_conviction_and_score(it, it["_smc"], sector_quad_map)
        it["conviction"] = conv
        it["signed_score"] = signed_score
        it["direction"] = direction

    # Re-evaluate sector bull/bear counts with final conviction direction
    for s in sector_matrix["sectors"]:
        members = [it for it in scanned if it["sector"] == s["key"]]
        if members:
            b_cnt = sum(1 for m in members if m["direction"] == "BULLISH")
            s["bull_count"] = b_cnt
            s["bear_count"] = len(members) - b_cnt
            s["breadth_pct"] = round(100.0 * b_cnt / len(members), 1)

    bullish_sorted = sorted(
        [it for it in scanned if it["direction"] == "BULLISH"],
        key=lambda x: x["signed_score"],
        reverse=True,
    )
    bearish_sorted = sorted(
        [it for it in scanned if it["direction"] == "BEARISH"],
        key=lambda x: x["signed_score"],
    )

    bullish_cards = bullish_sorted[:drilldown_limit_each]
    bearish_cards = bearish_sorted[:drilldown_limit_each]
    for i, c in enumerate(bullish_cards, 1):
        c["rank"] = f"{i:02d}"
    for i, c in enumerate(bearish_cards, 1):
        c["rank"] = f"{i:02d}"

    # Batch-prefetch 1H and 15m bars cleanly for benchmarks + cards when preload_intraday_modals=True
    # (used by Streamlit / GitHub Pages / Jupyter); live serve_engine.py keeps preload_intraday_modals=False
    # and fetches 1H/15m on demand via /api/drilldown.
    all_sorted_cards = bullish_sorted + bearish_sorted
    if preload_intraday_modals:
        top_modal_cards = all_sorted_cards if len(all_sorted_cards) <= 55 else (bullish_cards + bearish_cards)
        modal_yfs = list(dict.fromkeys([b["yf"] for b in BENCHMARKS] + [c["yf_symbol"] for c in top_modal_cards]))
        modal_1h = batch_download_ohlcv(modal_yfs, timeframe="1H") if timeframe != "1H" else tf_map
        modal_15m = batch_download_ohlcv(modal_yfs, timeframe="15m") if timeframe != "15m" else tf_map
    else:
        top_modal_cards = bullish_cards + bearish_cards
        modal_1h = tf_map if timeframe == "1H" else {}
        modal_15m = tf_map if timeframe == "15m" else {}

    # 6. Benchmarks Strip Cards + Drilldowns
    benchmark_cards: list[dict[str, Any]] = []
    drilldowns: dict[str, Any] = {}
    for b in BENCHMARKS:
        bdf_daily = bench_sec["daily_benchmarks"].get(b["yf"])
        bdf_tf = bench_sec["tf_benchmarks"].get(b["yf"])
        if bdf_tf is None or bdf_tf.empty:
            bdf_tf = bdf_daily
        if bdf_tf is None or len(bdf_tf) < 15:
            continue
        price_now = float(bdf_tf["close"].iloc[-1])
        prev_c = (
            float(bdf_daily["close"].iloc[-2])
            if (bdf_daily is not None and len(bdf_daily) >= 2 and intraday_mode)
            else float(bdf_tf["close"].iloc[-2])
        )
        chg = round(((price_now / prev_c) - 1.0) * 100.0, 2) if prev_c > 0 else 0.0
        bsmc = compute_causal_smc(bdf_tf, swing_length=swing_len, intraday=intraday_mode)
        b_disp = compute_displacement_curve(bdf_tf, points=24)
        binfo = {
            "symbol": b["key"],
            "yf_symbol": b["yf"],
            "display": b["label"],
            "sector": "INDEX",
            "price": round(price_now, 2),
            "change_pct": chg,
            "unit": "PTS",
            "structure": bsmc["latest_structure"],
            "structure_dir": bsmc["latest_structure_dir"],
            "ob_dist_pct": bsmc["nearest_ob_pct"],
            "fvg_dist_pct": bsmc["nearest_fvg_pct"],
            "liq_status": bsmc["liq_status"],
            "displacement_curve": b_disp,
            "mad_vol_z": 0.0,
            "anomaly_score": 0,
            "climax_score": 0,
        }
        benchmark_cards.append(binfo)
        pre_b = {"1D": bdf_daily} if bdf_daily is not None else {}
        if b["yf"] in modal_1h:
            pre_b["1H"] = modal_1h[b["yf"]]
        if b["yf"] in modal_15m:
            pre_b["15m"] = modal_15m[b["yf"]]
        if timeframe in ("1H", "15m") and bdf_tf is not None:
            pre_b[timeframe] = bdf_tf
        drilldowns[b["key"]] = _assemble_drilldown(b["key"], b["yf"], binfo, inst_ctx, pre_b, bar_limit=120)

    top_displayed_syms = {c["symbol"] for c in (bullish_cards + bearish_cards)}
    for c in top_modal_cards:
        pre: dict[str, pd.DataFrame] = {}
        if c.get("_daily_df") is not None:
            pre["1D"] = c["_daily_df"]
        if c["yf_symbol"] in modal_1h:
            pre["1H"] = modal_1h[c["yf_symbol"]]
        if c["yf_symbol"] in modal_15m:
            pre["15m"] = modal_15m[c["yf_symbol"]]
        if pre:
            lim = 120 if c["symbol"] in top_displayed_syms else 90
            drilldowns[c["symbol"]] = _assemble_drilldown(c["symbol"], c["yf_symbol"], c, inst_ctx, pre, bar_limit=lim)

    # Strip internal DataFrames/features before serialization
    def _clean_card(c: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in c.items() if not k.startswith("_")}

    bullish_clean = [_clean_card(c) for c in bullish_cards]
    bearish_clean = [_clean_card(c) for c in bearish_cards]

    # Options summary card when asset_class == Options
    options_summary = {
        "mode": "Cloud Automated Institutional F&O Flows",
        "phase2_note": "Connect Phase 2 Read-Only Kite MCP locally for live strike-wise Option Chain OI Heatmap, PCR & Max Pain.",
        "fii_idx_call_net": inst_ctx.get("fii_idx_call_net"),
        "fii_idx_put_net": inst_ctx.get("fii_idx_put_net"),
        "fii_idx_fut_long_pct": inst_ctx.get("fii_idx_fut_long_pct"),
        "nsdl_derivatives": (inst_ctx.get("nsdl_fpi") or {}).get("derivatives", {}),
    }

    snapshot = {
        "meta": {
            "title": __title__,
            "subtitle": __subtitle__,
            "author": __author__,
            "version": __version__,
            "asset_class": asset_class,
            "universe": universe,
            "timeframe": timeframe,
            "available_asset_classes": list(ASSET_CLASSES),
            "universes_by_asset": {k: list(v) for k, v in UNIVERSES_BY_ASSET.items()},
            "available_timeframes": list(TIMEFRAMES),
            "data_source": "yfinance + Automated Flows",
            "generated_at": datetime.now(IST).strftime("%d %b %Y, %H:%M IST"),
            "last_bar_date": last_bar_date or datetime.now(IST).strftime("%Y-%m-%d"),
            "market_status": _market_session_status(),
        },
        "regime": regime_read,
        "benchmarks": benchmark_cards,
        "institutional": {
            "cash_date": inst_ctx.get("cash_date"),
            "fii_net_cr": inst_ctx.get("fii_net_cr"),
            "dii_net_cr": inst_ctx.get("dii_net_cr"),
            "dii_absorption_pct": inst_ctx.get("dii_absorption_pct"),
            "fii_streak_days": inst_ctx.get("fii_streak_days"),
            "fii_streak_dir": inst_ctx.get("fii_streak_dir"),
            "fii_20d_net_cr": inst_ctx.get("fii_20d_net_cr"),
            "dii_20d_net_cr": inst_ctx.get("dii_20d_net_cr"),
            "usdinr": inst_ctx.get("usdinr"),
            "oi_date": inst_ctx.get("oi_date"),
            "fii_idx_fut_long_pct": inst_ctx.get("fii_idx_fut_long_pct"),
            "fii_idx_fut_dod_pp": inst_ctx.get("fii_idx_fut_dod_pp"),
            "fii_idx_fut_net": inst_ctx.get("fii_idx_fut_net"),
            "fii_idx_call_net": inst_ctx.get("fii_idx_call_net"),
            "fii_idx_put_net": inst_ctx.get("fii_idx_put_net"),
            "client_idx_fut_long_pct": inst_ctx.get("client_idx_fut_long_pct"),
            "oi_flag": inst_ctx.get("oi_flag"),
            "delivery_date": inst_ctx.get("delivery_date"),
            "india_vix": inst_ctx.get("india_vix"),
            "fno_ban_list": inst_ctx.get("fno_ban_list", []),
            "recent_deals": inst_ctx.get("recent_deals", []),
            "nsdl_derivatives": (inst_ctx.get("nsdl_fpi") or {}).get("derivatives", {}),
        },
        "options_summary": options_summary,
        "counts": {
            "total_scanned": len(scanned),
            "bullish_count": len(bullish_sorted),
            "bearish_count": len(bearish_sorted),
            "anomalies_count": sum(1 for x in scanned if x.get("is_anomaly")),
            "exhaustion_alerts_count": sum(1 for x in scanned if x.get("exhaustion_alert")),
        },
        "sector_matrix": sector_matrix,
        "flow_centerpiece": {
            "bullish_cards": bullish_clean,
            "bearish_cards": bearish_clean,
            "curves": [
                {
                    "symbol": c["symbol"],
                    "display": c["display"],
                    "sector": c["sector"],
                    "price": c["price"],
                    "change_pct": c["change_pct"],
                    "open_chg_pct": c.get("open_chg_pct", c["change_pct"]),
                    "direction": c["direction"],
                    "displacement": round(c["displacement_curve"][-1], 2) if c["displacement_curve"] else 0.0,
                    "structure": c["structure"],
                    "structure_date": c.get("structure_date", ""),
                    "mad_vol_z": c["mad_vol_z"],
                    "delivery_pct": c.get("delivery_pct"),
                    "points": c["displacement_curve"],
                }
                for c in (bullish_sorted + bearish_sorted)
            ],
            "benchmark_curves": [
                {
                    "symbol": b["symbol"],
                    "points": b.get("displacement_curve", []),
                    "change_pct": b["change_pct"],
                }
                for b in benchmark_cards
            ],
            "spine_bars": {
                "bull_scores": [round(abs(c["signed_score"]), 1) for c in bullish_sorted[:45]],
                "bull_symbols": [c["symbol"] for c in bullish_sorted[:45]],
                "bear_scores": [round(abs(c["signed_score"]), 1) for c in bearish_sorted[:45]],
                "bear_symbols": [c["symbol"] for c in bearish_sorted[:45]],
            },
        },
        "drilldowns": drilldowns,
    }

    try:
        serialized = json.dumps(snapshot, ensure_ascii=False)
        atomic_write_text(SNAPSHOT_CACHE_PATH, serialized, encoding="utf-8")
        if preload_intraday_modals:
            atomic_write_text(SNAPSHOT_MTF_CACHE_PATH, serialized, encoding="utf-8")
    except Exception as exc:
        logger.debug("Snapshot cache write skipped: %s", exc)

    return snapshot
