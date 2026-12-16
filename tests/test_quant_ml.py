"""Tests for MAD Volume Z-Score, 6-D IsolationForest anomaly scoring, and displacement curves."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from arthapulse.quant_ml import (
    compute_displacement_curve,
    compute_dot_matrix,
    compute_mad_volume_zscore,
    extract_anomaly_features,
    score_isolation_forest,
)


def _sample_df(n: int = 80, drift: float = 1.5, vol_base: float = 500_000.0, spike_last: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.date_range("2026-01-01", periods=n, freq="B")
    close = 1000.0 + np.cumsum(np.full(n, drift) + rng.normal(0.0, 3.5, n))
    open_ = close - drift * 0.5
    high = np.maximum(open_, close) + rng.uniform(2.0, 6.0, n)
    low = np.minimum(open_, close) - rng.uniform(2.0, 6.0, n)
    vol = rng.normal(vol_base, vol_base * 0.1, n).clip(min=10_000.0)
    if spike_last:
        open_[-1] = close[-2] + 30.0
        close[-1] = open_[-1] + 55.0
        high[-1] = close[-1] + 5.0
        low[-1] = open_[-1] - 2.0
        vol[-1] = vol_base * 9.0
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=dates,
    )


class TestQuantML(unittest.TestCase):
    def test_mad_volume_zscore_excludes_current_bar_and_clips(self) -> None:
        base_vols = [100_000.0] * 59 + [2_000_000.0]
        z_spike = compute_mad_volume_zscore(pd.Series(base_vols), window=60)
        self.assertEqual(z_spike, 12.0)  # clipped at upper bound +12.0

        # Injecting one historical extreme outlier into prior window must not destroy MAD robustness
        outlier_hist = [100_000.0] * 57 + [9_000_000.0, 102_000.0, 500_000.0]
        z_robust = compute_mad_volume_zscore(pd.Series(outlier_hist), window=60)
        self.assertGreater(z_robust, 10.0)

        # Short series safely returns 0.0
        self.assertEqual(compute_mad_volume_zscore(pd.Series([100.0] * 5)), 0.0)

    def test_extract_anomaly_features_and_isolation_forest(self) -> None:
        items = []
        for i in range(18):
            df_norm = _sample_df(60, drift=0.4 if i % 2 == 0 else -0.4, vol_base=400_000.0 + i * 5000.0)
            vz = compute_mad_volume_zscore(df_norm["volume"])
            feat = extract_anomaly_features(df_norm, vz, delivery_delta=1.0)
            self.assertEqual(len(feat), 6)
            items.append({"symbol": f"NORM_{i}", "mad_vol_z": vz, "_ml_features": feat})

        # Add extreme institutional shock stock
        df_shock = _sample_df(60, drift=0.5, vol_base=400_000.0, spike_last=True)
        vz_shock = compute_mad_volume_zscore(df_shock["volume"])
        feat_shock = extract_anomaly_features(df_shock, vz_shock, delivery_delta=25.0)
        self.assertEqual(len(feat_shock), 6)
        items.append({"symbol": "SHOCK", "mad_vol_z": vz_shock, "_ml_features": feat_shock})

        score_isolation_forest(items)
        shock_item = next(x for x in items if x["symbol"] == "SHOCK")
        self.assertTrue(shock_item["is_anomaly"])
        self.assertGreaterEqual(shock_item["anomaly_score"], 85)
        for it in items:
            self.assertGreaterEqual(it["anomaly_score"], 0)
            self.assertLessEqual(it["anomaly_score"], 100)

    def test_displacement_curve_polarity_and_dot_matrix(self) -> None:
        df_up = _sample_df(60, drift=4.0)
        df_dn = _sample_df(60, drift=-4.0)

        c_up = compute_displacement_curve(df_up, points=24)
        c_dn = compute_displacement_curve(df_dn, points=24)
        self.assertEqual(len(c_up), 24)
        self.assertEqual(len(c_dn), 24)
        self.assertGreater(c_up[-1], 0.0)
        self.assertLess(c_dn[-1], 0.0)
        self.assertTrue(all(-4.5 <= v <= 4.5 for v in c_up + c_dn))

        dots = compute_dot_matrix(df_up, bars=12)
        self.assertEqual(len(dots), 12)
        self.assertTrue(all(d in (-1, 0, 1) for d in dots))


if __name__ == "__main__":
    unittest.main()
