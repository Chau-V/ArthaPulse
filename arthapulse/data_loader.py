"""Batch OHLCV data loader via yfinance with corporate-action hygiene and fallback."""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd
import yfinance as yf

from .config import BENCHMARKS, SECTOR_21, TIMEFRAME_YF_PARAMS

logger = logging.getLogger(__name__)


def _normalize_single_df(raw: pd.DataFrame) -> pd.DataFrame | None:
    """Normalize a yfinance OHLCV DataFrame to lowercase columns and clean datetime index."""
    if raw is None or raw.empty:
        return None
    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        lvl0_low = {str(c[0]).lower() for c in df.columns}
        if "close" in lvl0_low and "open" in lvl0_low:
            df.columns = [str(c[0]).lower() for c in df.columns]
        else:
            df.columns = [str(c[-1]).lower() for c in df.columns]
    else:
        df.columns = [str(c).lower() for c in df.columns]

    needed = ("open", "high", "low", "close")
    if not all(c in df.columns for c in needed):
        return None
    if "volume" not in df.columns:
        df["volume"] = 0.0

    df = df[["open", "high", "low", "close", "volume"]].copy()
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["open", "high", "low", "close"])
    df = df[(df["open"] > 0) & (df["high"] > 0) & (df["low"] > 0) & (df["close"] > 0)]
    df["volume"] = df["volume"].fillna(0.0).clip(lower=0.0)
    if df.empty:
        return None

    # Convert tz-aware index to IST naive timestamps for consistent charting & skill calls
    if isinstance(df.index, pd.DatetimeIndex):
        if df.index.tz is not None:
            df.index = df.index.tz_convert("Asia/Kolkata").tz_localize(None)
        df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def batch_download_ohlcv(
    yf_symbols: list[str],
    timeframe: str = "1D",
    period_override: str | None = None,
    chunk_size: int = 50,
) -> dict[str, pd.DataFrame]:
    """Download auto-adjusted OHLCV bars in parallel chunks via yfinance."""
    unique_syms = list(dict.fromkeys(s for s in yf_symbols if s))
    if not unique_syms:
        return {}

    cfg = TIMEFRAME_YF_PARAMS.get(timeframe, TIMEFRAME_YF_PARAMS["1D"])
    interval = cfg["interval"]
    period = period_override or cfg["period"]

    out: dict[str, pd.DataFrame] = {}
    for i in range(0, len(unique_syms), chunk_size):
        chunk = unique_syms[i : i + chunk_size]
        try:
            raw = yf.download(
                tickers=chunk,
                period=period,
                interval=interval,
                group_by="ticker",
                threads=True,
                progress=False,
                auto_adjust=True,
            )
            if raw is None or raw.empty:
                continue

            if len(chunk) == 1:
                sym = chunk[0]
                norm = _normalize_single_df(raw)
                if norm is not None:
                    out[sym] = norm
            elif isinstance(raw.columns, pd.MultiIndex):
                lvl0 = set(raw.columns.get_level_values(0))
                lvl1 = set(raw.columns.get_level_values(1))
                for sym in chunk:
                    sub = None
                    if sym in lvl0:
                        sub = raw[sym]
                    elif sym in lvl1:
                        sub = raw.xs(sym, axis=1, level=1)
                    if sub is not None:
                        norm = _normalize_single_df(sub)
                        if norm is not None:
                            out[sym] = norm
        except Exception as exc:
            logger.warning("Batch download failed for chunk %s (%s): %s", chunk[:3], timeframe, exc)
            # Graceful per-symbol fallback on chunk failure
            for sym in chunk:
                try:
                    single = yf.download(
                        sym,
                        period=period,
                        interval=interval,
                        progress=False,
                        auto_adjust=True,
                    )
                    norm = _normalize_single_df(single)
                    if norm is not None:
                        out[sym] = norm
                except Exception:
                    continue
    return out


def fetch_benchmarks_and_sectors(timeframe: str = "1D") -> dict[str, Any]:
    """Fetch daily & selected timeframe data for Benchmarks (NIFTY, BANKNIFTY, SENSEX) + 21 sectors."""
    bench_syms = [b["yf"] for b in BENCHMARKS] + [b["proxy"] for b in BENCHMARKS if b.get("proxy")]
    sec_syms = [s["yf"] for s in SECTOR_21]
    all_syms = list(dict.fromkeys(bench_syms + sec_syms))

    daily_map = batch_download_ohlcv(all_syms, timeframe="1D", period_override="1y")
    tf_map = daily_map if timeframe == "1D" else batch_download_ohlcv(bench_syms, timeframe=timeframe)

    sector_dfs = {
        s["key"]: daily_map[s["yf"]]
        for s in SECTOR_21
        if s["yf"] in daily_map and len(daily_map[s["yf"]]) >= 2
    }
    return {
        "daily_benchmarks": {s: daily_map[s] for s in bench_syms if s in daily_map},
        "tf_benchmarks": {s: tf_map[s] for s in bench_syms if s in tf_map},
        "sector_dfs": sector_dfs,
    }
