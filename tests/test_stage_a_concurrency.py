"""Offline unit tests for Stage A concurrency, atomic I/O, parallel scan & server probes."""

from __future__ import annotations

import asyncio
import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from arthapulse.cache_utils import SingleFlightCache, atomic_read_json, atomic_write_json
from arthapulse.engine import _execute_symbol_tasks
from serve_engine import app


def _call_asgi(path: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], dict]:
    """Invoke the Starlette ASGI app directly without requiring httpx."""
    raw_headers = [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in (headers or {}).items()]
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": raw_headers,
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 5678),
    }
    sent: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg: dict) -> None:
        sent.append(msg)

    asyncio.run(app(scope, receive, send))
    start = next(m for m in sent if m["type"] == "http.response.start")
    resp_headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in start.get("headers", [])}
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return start["status"], resp_headers, json.loads(body.decode("utf-8"))


def _synthetic_ohlcv(n: int = 80, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2026-01-01", periods=n, freq="B")
    close = 100.0 * np.cumprod(1.0 + rng.normal(0.0005, 0.012, size=n))
    open_p = np.roll(close, 1)
    open_p[0] = close[0]
    high = np.maximum(open_p, close) * (1.0 + rng.uniform(0.001, 0.015, size=n))
    low = np.minimum(open_p, close) * (1.0 - rng.uniform(0.001, 0.015, size=n))
    vol = rng.integers(100_000, 900_000, size=n).astype(float)
    return pd.DataFrame(
        {"open": open_p, "high": high, "low": low, "close": close, "volume": vol},
        index=idx,
    )


class TestStageAConcurrency(unittest.TestCase):
    def test_atomic_write_json_under_concurrent_readers_and_writers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "concurrent_cache.json"
            atomic_write_json(target, {"seq": 0, "items": list(range(50))})
            errors: list[Exception] = []

            def _writer(tid: int) -> None:
                try:
                    for step in range(1, 15):
                        atomic_write_json(target, {"seq": tid * 100 + step, "items": list(range(50))})
                except Exception as exc:
                    errors.append(exc)

            def _reader() -> None:
                try:
                    for _ in range(30):
                        parsed = atomic_read_json(target)
                        self.assertEqual(len(parsed["items"]), 50)
                except Exception as exc:
                    errors.append(exc)

            with ThreadPoolExecutor(max_workers=8) as pool:
                futs = [pool.submit(_writer, i) for i in range(4)] + [pool.submit(_reader) for _ in range(4)]
                for f in futs:
                    f.result()

            self.assertEqual(errors, [])
            leftovers = [p for p in Path(td).iterdir() if p.suffix == ".tmp"]
            self.assertEqual(leftovers, [])

    def test_single_flight_cache_coalesces_stampede_and_respects_cooldown(self) -> None:
        cache = SingleFlightCache(ttl_sec=60.0, cooldown_sec=5.0)
        calls = 0
        calls_lock = threading.Lock()

        def _slow_compute() -> dict[str, int]:
            nonlocal calls
            with calls_lock:
                calls += 1
            time.sleep(0.12)
            return {"value": 42}

        with ThreadPoolExecutor(max_workers=10) as pool:
            results = list(
                pool.map(
                    lambda _i: cache.get_or_run(("Equity Cash", "NIFTY 50", "1D"), _slow_compute),
                    range(10),
                )
            )

        self.assertEqual(calls, 1)
        statuses = [status for _val, status in results]
        self.assertEqual(statuses.count("MISS"), 1)
        self.assertEqual(statuses.count("COALESCED"), 9)

        # Warm hit
        val_hit, status_hit = cache.get_or_run(("Equity Cash", "NIFTY 50", "1D"), _slow_compute)
        self.assertEqual(val_hit["value"], 42)
        self.assertEqual(status_hit, "HIT")
        self.assertEqual(calls, 1)

        # Force refresh executes once, then immediate second force refresh hits cooldown
        _, status_force = cache.get_or_run(
            ("Equity Cash", "NIFTY 50", "1D"), _slow_compute, force_refresh=True
        )
        self.assertEqual(status_force, "MISS")
        self.assertEqual(calls, 2)

        _, status_cooldown = cache.get_or_run(
            ("Equity Cash", "NIFTY 50", "1D"), _slow_compute, force_refresh=True
        )
        self.assertEqual(status_cooldown, "COOLDOWN")
        self.assertEqual(calls, 2)

    def test_execute_symbol_tasks_thread_matches_serial(self) -> None:
        tasks = []
        for idx in range(10):
            df = _synthetic_ohlcv(n=80, seed=10 + idx)
            it = {
                "symbol": f"SYM{idx}",
                "yf_symbol": f"SYM{idx}.NS",
                "display": f"SYM{idx}",
                "sector": "IT",
                "is_fno": True,
                "unit": "INR",
            }
            tasks.append((it, df, df, False, 5, {}, {}, False, None))

        serial_items, serial_dt = _execute_symbol_tasks(tasks, max_workers=1, parallel_mode="serial")
        thread_items, thread_dt = _execute_symbol_tasks(tasks, max_workers=4, parallel_mode="thread")

        self.assertEqual(serial_dt, thread_dt)
        self.assertEqual(len(serial_items), 10)
        self.assertEqual(len(thread_items), 10)
        self.assertEqual([x["symbol"] for x in serial_items], [x["symbol"] for x in thread_items])
        self.assertEqual(
            [x["mad_vol_z"] for x in serial_items],
            [x["mad_vol_z"] for x in thread_items],
        )

    def test_server_health_ready_and_telemetry_headers(self) -> None:
        status_h, hdrs_h, body_h = _call_asgi("/health")
        self.assertEqual(status_h, 200)
        self.assertEqual(body_h["status"], "ok")
        self.assertIn("x-request-id", hdrs_h)
        self.assertIn("x-process-time-ms", hdrs_h)

        status_r, _hdrs_r, body_r = _call_asgi("/ready")
        self.assertEqual(status_r, 200)
        self.assertTrue(body_r["ready"])
        self.assertIn("snapshot_cache", body_r)
        self.assertIn("drilldown_cache", body_r)

        fake_snap = {"meta": {"asset_class": "Equity Cash", "universe": "NIFTY 50", "timeframe": "1D"}}
        with patch("serve_engine._get_snapshot_with_status", return_value=(fake_snap, "HIT")):
            status_s, hdrs_s, body_s = _call_asgi("/api/snapshot", headers={"X-Request-ID": "trace-abc"})
            self.assertEqual(status_s, 200)
            self.assertEqual(hdrs_s.get("x-cache"), "HIT")
            self.assertEqual(hdrs_s.get("x-request-id"), "trace-abc")
            self.assertEqual(body_s, fake_snap)


if __name__ == "__main__":
    unittest.main()
