"""Offline unit tests for Stage B distributed Redis cache, locks, ARQ worker, jobs & Prometheus metrics."""

from __future__ import annotations

import asyncio
import json
import unittest
from unittest.mock import patch

import fakeredis.aioredis as fake_aioredis

import serve_engine
from arthapulse.distributed import DistributedBackend, snapshot_key
from worker import run_radar_job


async def _call_asgi_async(
    path: str,
    method: str = "GET",
    query: str = "",
) -> tuple[int, dict[str, str], bytes]:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": query.encode("ascii"),
        "root_path": "",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 5678),
    }
    sent: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg: dict) -> None:
        sent.append(msg)

    await serve_engine.app(scope, receive, send)
    start = next(m for m in sent if m["type"] == "http.response.start")
    headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in start.get("headers", [])}
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return start["status"], headers, body


def _call_asgi(
    path: str,
    method: str = "GET",
    query: str = "",
) -> tuple[int, dict[str, str], bytes]:
    return asyncio.run(_call_asgi_async(path, method=method, query=query))


class TestStageBDistributed(unittest.TestCase):
    def test_distributed_lock_cooldown_and_json_roundtrip(self) -> None:
        async def _scenario() -> None:
            fake = fake_aioredis.FakeRedis(decode_responses=True)
            backend = DistributedBackend(client=fake)

            ok, ms, err = await backend.ping()
            self.assertTrue(ok)
            self.assertIsNotNone(ms)
            self.assertIsNone(err)

            await backend.set_json("k1", {"hello": "world"}, ttl_sec=60)
            self.assertEqual(await backend.get_json("k1"), {"hello": "world"})

            tok1 = await backend.acquire_lock("scan:test", ttl_ms=30_000)
            self.assertIsNotNone(tok1)
            tok2 = await backend.acquire_lock("scan:test", ttl_ms=30_000)
            self.assertIsNone(tok2)

            # Wrong token cannot release another worker's lock
            self.assertFalse(await backend.release_lock("scan:test", "wrong-token"))
            self.assertTrue(await backend.release_lock("scan:test", tok1))
            tok3 = await backend.acquire_lock("scan:test", ttl_ms=30_000)
            self.assertIsNotNone(tok3)
            await backend.release_lock("scan:test", tok3)

            self.assertTrue(await backend.check_and_mark_cooldown("cd:test", cooldown_sec=10))
            self.assertFalse(await backend.check_and_mark_cooldown("cd:test", cooldown_sec=10))
            await fake.aclose()

        asyncio.run(_scenario())

    def test_worker_run_radar_job_populates_redis_and_job_state(self) -> None:
        fake_snap = {"meta": {"asset_class": "Equity Cash", "universe": "NIFTY 50", "timeframe": "1D"}}

        async def _scenario() -> None:
            fake = fake_aioredis.FakeRedis(decode_responses=True)
            backend = DistributedBackend(client=fake)
            await backend.set_job_state("job123", {"job_id": "job123", "status": "queued"})

            with patch("worker.run_radar", return_value=fake_snap) as m_radar:
                res = await run_radar_job(
                    {"backend": backend},
                    asset_class="Equity Cash",
                    universe="NIFTY 50",
                    timeframe="1D",
                    force_refresh=False,
                    job_id="job123",
                )
            m_radar.assert_called_once()
            self.assertEqual(res["status"], "completed")

            cached = await backend.get_json(snapshot_key("Equity Cash", "NIFTY 50", "1D"))
            self.assertEqual(cached, fake_snap)

            job_state = await backend.get_job_state("job123")
            self.assertIsNotNone(job_state)
            self.assertEqual(job_state["status"], "completed")
            await fake.aclose()

        asyncio.run(_scenario())

    def test_server_distributed_redis_hit_jobs_and_metrics(self) -> None:
        fake_snap = {"meta": {"asset_class": "Equity Cash", "universe": "NIFTY 50", "timeframe": "1D"}}

        async def _scenario() -> None:
            fake = fake_aioredis.FakeRedis(decode_responses=True)
            backend = DistributedBackend(client=fake)
            await backend.set_json(snapshot_key("Equity Cash", "NIFTY 50", "1D"), fake_snap, ttl_sec=120)
            await backend.set_job_state("job999", {"job_id": "job999", "status": "queued"})

            with patch.object(serve_engine, "_DISTRIBUTED", backend):
                st_r, _, body_r = await _call_asgi_async("/ready")
                self.assertEqual(st_r, 200)
                ready_json = json.loads(body_r.decode("utf-8"))
                self.assertEqual(ready_json["mode"], "distributed")
                self.assertTrue(ready_json["redis"]["connected"])

                st_s, hdr_s, body_s = await _call_asgi_async("/api/snapshot")
                self.assertEqual(st_s, 200)
                self.assertEqual(hdr_s.get("x-cache"), "REDIS_HIT")
                self.assertEqual(json.loads(body_s.decode("utf-8")), fake_snap)

                st_j, _, body_j = await _call_asgi_async("/api/jobs/job999")
                self.assertEqual(st_j, 200)
                self.assertEqual(json.loads(body_j.decode("utf-8"))["status"], "queued")

                with patch.object(backend, "enqueue_scan_job", return_value={"job_id": "abc123", "status": "queued"}):
                    st_p, _, body_p = await _call_asgi_async("/api/jobs/scan", method="POST")
                    self.assertEqual(st_p, 202)
                    self.assertEqual(json.loads(body_p.decode("utf-8"))["job_id"], "abc123")

                st_m, hdr_m, body_m = await _call_asgi_async("/metrics")
                self.assertEqual(st_m, 200)
                metrics_text = body_m.decode("utf-8")
                self.assertIn("arthapulse_http_requests_total", metrics_text)
                self.assertIn("arthapulse_cache_events_total", metrics_text)
                self.assertIn("text/plain", hdr_m.get("content-type", ""))

            await fake.aclose()

        asyncio.run(_scenario())

    def test_ready_returns_503_when_redis_configured_but_unreachable(self) -> None:
        broken_backend = DistributedBackend(redis_url="redis://127.0.0.1:1/0")

        async def _ping_fail():
            return False, None, "connection refused"

        with patch.object(serve_engine, "_DISTRIBUTED", broken_backend), patch.object(
            broken_backend, "ping", side_effect=_ping_fail
        ):
            st_r, _, body_r = _call_asgi("/ready")
            self.assertEqual(st_r, 503)
            payload = json.loads(body_r.decode("utf-8"))
            self.assertFalse(payload["ready"])
            self.assertEqual(payload["mode"], "distributed")


if __name__ == "__main__":
    unittest.main()
