#!/usr/bin/env python3
"""Reproducible empirical leakage, anomaly-separation, and latency benchmark for ArthaPulse."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import smartmoneyconcepts as smc

from arthapulse.causal_smc import _causal_bos_choch, _causal_swings, compute_causal_smc
from arthapulse.config import SNAPSHOT_CACHE_PATH
from arthapulse.data_loader import batch_download_ohlcv
from arthapulse.quant_ml import (
    compute_mad_volume_zscore,
    extract_anomaly_features,
    score_isolation_forest,
)
from arthapulse.renderer import render_engine_html
from arthapulse.universes import resolve_universe


def generate_synthetic_universe(n_symbols: int = 50, n_bars: int = 250) -> dict[str, pd.DataFrame]:
    """Generate deterministic heavy-tailed OHLCV series for offline CI benchmarking."""
    dates = pd.bdate_range("2025-01-01", periods=n_bars)
    out: dict[str, pd.DataFrame] = {}
    for idx in range(n_symbols):
        rng = np.random.default_rng(100 + idx)
        drift = rng.normal(0.0004, 0.014, size=n_bars)
        close = 1000.0 * np.exp(np.cumsum(drift))
        spread = np.abs(rng.normal(0.008, 0.004, size=n_bars)) * close
        open_p = close * (1.0 + rng.normal(0.0, 0.004, size=n_bars))
        high = np.maximum(open_p, close) + spread
        low = np.maximum(1.0, np.minimum(open_p, close) - spread)
        vol = rng.lognormal(mean=13.5, sigma=0.45, size=n_bars)
        if idx < 7:
            vol[-1] *= 4.5
        out[f"SYNTH{idx:02d}.NS"] = pd.DataFrame(
            {"open": open_p, "high": high, "low": low, "close": close, "volume": vol},
            index=dates,
        )
    return out


def _extract_centered_swings(df: pd.DataFrame, swing_length: int) -> dict[int, float]:
    sw = smc.smc.swing_highs_lows(df.reset_index(drop=True), swing_length=swing_length)
    out: dict[int, float] = {}
    for i in range(len(sw)):
        v = sw["HighLow"].iloc[i]
        if pd.notna(v) and v != 0:
            out[i] = float(v)
    return out


def _causal_event_signatures(df: pd.DataFrame, swing_length: int) -> tuple[set[Any], set[Any]]:
    work = df.reset_index(drop=True)
    sw, sc = _causal_swings(work, swing_length=swing_length)
    bos_list = _causal_bos_choch(
        work["close"].to_numpy(dtype=float),
        sw,
        sc,
        df.index,
        intraday=False,
    )
    swings = {(i, int(sw["HighLow"].iloc[i]), sc[i]) for i in sc}
    bos = {(e["type"], e["dir"], e["broken_idx"], e["confirmed_idx"]) for e in bos_list}
    return swings, bos


def measure_repainting_ablation(
    ohlcv_map: dict[str, pd.DataFrame],
    swing_length: int = 5,
    lookback_prefixes: int = 20,
) -> dict[str, Any]:
    """Compare non-causal centered swing repainting vs. ArthaPulse causal prefix invariance."""
    total_prefixes = 0
    noncausal_mutated_prefixes = 0
    causal_violations = 0
    symbols_with_noncausal_repaint = 0
    symbols_checked = 0

    for df in ohlcv_map.values():
        if len(df) < lookback_prefixes + 30:
            continue
        symbols_checked += 1
        n = len(df)
        full_centered = _extract_centered_swings(df, swing_length)
        full_swings, full_bos = _causal_event_signatures(df, swing_length)
        sym_repainted = False

        for k in range(n - lookback_prefixes, n):
            total_prefixes += 1
            sub = df.iloc[:k]
            sub_centered = _extract_centered_swings(sub, swing_length)
            # Check if any pivot emitted on truncated prefix X_{1:k} changed or vanished once X_{k+1:T} arrived
            if any(full_centered.get(idx) != val for idx, val in sub_centered.items()):
                noncausal_mutated_prefixes += 1
                sym_repainted = True

            sub_swings, sub_bos = _causal_event_signatures(sub, swing_length)
            exp_swings = {sw for sw in full_swings if sw[2] < k}
            exp_bos = {ev for ev in full_bos if ev[3] < k}
            if sub_swings != exp_swings or sub_bos != exp_bos:
                causal_violations += 1

        if sym_repainted:
            symbols_with_noncausal_repaint += 1

    denom_p = max(total_prefixes, 1)
    denom_s = max(symbols_checked, 1)
    return {
        "symbols_evaluated": symbols_checked,
        "prefix_truncations_evaluated": total_prefixes,
        "noncausal_mutated_prefixes": noncausal_mutated_prefixes,
        "noncausal_prefix_repaint_pct": round(100.0 * noncausal_mutated_prefixes / denom_p, 2),
        "noncausal_symbol_repaint_pct": round(100.0 * symbols_with_noncausal_repaint / denom_s, 2),
        "causal_prefix_violations": causal_violations,
        "causal_violation_pct": round(100.0 * causal_violations / denom_p, 2),
    }


def measure_ml_and_latency(ohlcv_map: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Measure causal scan runtime, IsolationForest anomaly separation, and cache warmup speed."""
    t0 = time.perf_counter()
    items: list[dict[str, Any]] = []
    for sym, df in ohlcv_map.items():
        if len(df) < 35:
            continue
        _ = compute_causal_smc(df, swing_length=5, intraday=False)
        mad_z = compute_mad_volume_zscore(df["volume"])
        feats = extract_anomaly_features(df, mad_z, delivery_delta=0.0)
        items.append({"symbol": sym, "mad_vol_z": mad_z, "_ml_features": feats})
    t_causal_ml_prep = time.perf_counter() - t0

    t1 = time.perf_counter()
    score_isolation_forest(items)
    t_iforest = time.perf_counter() - t1

    anom = [it for it in items if it.get("is_anomaly")]
    norm = [it for it in items if not it.get("is_anomaly")]
    mean_abs_z_anom = float(np.mean([abs(x["mad_vol_z"]) for x in anom])) if anom else 0.0
    mean_abs_z_norm = float(np.mean([abs(x["mad_vol_z"]) for x in norm])) if norm else 0.0
    mean_abs_ret_anom = float(np.mean([x["_ml_features"][0] for x in anom])) if anom else 0.0
    mean_abs_ret_norm = float(np.mean([x["_ml_features"][0] for x in norm])) if norm else 0.0

    disk_render_ms = None
    if SNAPSHOT_CACHE_PATH.exists():
        tw0 = time.perf_counter()
        snap = json.loads(SNAPSHOT_CACHE_PATH.read_text(encoding="utf-8"))
        _ = render_engine_html(snap, embed_mode=False)
        disk_render_ms = round((time.perf_counter() - tw0) * 1000.0, 1)

    return {
        "cross_section_n": len(items),
        "anomalies_flagged": len(anom),
        "anomaly_rate_pct": round(100.0 * len(anom) / max(len(items), 1), 1),
        "mean_abs_mad_z_anomaly": round(mean_abs_z_anom, 2),
        "mean_abs_mad_z_normal": round(mean_abs_z_norm, 2),
        "mean_abs_ret_z_anomaly": round(mean_abs_ret_anom, 2),
        "mean_abs_ret_z_normal": round(mean_abs_ret_norm, 2),
        "causal_smc_50sym_sec": round(t_causal_ml_prep, 3),
        "isolation_forest_ms": round(t_iforest * 1000.0, 2),
        "warm_disk_render_ms": disk_render_ms,
    }


def run_ablation(offline: bool = False, lookback_prefixes: int = 12, offline_n: int = 8) -> dict[str, Any]:
    """Run full empirical leakage and ML ablation benchmark."""
    if offline:
        ohlcv_map = generate_synthetic_universe(n_symbols=offline_n, n_bars=160)
        mode = "offline-synthetic"
    else:
        inst = resolve_universe("Equity Cash", "NIFTY 50", use_live=False)
        ohlcv_map = batch_download_ohlcv([x["yf_symbol"] for x in inst], timeframe="1D", period_override="1y")
        mode = "live-nifty50-1y"

    leakage = measure_repainting_ablation(ohlcv_map, swing_length=5, lookback_prefixes=lookback_prefixes)
    ml_perf = measure_ml_and_latency(ohlcv_map)
    return {"mode": mode, "leakage_audit": leakage, "ml_and_latency": ml_perf}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run ArthaPulse causal vs. non-causal empirical ablation.")
    parser.add_argument("--offline", action="store_true", help="Use deterministic synthetic OHLCV instead of live NIFTY 50.")
    parser.add_argument("--prefixes", type=int, default=12, help="Number of trailing prefix truncations per symbol.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    args = parser.parse_args(argv)

    report = run_ablation(offline=args.offline, lookback_prefixes=args.prefixes)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        la = report["leakage_audit"]
        ml = report["ml_and_latency"]
        print(f"ArthaPulse Empirical Ablation ({report['mode']})")
        print(
            f"  Leakage Audit ({la['symbols_evaluated']} symbols x {args.prefixes} prefixes = "
            f"{la['prefix_truncations_evaluated']} runs):"
        )
        print(
            f"    - Centered Non-Causal Swing Repaint Rate: {la['noncausal_prefix_repaint_pct']}% of prefixes "
            f"({la['noncausal_symbol_repaint_pct']}% of symbols)"
        )
        print(
            f"    - ArthaPulse Causal Prefix Violations:   {la['causal_prefix_violations']} "
            f"({la['causal_violation_pct']}%)"
        )
        print(
            f"  IsolationForest Separation (N={ml['cross_section_n']}, flagged={ml['anomalies_flagged']} "
            f"[{ml['anomaly_rate_pct']}%]):"
        )
        print(
            f"    - Mean |MAD Vol Z|: Anomaly={ml['mean_abs_mad_z_anomaly']} vs Normal={ml['mean_abs_mad_z_normal']}"
        )
        print(
            f"    - Mean |Ret Z|:     Anomaly={ml['mean_abs_ret_z_anomaly']} vs Normal={ml['mean_abs_ret_z_normal']}"
        )
        print(
            f"  Latency: Causal Structure+Features={ml['causal_smc_50sym_sec']}s | "
            f"IsolationForest={ml['isolation_forest_ms']}ms | Warm Disk Render={ml['warm_disk_render_ms']}ms"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
