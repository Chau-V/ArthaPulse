"""Unit tests for the reproducible causal-ablation benchmark script."""

from __future__ import annotations

import unittest

from scripts.evaluate_causal_ablation import run_ablation


class TestCausalAblationBenchmark(unittest.TestCase):
    def test_offline_ablation_confirms_zero_causal_violations(self) -> None:
        res = run_ablation(offline=True, lookback_prefixes=6, offline_n=8)
        la = res["leakage_audit"]
        ml = res["ml_and_latency"]
        self.assertGreater(la["prefix_truncations_evaluated"], 0)
        self.assertEqual(la["causal_prefix_violations"], 0)
        self.assertEqual(la["causal_violation_pct"], 0.0)
        self.assertGreater(la["noncausal_mutated_prefixes"], 0)
        self.assertEqual(ml["cross_section_n"], 8)
        self.assertGreater(ml["anomalies_flagged"], 0)


if __name__ == "__main__":
    unittest.main()
