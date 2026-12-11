"""Quantitative, ML & Skill-Integrated Analytics for ArthaPulse.

Combines:
- Market Regime Engine (.agents/skills/market-regime/scripts/regime.py)
- 21-Sector RRG & Rotation Engine (.agents/skills/sector-rotation/scripts/sectors.py)
- Exhaustion / Climax Trap Alerts (.agents/skills/exhaustion-reversal/scripts/exhaustion.py)
- Robust MAD Volume Z-Score
- scikit-learn IsolationForest Anomaly Scoring
- Normalized Multi-Bar Displacement Curve & 5-Dot Conviction Scoring
"""

from __future__ import annotations

import importlib.util
import logging
import math
import sys
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from .config import SECTOR_21, SKILLS_DIR

logger = logging.getLogger(__name__)


def _load_skill_script(skill_folder: str, script_name: str, module_alias: str):
    if module_alias in sys.modules:
        return sys.modules[module_alias]
    path = SKILLS_DIR / skill_folder / "scripts" / f"{script_name}.py"
    spec = importlib.util.spec_from_file_location(module_alias, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_alias] = mod
    spec.loader.exec_module(mod)
    return mod


def df_to_skill_rows(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert an OHLCV DataFrame into the row-dict list expected by skill scripts."""
    rows: list[dict[str, Any]] = []
    for ts, r in df.iterrows():
        dt = ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else ts
        if getattr(dt, "tzinfo", None) is not None:
            dt = dt.replace(tzinfo=None)
        rows.append(
            {
                "date": dt,
                "open": float(r["open"]),
                "high": float(r["high"]),
                "low": float(r["low"]),
                "close": float(r["close"]),
                "volume": float(r.get("volume", 0.0) or 0.0),
            }
        )
    return rows


def compute_market_regime(
    index_df: pd.DataFrame,
    name: str = "NIFTY",
    proxy_df: pd.DataFrame | None = None,
    vix_val: float | None = None,
) -> dict[str, Any]:
    """Run market-regime analysis using regime.py with ETF volume proxy support."""
    try:
        regime_mod = _load_skill_script("market-regime", "regime", "_ap_skill_regime")
        rows = df_to_skill_rows(index_df)
        vol_rows = df_to_skill_rows(proxy_df) if (proxy_df is not None and not proxy_df.empty) else None
        chosen_rows, mode, vol_source, notes = regime_mod.choose_volume(
            rows,
            name,
            volume_rows=vol_rows,
            volume_label="NIFTYBEES.NS" if "NIFTY" == name else ("BANKBEES.NS" if "BANK" in name else None),
            force_price_only=False,
            fetcher=None,
        )
        res = regime_mod.analyse(
            chosen_rows,
            name=name,
            mode=mode,
            volume_source=vol_source,
            notes=notes,
            vix=vix_val,
        )
        return {
            "label": res["regime"]["label"],
            "risk_score": res["risk"]["score"],
            "exposure_ceiling_pct": res["regime"]["exposure_ceiling_pct"],
            "max_new_positions": res["regime"]["max_new_positions"],
            "stance": res["regime"]["stance"],
            "dd_d25": res["distribution"]["counts"].get("d25", 0),
            "dd_d5": res["distribution"]["counts"].get("d5", 0),
            "ftd_state": res["follow_through"]["current"].get("state", "unknown"),
            "vs_sma50_pct": res["trend"].get("vs_sma50_pct"),
            "vs_sma200_pct": res["trend"].get("vs_sma200_pct"),
            "drawdown_pct": res["trend"].get("drawdown_pct"),
            "volume_mode": res["volume_mode"],
            "volume_source": res["volume_source"],
            "as_of": res["as_of"],
        }
    except Exception as exc:
        logger.warning("Regime compute fallback for %s: %s", name, exc)
        return {
            "label": "Neutral",
            "risk_score": 50,
            "exposure_ceiling_pct": 50,
            "max_new_positions": 2,
            "stance": "Selective — verify structure before adding",
            "dd_d25": 0,
            "dd_d5": 0,
            "ftd_state": "unknown",
            "vs_sma50_pct": None,
            "vs_sma200_pct": None,
            "drawdown_pct": None,
            "volume_mode": "price-only",
            "volume_source": "fallback",
            "as_of": "",
        }


def compute_mad_volume_zscore(volumes: pd.Series, window: int = 60) -> float:
    """Robust MAD Volume Z-Score on the latest bar: (V_t - median) / (1.4826 * MAD)."""
    vals = volumes.dropna().to_numpy(dtype=float)
    if len(vals) < 10:
        return 0.0
    hist = vals[max(0, len(vals) - 1 - window) : -1]
    hist = hist[hist > 0]
    cur = float(vals[-1])
    if len(hist) < 8 or cur <= 0:
        return 0.0
    med = float(np.median(hist))
    mad = float(np.median(np.abs(hist - med)))
    scale = max(1.4826 * mad, 0.15 * med, 1.0)
    z = (cur - med) / scale
    return round(float(np.clip(z, -4.0, 12.0)), 2)


def compute_exhaustion_badge(df: pd.DataFrame, symbol: str, is_fno: bool) -> dict[str, Any]:
    """Run exhaustion.py climax score (0-100) + stage on daily bars."""
    if df is None or len(df) < 35:
        return {"climax_score": 0, "stage": "not extended", "alert": None}
    try:
        ex_mod = _load_skill_script("exhaustion-reversal", "exhaustion", "_ap_skill_exhaustion")
        ms_mod = ex_mod.ms
        rows = df_to_skill_rows(df)
        st = ms_mod.prep(ms_mod.to_series(rows), bands={}, symbol=symbol)
        st = ex_mod.prep(st)
        cfg = SimpleNamespace(lookback=15, tick=None)
        res = ex_mod.climax_read(st, cfg)
        score = int(res.get("score", 0))
        stage = str(res.get("stage", "not extended"))
        alert = None
        if stage in ("climax", "reversal confirmed"):
            alert = f"{stage.upper()} ({score})"
        elif score >= 45:
            alert = f"EXTENDED ({score})"
        return {"climax_score": score, "stage": stage, "alert": alert}
    except Exception:
        return {"climax_score": 0, "stage": "not extended", "alert": None}


def compute_displacement_curve(df: pd.DataFrame, points: int = 16) -> list[float]:
    """Compute normalized signed displacement curve around 0 baseline for flow visualization."""
    if df is None or len(df) < 12:
        return [0.0] * points
    closes = df["close"].astype(float)
    highs = df["high"].astype(float)
    lows = df["low"].astype(float)
    vols = df["volume"].astype(float).replace(0, np.nan).fillna(1.0)

    ema20 = closes.ewm(span=min(20, max(5, len(closes) // 2)), adjust=False).mean()
    tr = pd.concat(
        [
            highs - lows,
            (highs - closes.shift(1)).abs(),
            (lows - closes.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = tr.rolling(14, min_periods=3).mean().bfill().replace(0, np.nan).fillna(closes * 0.015)

    vol_med = vols.rolling(20, min_periods=3).median().bfill().replace(0, 1.0)
    vol_w = np.clip((vols / vol_med).to_numpy(dtype=float), 0.5, 2.5)
    raw = ((closes - ema20) / atr).to_numpy(dtype=float) * np.sqrt(vol_w)
    tail = raw[-points:]
    if len(tail) < points:
        tail = np.pad(tail, (points - len(tail), 0), mode="edge")
    return [round(float(np.clip(x, -4.5, 4.5)), 3) for x in tail]


def compute_dot_matrix(df: pd.DataFrame, bars: int = 12) -> list[int]:
    """Return 12-bar directional matrix (+1 up close, -1 down close, 0 doji)."""
    if df is None or df.empty:
        return [0] * bars
    closes = df["close"].to_numpy(dtype=float)
    opens = df["open"].to_numpy(dtype=float)
    out: list[int] = []
    start = max(0, len(closes) - bars)
    for i in range(start, len(closes)):
        ref = closes[i - 1] if i > 0 else opens[i]
        pct = (closes[i] / ref - 1.0) * 100.0 if ref else 0.0
        if pct > 0.15:
            out.append(1)
        elif pct < -0.15:
            out.append(-1)
        else:
            out.append(0)
    if len(out) < bars:
        out = [0] * (bars - len(out)) + out
    return out


def extract_anomaly_features(
    df: pd.DataFrame, mad_vol_z: float, delivery_delta: float = 0.0
) -> list[float]:
    """Build 6-D feature vector for IsolationForest anomaly scoring."""
    if df is None or len(df) < 15:
        return [0.0, mad_vol_z, 1.0, 0.0, 0.0, delivery_delta]
    closes = df["close"].to_numpy(dtype=float)
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)

    rets = np.diff(closes) / np.maximum(closes[:-1], 1e-6)
    ret_std = float(np.std(rets[-30:])) if len(rets) >= 5 else 0.015
    last_ret = float(rets[-1]) if len(rets) else 0.0
    abs_ret_z = min(8.0, abs(last_ret) / max(ret_std, 0.004))

    tr = highs[-14:] - lows[-14:]
    atr = float(np.mean(tr)) if len(tr) else max(highs[-1] - lows[-1], 1e-6)
    range_atr = min(5.0, (highs[-1] - lows[-1]) / max(atr, 1e-6))

    rng = max(highs[-1] - lows[-1], 1e-6)
    clv = (2.0 * closes[-1] - highs[-1] - lows[-1]) / rng
    gap_atr = min(5.0, abs(opens[-1] - closes[-2]) / max(atr, 1e-6)) if len(closes) >= 2 else 0.0

    return [
        round(abs_ret_z, 3),
        round(float(mad_vol_z), 3),
        round(range_atr, 3),
        round(float(clv), 3),
        round(gap_atr, 3),
        round(float(delivery_delta) / 10.0, 3),
    ]


def score_isolation_forest(items: list[dict[str, Any]]) -> None:
    """Fit IsolationForest across the cross-section and attach anomaly_score (0-100) + flag."""
    if len(items) < 6:
        for it in items:
            z = abs(it.get("mad_vol_z", 0.0))
            it["anomaly_score"] = int(min(100, round(z * 18)))
            it["is_anomaly"] = z >= 2.2
        return

    X = np.array([it["_ml_features"] for it in items], dtype=float)
    X = np.nan_to_num(X, nan=0.0, posinf=6.0, neginf=-6.0)
    clf = IsolationForest(
        n_estimators=120,
        contamination=0.14,
        random_state=42,
    )
    preds = clf.fit_predict(X)
    raw = -clf.decision_function(X)  # higher = more anomalous
    r_min, r_max = float(np.min(raw)), float(np.max(raw))
    span = max(r_max - r_min, 1e-6)

    for idx, it in enumerate(items):
        norm_score = int(round(100.0 * (raw[idx] - r_min) / span))
        it["anomaly_score"] = int(np.clip(norm_score, 0, 100))
        it["is_anomaly"] = bool(preds[idx] == -1 or norm_score >= 72)


def compute_21_sector_matrix(
    sector_dfs: dict[str, pd.DataFrame],
    bench_df: pd.DataFrame,
    stock_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute all 21 NSE sectors via sectors.py RRG + member flow/breadth fallback."""
    sec_mod = _load_skill_script("sector-rotation", "sectors", "_ap_skill_sectors")

    def _to_date_closes(df: pd.DataFrame) -> list[tuple[Any, float]]:
        pts = []
        for ts, r in df.iterrows():
            d = ts.date() if hasattr(ts, "date") else ts
            c = float(r["close"])
            if math.isfinite(c) and c > 0:
                pts.append((d, c))
        return pts

    bench_pts = _to_date_closes(bench_df) if bench_df is not None and not bench_df.empty else []

    # Group stock items by sector for breadth, synthetic index fallback, and flow intensity
    by_sec_stocks: dict[str, list[dict[str, Any]]] = {}
    for st in stock_items:
        by_sec_stocks.setdefault(st["sector"], []).append(st)

    params = {"smooth": 3, "window": 10, "momentum": 4, "weeks": 8, "tail": 6}
    rows_out: list[dict[str, Any]] = []

    for sec_cfg in SECTOR_21:
        key = sec_cfg["key"]
        df = sector_dfs.get(key)
        source_tag = "Index"
        if (df is None or len(df) < 35) and key in by_sec_stocks:
            # Build equal-weighted member synthetic close series when Yahoo lacks index history
            member_series = [
                st["_daily_df"]["close"] / max(float(st["_daily_df"]["close"].iloc[0]), 1e-6)
                for st in by_sec_stocks[key]
                if st.get("_daily_df") is not None and len(st["_daily_df"]) >= 35
            ]
            if member_series:
                combined = pd.concat(member_series, axis=1).ffill().bfill().mean(axis=1) * 1000.0
                df = pd.DataFrame({"close": combined})
                source_tag = "Constituents"

        members = by_sec_stocks.get(key, [])
        bull_members = sum(1 for m in members if m.get("direction") == "BULLISH")
        bear_members = sum(1 for m in members if m.get("direction") == "BEARISH")
        avg_chg = (
            round(sum(m.get("change_pct", 0.0) for m in members) / len(members), 2)
            if members
            else 0.0
        )
        avg_vol_z = (
            round(sum(m.get("mad_vol_z", 0.0) for m in members) / len(members), 2)
            if members
            else 0.0
        )
        flow_score = (
            round(sum(m.get("signed_score", 0.0) for m in members) / max(len(members), 1), 1)
            if members
            else 0.0
        )

        rec: dict[str, Any] = {
            "key": key,
            "label": sec_cfg["label"],
            "group": sec_cfg["group"],
            "source": source_tag,
            "members_count": len(members),
            "bull_count": bull_members,
            "bear_count": bear_members,
            "breadth_pct": round(100.0 * bull_members / len(members), 1) if members else 50.0,
            "change_1d_pct": avg_chg,
            "return_1w_pct": avg_chg,
            "return_1m_pct": avg_chg,
            "rel_3m_pct": 0.0,
            "rs_ratio": 100.0,
            "rs_momentum": 100.0,
            "quadrant": "Improving" if avg_chg >= 0 else "Lagging",
            "trend": "Mixed",
            "rrg_score": 0.0,
            "avg_vol_z": avg_vol_z,
            "flow_score": flow_score,
        }

        if df is not None and len(df) >= 2 and "close" in df.columns:
            c_last = float(df["close"].iloc[-1])
            c_prev = float(df["close"].iloc[-2])
            if c_prev > 0:
                rec["change_1d_pct"] = round((c_last / c_prev - 1.0) * 100.0, 2)

        if df is not None and len(df) >= 35 and len(bench_pts) >= 35:
            try:
                item = {
                    "key": key,
                    "label": sec_cfg["label"],
                    "group": sec_cfg["group"],
                    "source": source_tag,
                    "closes": _to_date_closes(df),
                }
                ana = sec_mod.analyse_one(item, bench_pts, "daily", params)
                if "skipped" not in ana:
                    rec["return_1w_pct"] = round(ana["returns"].get("1W") or 0.0, 2)
                    rec["return_1m_pct"] = round(ana["returns"].get("1M") or 0.0, 2)
                    rec["rel_3m_pct"] = round(ana["relative"].get("3M") or 0.0, 2)
                    rec["rs_ratio"] = round(ana["rs_ratio"] or 100.0, 2)
                    rec["rs_momentum"] = round(ana["rs_momentum"] or 100.0, 2)
                    rec["quadrant"] = ana["quadrant"] or rec["quadrant"]
                    rec["trend"] = ana.get("trend", "Mixed")
                    rec["rrg_score"] = round(ana["score"] or 0.0, 2)
                    rec["relative"] = ana.get("relative", {})
            except Exception as exc:
                logger.debug("Sector RRG skip %s: %s", key, exc)

        # Composite flow intensity for heatmap color & sector river ranking
        if rec["flow_score"] == 0.0:
            rec["flow_score"] = round(
                rec["change_1d_pct"] * 12.0 + rec["rrg_score"] * 2.5, 1
            )
        rows_out.append(rec)

    # Sort sectors by composite strength (RRG score + 1D % + member flow)
    ranked = sorted(
        rows_out,
        key=lambda r: (r["flow_score"] * 0.6 + r["rrg_score"] * 3.0 + r["change_1d_pct"] * 8.0),
        reverse=True,
    )

    try:
        tilt = sec_mod.rotation_read(
            [
                {
                    "key": r["key"],
                    "group": r["group"],
                    "rs_ratio": r["rs_ratio"],
                    "relative": r.get("relative", {"3M": r["rel_3m_pct"]}),
                }
                for r in rows_out
            ]
        )
    except Exception:
        tilt = {"tilt": "Mixed", "reason": "Insufficient RRG spread"}

    return {
        "sectors": rows_out,
        "ranked_sectors": ranked,
        "tilt": tilt.get("tilt", "Mixed"),
        "tilt_reason": tilt.get("reason", ""),
        "leading": [r["key"] for r in ranked if r["quadrant"] == "Leading"][:6],
        "improving": [r["key"] for r in ranked if r["quadrant"] == "Improving"][:6],
        "weakening": [r["key"] for r in ranked if r["quadrant"] == "Weakening"][:6],
        "lagging": [r["key"] for r in ranked if r["quadrant"] == "Lagging"][:6],
    }
