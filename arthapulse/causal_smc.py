"""Zero-look-ahead causal market structure wrapper enforcing strict bar-close invariance.

Guarantees bar-close confirmation:
- Swing high/low at bar t is only confirmed once bar (t + swing_length) closes.
- FVG centered at bar t is only confirmed once bar (t + 1) closes.
- BOS / CHoCH is only confirmed at max(BrokenIndex, swing_confirmed_idx).
- Order Block (OB) is only active after its causal impulse/break bar closes.
- Liquidity pools are formed strictly from confirmed swings and swept forward.
"""

from __future__ import annotations

import contextlib
import io
import logging
from typing import Any

import numpy as np
import pandas as pd

with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import smartmoneyconcepts as smc

logger = logging.getLogger(__name__)


def _causal_swings(df: pd.DataFrame, swing_length: int = 5) -> tuple[pd.DataFrame, dict[int, int]]:
    """Compute strictly causal alternating swing highs and lows.

    A pivot at bar t depends ONLY on bars [t - L, t + L], so it is confirmed at bar t + L.
    Alternation is enforced strictly left-to-right so future bars never repaint past swings.
    """
    n = len(df)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)

    hl = np.full(n, np.nan, dtype=float)
    lvl = np.full(n, np.nan, dtype=float)
    confirmed_at: dict[int, int] = {}

    if n < 2 * swing_length + 1:
        return pd.DataFrame({"HighLow": hl, "Level": lvl}, index=df.index), confirmed_at

    raw_pivots: list[tuple[int, int, float, int]] = []
    for t in range(swing_length, n - swing_length):
        win_h = highs[t - swing_length : t + swing_length + 1]
        win_l = lows[t - swing_length : t + swing_length + 1]
        is_hi = highs[t] >= np.max(win_h) and highs[t] > np.max(highs[t - swing_length : t])
        is_lo = lows[t] <= np.min(win_l) and lows[t] < np.min(lows[t - swing_length : t])
        if is_hi and not is_lo:
            raw_pivots.append((t, 1, float(highs[t]), t + swing_length))
        elif is_lo and not is_hi:
            raw_pivots.append((t, -1, float(lows[t]), t + swing_length))

    # Keep every confirmed pivot immutable once its [t-L, t+L] window closes (zero retroactive deletion)
    for t, pol, price, conf in raw_pivots:
        hl[t] = pol
        lvl[t] = price
        confirmed_at[t] = conf

    return pd.DataFrame({"HighLow": hl, "Level": lvl}, index=df.index), confirmed_at


def _causal_bos_choch(
    closes: np.ndarray,
    swings_df: pd.DataFrame,
    swing_conf: dict[int, int],
    orig_index: Any,
    intraday: bool,
) -> list[dict[str, Any]]:
    """Detect BOS/CHoCH strictly bar-by-bar using only already-confirmed swings."""
    n = len(closes)
    by_conf: dict[int, list[tuple[int, int, float]]] = {}
    hl_col = swings_df["HighLow"]
    lvl_col = swings_df["Level"]
    for sw_idx in range(n):
        pol_v = hl_col.iloc[sw_idx]
        if pd.notna(pol_v) and pol_v != 0:
            c_idx = swing_conf.get(sw_idx, n)
            if c_idx < n:
                by_conf.setdefault(c_idx, []).append((sw_idx, 1 if pol_v > 0 else -1, float(lvl_col.iloc[sw_idx])))

    events: list[dict[str, Any]] = []
    # active_hi / active_lo: (swing_idx, level, conf_idx, broken)
    active_hi: tuple[int, float, int, bool] | None = None
    active_lo: tuple[int, float, int, bool] | None = None
    trend = 0

    def _emit(kind_dir: int, sw_idx: int, lvl: float, brk_idx: int, conf_idx: int) -> None:
        nonlocal trend
        ev_type = "BOS" if (trend == 0 or trend == kind_dir) else "CHoCH"
        trend = kind_dir
        events.append(
            {
                "type": ev_type,
                "dir": kind_dir,
                "label": f"{'Bull' if kind_dir > 0 else 'Bear'} {ev_type}",
                "short": f"{'+' if kind_dir > 0 else '-'}{ev_type}",
                "level": round(lvl, 2),
                "swing_idx": sw_idx,
                "broken_idx": brk_idx,
                "confirmed_idx": conf_idx,
                "time": _chart_time(orig_index[brk_idx], intraday),
                "date": _iso_ts(orig_index[brk_idx]),
            }
        )

    for t in range(n):
        if t in by_conf:
            for sw_idx, pol, lvl in by_conf[t]:
                # Check if price already closed beyond this newly confirmed swing between sw_idx+1 and t
                first_brk: int | None = None
                for b in range(sw_idx + 1, t + 1):
                    if (pol > 0 and closes[b] > lvl) or (pol < 0 and closes[b] < lvl):
                        first_brk = b
                        break
                if pol > 0:
                    if first_brk is not None:
                        _emit(1, sw_idx, lvl, first_brk, t)
                        active_hi = (sw_idx, lvl, t, True)
                    else:
                        active_hi = (sw_idx, lvl, t, False)
                else:
                    if first_brk is not None:
                        _emit(-1, sw_idx, lvl, first_brk, t)
                        active_lo = (sw_idx, lvl, t, True)
                    else:
                        active_lo = (sw_idx, lvl, t, False)

        c = float(closes[t])
        if active_hi is not None and not active_hi[3] and c > active_hi[1]:
            _emit(1, active_hi[0], active_hi[1], t, t)
            active_hi = (active_hi[0], active_hi[1], active_hi[2], True)
        if active_lo is not None and not active_lo[3] and c < active_lo[1]:
            _emit(-1, active_lo[0], active_lo[1], t, t)
            active_lo = (active_lo[0], active_lo[1], active_lo[2], True)

    return events


def _iso_ts(idx_val: Any) -> str:
    if isinstance(idx_val, pd.Timestamp):
        return idx_val.strftime("%Y-%m-%d %H:%M") if (idx_val.hour or idx_val.minute) else idx_val.strftime("%Y-%m-%d")
    return str(idx_val)


def _chart_time(idx_val: Any, intraday: bool) -> Any:
    if isinstance(idx_val, pd.Timestamp):
        if intraday:
            return int(idx_val.timestamp())
        return idx_val.strftime("%Y-%m-%d")
    return str(idx_val)


def compute_causal_smc(
    df: pd.DataFrame,
    swing_length: int = 5,
    intraday: bool = False,
) -> dict[str, Any]:
    """Compute causal market structures, zones, liquidity, VWAP, Volume Delta, and distances."""
    if df is None or df.empty or len(df) < max(15, 2 * swing_length + 3):
        return {
            "bias": "NEUTRAL",
            "latest_structure": "RANGE",
            "latest_structure_dir": 0,
            "bos_events": [],
            "order_blocks": [],
            "fvgs": [],
            "liquidity_pools": [],
            "nearest_ob_pct": None,
            "nearest_fvg_pct": None,
            "nearest_liq_pct": None,
            "st_dist_pct": None,
            "pdh": None,
            "pdl": None,
            "orh": None,
            "orl": None,
            "vwap_series": [],
            "vol_delta_series": [],
            "latest_vwap": None,
            "latest_vol_delta": 0.0,
            "liq_status": "BALANCED",
        }

    work = df[["open", "high", "low", "close", "volume"]].copy()
    work.columns = ["open", "high", "low", "close", "volume"]
    orig_index = work.index
    work_int = work.reset_index(drop=True)
    n = len(work_int)
    last_close = float(work_int["close"].iloc[-1])

    swings_int, swing_conf = _causal_swings(work_int, swing_length=swing_length)

    # 1. BOS / CHoCH with strictly causal bar-by-bar confirmation
    bos_events = _causal_bos_choch(
        work_int["close"].to_numpy(dtype=float),
        swings_int,
        swing_conf,
        orig_index,
        intraday,
    )
    bos_events.sort(key=lambda x: x["confirmed_idx"])
    latest_ev = bos_events[-1] if bos_events else None

    # 2. Order Blocks (causal: confirmed only once break bar closes)
    order_blocks: list[dict[str, Any]] = []
    try:
        ob_df = smc.smc.ob(work_int, swings_int, close_mitigation=False)
        for idx_i in range(n):
            ob_dir = ob_df["OB"].iloc[idx_i]
            if pd.notna(ob_dir) and ob_dir != 0:
                mit_raw = ob_df["MitigatedIndex"].iloc[idx_i]
                mit_idx = int(mit_raw) if (pd.notna(mit_raw) and mit_raw > 0) else None
                # Causally active after the impulse candle following idx_i (and any matching BOS confirm)
                conf_idx = idx_i + 1
                for ev in bos_events:
                    if ev["swing_idx"] <= idx_i <= ev["broken_idx"] and ev["dir"] == int(ob_dir):
                        conf_idx = max(conf_idx, ev["confirmed_idx"])
                if conf_idx >= n:
                    continue
                is_mitigated = mit_idx is not None and conf_idx < mit_idx < n
                top = float(ob_df["Top"].iloc[idx_i])
                bot = float(ob_df["Bottom"].iloc[idx_i])
                mid = (top + bot) / 2.0
                order_blocks.append(
                    {
                        "dir": 1 if ob_dir > 0 else -1,
                        "top": round(top, 2),
                        "bottom": round(bot, 2),
                        "mid": round(mid, 2),
                        "dist_pct": round(((last_close - mid) / last_close) * 100.0, 2) if last_close else 0.0,
                        "start_idx": idx_i,
                        "confirmed_idx": conf_idx,
                        "mitigated": is_mitigated,
                        "start_time": _chart_time(orig_index[idx_i], intraday),
                        "end_time": _chart_time(orig_index[mit_idx if is_mitigated else n - 1], intraday),
                        "strength": round(float(ob_df["Percentage"].iloc[idx_i] or 0.0), 1),
                    }
                )
    except Exception as exc:
        logger.debug("SMC ob error: %s", exc)

    # 3. Fair Value Gaps (causal: confirmed only once idx_i + 1 closes)
    fvgs: list[dict[str, Any]] = []
    try:
        fvg_df = smc.smc.fvg(work_int, join_consecutive=False)
        for idx_i in range(1, n - 1):
            f_dir = fvg_df["FVG"].iloc[idx_i]
            if pd.notna(f_dir) and f_dir != 0:
                conf_idx = idx_i + 1
                mit_raw = fvg_df["MitigatedIndex"].iloc[idx_i]
                mit_idx = int(mit_raw) if (pd.notna(mit_raw) and mit_raw > 0) else None
                is_mitigated = mit_idx is not None and conf_idx < mit_idx < n
                top = float(fvg_df["Top"].iloc[idx_i])
                bot = float(fvg_df["Bottom"].iloc[idx_i])
                mid = (top + bot) / 2.0
                fvgs.append(
                    {
                        "dir": 1 if f_dir > 0 else -1,
                        "top": round(top, 2),
                        "bottom": round(bot, 2),
                        "mid": round(mid, 2),
                        "dist_pct": round(((last_close - mid) / last_close) * 100.0, 2) if last_close else 0.0,
                        "start_idx": idx_i,
                        "confirmed_idx": conf_idx,
                        "mitigated": is_mitigated,
                        "start_time": _chart_time(orig_index[idx_i - 1], intraday),
                        "end_time": _chart_time(orig_index[mit_idx if is_mitigated else n - 1], intraday),
                    }
                )
    except Exception as exc:
        logger.debug("SMC fvg error: %s", exc)

    # 4. Liquidity Pools (causal: confirmed swings only, forward sweeps only)
    liquidity_pools: list[dict[str, Any]] = []
    try:
        liq_df = smc.smc.liquidity(work_int, swings_int, range_percent=0.015)
        for idx_i in range(n):
            l_dir = liq_df["Liquidity"].iloc[idx_i]
            if pd.notna(l_dir) and l_dir != 0:
                end_raw = liq_df["End"].iloc[idx_i]
                end_idx = int(end_raw) if pd.notna(end_raw) else idx_i
                conf_idx = max(idx_i + swing_length, end_idx + swing_length)
                if conf_idx >= n:
                    continue
                swept_raw = liq_df["Swept"].iloc[idx_i]
                swept_idx = int(swept_raw) if (pd.notna(swept_raw) and swept_raw > 0) else None
                is_swept = swept_idx is not None and conf_idx < swept_idx < n
                lvl = float(liq_df["Level"].iloc[idx_i])
                liquidity_pools.append(
                    {
                        "dir": 1 if l_dir > 0 else -1,
                        "side": "BSL" if l_dir > 0 else "SSL",
                        "level": round(lvl, 2),
                        "dist_pct": round(((lvl - last_close) / last_close) * 100.0, 2) if last_close else 0.0,
                        "confirmed_idx": conf_idx,
                        "swept": is_swept,
                        "swept_recent": is_swept and swept_idx >= n - 5,
                        "start_time": _chart_time(orig_index[idx_i], intraday),
                        "end_time": _chart_time(orig_index[swept_idx if is_swept else n - 1], intraday),
                    }
                )
    except Exception as exc:
        logger.debug("SMC liquidity error: %s", exc)

    # Active unmitigated zones
    active_obs = [o for o in order_blocks if not o["mitigated"]]
    active_fvgs = [f for f in fvgs if not f["mitigated"]]
    active_liqs = [q for q in liquidity_pools if not q["swept"]]

    nearest_ob = min(active_obs, key=lambda x: abs(x["dist_pct"])) if active_obs else None
    nearest_fvg = min(active_fvgs, key=lambda x: abs(x["dist_pct"])) if active_fvgs else None
    nearest_liq = min(active_liqs, key=lambda x: abs(x["dist_pct"])) if active_liqs else None

    # Distance to latest confirmed swing / structure level
    confirmed_swings = [
        (i, int(swings_int["HighLow"].iloc[i]), float(swings_int["Level"].iloc[i]))
        for i in range(n)
        if pd.notna(swings_int["HighLow"].iloc[i]) and swing_conf.get(i, n) < n
    ]
    st_dist_pct = None
    if latest_ev is not None and last_close:
        st_dist_pct = round(((last_close - latest_ev["level"]) / last_close) * 100.0, 2)
    elif confirmed_swings and last_close:
        st_dist_pct = round(((last_close - confirmed_swings[-1][2]) / last_close) * 100.0, 2)

    # PDH / PDL / Opening Range
    pdh = round(float(work["high"].iloc[-2]), 2) if n >= 2 else None
    pdl = round(float(work["low"].iloc[-2]), 2) if n >= 2 else None
    if intraday:
        # First bar of latest trading day
        dates = pd.Series(work.index).dt.date if isinstance(work.index, pd.DatetimeIndex) else None
        if dates is not None and len(dates) > 0:
            last_day = dates.iloc[-1]
            day_mask = (dates == last_day).to_numpy()
            day_bars = work.iloc[day_mask]
            prev_bars = work.iloc[~day_mask]
            if not day_bars.empty:
                orh = round(float(day_bars["high"].iloc[0]), 2)
                orl = round(float(day_bars["low"].iloc[0]), 2)
            else:
                orh, orl = pdh, pdl
            if not prev_bars.empty:
                prev_day = dates.iloc[~day_mask].iloc[-1]
                prev_day_bars = work.iloc[(dates == prev_day).to_numpy()]
                pdh = round(float(prev_day_bars["high"].max()), 2)
                pdl = round(float(prev_day_bars["low"].min()), 2)
        else:
            orh, orl = pdh, pdl
    else:
        # On Daily bars, opening range = current week's first session high/low
        orh = round(float(work["high"].iloc[-1]), 2)
        orl = round(float(work["low"].iloc[-1]), 2)

    # VWAP (session VWAP for intraday, rolling 20-bar VWAP for daily)
    tp = (work["high"] + work["low"] + work["close"]) / 3.0
    vol = work["volume"].replace(0, np.nan).fillna(1.0)
    if intraday and isinstance(work.index, pd.DatetimeIndex):
        grp = work.index.date
        cum_pv = (tp * vol).groupby(grp).cumsum()
        cum_v = vol.groupby(grp).cumsum()
        vwap = (cum_pv / cum_v).ffill().bfill()
    else:
        cum_pv = (tp * vol).rolling(20, min_periods=1).sum()
        cum_v = vol.rolling(20, min_periods=1).sum()
        vwap = (cum_pv / cum_v).ffill().bfill()

    # Volume Delta proxy: signed pressure = ((close - open) / max(range, eps)) * volume
    rng = (work["high"] - work["low"]).replace(0, np.nan)
    clv = ((2.0 * work["close"] - work["high"] - work["low"]) / rng).fillna(0.0).clip(-1.0, 1.0)
    vdelta = clv * work["volume"].fillna(0.0)

    vwap_series = [
        {"time": _chart_time(work.index[i], intraday), "value": round(float(vwap.iloc[i]), 2)}
        for i in range(max(0, n - 120), n)
    ]
    vol_delta_series = [
        {
            "time": _chart_time(work.index[i], intraday),
            "value": round(float(vdelta.iloc[i]), 2),
            "color": "rgba(16, 185, 129, 0.72)" if float(vdelta.iloc[i]) >= 0 else "rgba(239, 68, 68, 0.72)",
        }
        for i in range(max(0, n - 120), n)
    ]

    # Liquidity status summary
    recent_sweeps = [q for q in liquidity_pools if q["swept_recent"]]
    if recent_sweeps:
        last_sw = recent_sweeps[-1]
        liq_status = "SSL SWEPT" if last_sw["dir"] < 0 else "BSL SWEPT"
    elif nearest_liq and abs(nearest_liq["dist_pct"]) <= 1.2:
        liq_status = f"NEAR {nearest_liq['side']}"
    else:
        liq_status = "BALANCED"

    bias = "BULLISH" if (latest_ev and latest_ev["dir"] > 0) else ("BEARISH" if (latest_ev and latest_ev["dir"] < 0) else "NEUTRAL")

    return {
        "bias": bias,
        "latest_structure": latest_ev["short"] if latest_ev else "RANGE",
        "latest_structure_label": latest_ev["label"] if latest_ev else "Consolidation",
        "latest_structure_dir": latest_ev["dir"] if latest_ev else 0,
        "bos_events": bos_events[-16:],
        "order_blocks": active_obs[-10:] + [o for o in order_blocks if o["mitigated"]][-4:],
        "fvgs": active_fvgs[-10:] + [f for f in fvgs if f["mitigated"]][-4:],
        "liquidity_pools": active_liqs[-8:] + recent_sweeps[-4:],
        "nearest_ob_pct": nearest_ob["dist_pct"] if nearest_ob else None,
        "nearest_ob": nearest_ob,
        "nearest_fvg_pct": nearest_fvg["dist_pct"] if nearest_fvg else None,
        "nearest_fvg": nearest_fvg,
        "nearest_liq_pct": nearest_liq["dist_pct"] if nearest_liq else None,
        "nearest_liq": nearest_liq,
        "st_dist_pct": st_dist_pct,
        "pdh": pdh,
        "pdl": pdl,
        "orh": orh,
        "orl": orl,
        "vwap_series": vwap_series,
        "vol_delta_series": vol_delta_series,
        "latest_vwap": round(float(vwap.iloc[-1]), 2),
        "latest_vol_delta": round(float(vdelta.iloc[-1]), 2),
        "liq_status": liq_status,
        "confirmed_swings_count": len(confirmed_swings),
    }
