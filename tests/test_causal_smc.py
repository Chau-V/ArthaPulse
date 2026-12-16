"""Tests proving causal bar-close temporal invariance in arthapulse.causal_smc."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from arthapulse.causal_smc import _causal_swings, compute_causal_smc


def _make_multi_wave_ohlcv(n: int = 120, seed: int = 17) -> pd.DataFrame:
    """Create a deterministic multi-swing OHLCV series with clear BOS/CHoCH and FVGs."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2026-01-01", periods=n, freq="B")
    t = np.linspace(0, 6 * np.pi, n)
    trend = np.linspace(0, 140, n) + 45.0 * np.sin(t)
    close = 1000.0 + trend + rng.normal(0.0, 4.0, n)
    open_ = np.roll(close, 1)
    open_[0] = close[0] - 2.0
    # Inject a couple of clean impulse gaps for FVG verification when series is long enough
    if n > 80:
        open_[40] += 18.0
        close[40] += 24.0
        open_[75] -= 18.0
        close[75] -= 24.0

    high = np.maximum(open_, close) + rng.uniform(3.0, 9.0, n)
    low = np.minimum(open_, close) - rng.uniform(3.0, 9.0, n)
    vol = rng.integers(150_000, 950_000, n).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=dates,
    )


class TestCausalSMC(unittest.TestCase):
    def test_causal_swings_prefix_invariance(self) -> None:
        df = _make_multi_wave_ohlcv(120)
        swing_len = 5
        cut = 100

        sw_full, conf_full = _causal_swings(df.reset_index(drop=True), swing_length=swing_len)
        sw_pref, conf_pref = _causal_swings(df.iloc[:cut].reset_index(drop=True), swing_length=swing_len)

        pref_pivots = [
            (i, int(sw_pref["HighLow"].iloc[i]), float(sw_pref["Level"].iloc[i]), conf_pref[i])
            for i in range(cut)
            if pd.notna(sw_pref["HighLow"].iloc[i])
        ]
        full_pivots_confirmed_before_cut = [
            (i, int(sw_full["HighLow"].iloc[i]), float(sw_full["Level"].iloc[i]), conf_full[i])
            for i in range(cut)
            if pd.notna(sw_full["HighLow"].iloc[i]) and conf_full[i] < cut
        ]
        self.assertGreater(len(pref_pivots), 4)
        self.assertEqual(pref_pivots, full_pivots_confirmed_before_cut)

    def test_bos_choch_and_fvg_non_repainting(self) -> None:
        df = _make_multi_wave_ohlcv(120)
        swing_len = 5
        cut = 98

        res_full = compute_causal_smc(df, swing_length=swing_len, intraday=False)
        res_pref = compute_causal_smc(df.iloc[:cut], swing_length=swing_len, intraday=False)

        # Every confirmed event must strictly obey confirmed_idx < len(series)
        for ev in res_full["bos_events"]:
            self.assertLess(ev["confirmed_idx"], len(df))
            self.assertGreaterEqual(ev["confirmed_idx"], ev["broken_idx"])
        for ev in res_pref["bos_events"]:
            self.assertLess(ev["confirmed_idx"], cut)

        bos_pref = [
            (e["swing_idx"], e["broken_idx"], e["type"], e["dir"], e["level"])
            for e in res_pref["bos_events"]
        ]
        bos_full_before_cut = [
            (e["swing_idx"], e["broken_idx"], e["type"], e["dir"], e["level"])
            for e in res_full["bos_events"]
            if e["confirmed_idx"] < cut
        ]
        self.assertGreater(len(bos_pref), 0)
        self.assertEqual(bos_pref, bos_full_before_cut)

        # Every unmitigated FVG confirmed before cut in full run must exist identically in prefix run
        fvg_pref_set = {(f["start_idx"], f["dir"], f["top"], f["bottom"]) for f in res_pref["fvgs"]}
        for f in res_full["fvgs"]:
            if f["confirmed_idx"] < cut and not f["mitigated"]:
                self.assertIn((f["start_idx"], f["dir"], f["top"], f["bottom"]), fvg_pref_set)

    def test_short_dataframe_graceful_neutral(self) -> None:
        df = _make_multi_wave_ohlcv(10)
        res = compute_causal_smc(df, swing_length=5, intraday=False)
        self.assertEqual(res["bias"], "NEUTRAL")
        self.assertEqual(res["latest_structure"], "RANGE")
        self.assertEqual(res["bos_events"], [])

    def test_vwap_and_volume_delta_validity(self) -> None:
        df = _make_multi_wave_ohlcv(80)
        res = compute_causal_smc(df, swing_length=5, intraday=False)
        self.assertIsNotNone(res["latest_vwap"])
        self.assertGreater(res["latest_vwap"], 0.0)
        self.assertTrue(np.isfinite(res["latest_vol_delta"]))
        self.assertGreater(len(res["vwap_series"]), 0)
        self.assertGreater(len(res["vol_delta_series"]), 0)


if __name__ == "__main__":
    unittest.main()
