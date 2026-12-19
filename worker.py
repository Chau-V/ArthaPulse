#!/usr/bin/env python3
"""ARQ async background worker for ArthaPulse distributed snapshot inference."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from arq import cron
from arq.connections import RedisSettings

from arthapulse.distributed import DistributedBackend, snapshot_key
from arthapulse.engine import run_radar
from arthapulse.metrics import record_scan

logger = logging.getLogger("arthapulse.worker")
IST = timezone(timedelta(hours=5, minutes=30))


def _cache_ttl_sec() -> int:
    return max(60, int(float(os.environ.get("ARTHAPULSE_CACHE_TTL_SEC", "180"))))


async def startup(ctx: dict[str, Any]) -> None:
    if "backend" not in ctx:
        ctx["backend"] = DistributedBackend()
    logger.info("ArthaPulse worker started (redis_enabled=%s)", ctx["backend"].enabled)


async def shutdown(ctx: dict[str, Any]) -> None:
    backend: DistributedBackend | None = ctx.get("backend")
    if backend is not None:
        await backend.close()


async def run_radar_job(
    ctx: dict[str, Any],
    asset_class: str = "Equity Cash",
    universe: str = "NIFTY 50",
    timeframe: str = "1D",
    force_refresh: bool = False,
    job_id: str | None = None,
) -> dict[str, Any]:
    """Execute one radar inference job, cache result in Redis, and update job state."""
    backend: DistributedBackend = ctx.get("backend") or DistributedBackend()
    lock_name = f"scan:{asset_class}:{universe}:{timeframe}"
    t0 = time.perf_counter()

    if job_id:
        prior = await backend.get_job_state(job_id) or {}
        await backend.set_job_state(
            job_id,
            {
                **prior,
                "job_id": job_id,
                "status": "running",
                "asset_class": asset_class,
                "universe": universe,
                "timeframe": timeframe,
                "started_at": datetime.now(IST).isoformat(timespec="seconds"),
            },
        )

    token = await backend.acquire_lock(lock_name, ttl_ms=120_000)
    if token is None and not force_refresh:
        # Another worker already holds the scan lock; wait briefly and reuse its cached snapshot
        for _ in range(25):
            await asyncio.sleep(0.25)
            existing = await backend.get_json(snapshot_key(asset_class, universe, timeframe))
            if existing is not None:
                if job_id:
                    await backend.set_job_state(
                        job_id,
                        {
                            "job_id": job_id,
                            "status": "completed",
                            "asset_class": asset_class,
                            "universe": universe,
                            "timeframe": timeframe,
                            "result_key": snapshot_key(asset_class, universe, timeframe),
                            "completed_at": datetime.now(IST).isoformat(timespec="seconds"),
                            "deduplicated": True,
                        },
                    )
                return {
                    "status": "deduplicated",
                    "result_key": snapshot_key(asset_class, universe, timeframe),
                }

    try:
        snap = await asyncio.to_thread(
            run_radar,
            asset_class,
            universe,
            timeframe,
            True,
            force_refresh,
            False,
        )
        elapsed = time.perf_counter() - t0
        record_scan(asset_class, timeframe, elapsed)
        res_key = snapshot_key(asset_class, universe, timeframe)
        await backend.set_json(res_key, snap, ttl_sec=_cache_ttl_sec())

        summary = {
            "job_id": job_id,
            "status": "completed",
            "asset_class": asset_class,
            "universe": universe,
            "timeframe": timeframe,
            "result_key": res_key,
            "elapsed_sec": round(elapsed, 2),
            "completed_at": datetime.now(IST).isoformat(timespec="seconds"),
            "error": None,
        }
        if job_id:
            await backend.set_job_state(job_id, summary)
        return summary
    except Exception as exc:
        logger.exception("run_radar_job failed for %s/%s/%s", asset_class, universe, timeframe)
        err_state = {
            "job_id": job_id,
            "status": "failed",
            "asset_class": asset_class,
            "universe": universe,
            "timeframe": timeframe,
            "completed_at": datetime.now(IST).isoformat(timespec="seconds"),
            "error": str(exc),
        }
        if job_id:
            await backend.set_job_state(job_id, err_state)
        raise
    finally:
        if token is not None:
            await backend.release_lock(lock_name, token)


async def cron_warmup_default(ctx: dict[str, Any]) -> dict[str, Any]:
    """Scheduled background refresh keeping default NIFTY 50 snapshot warm in Redis."""
    return await run_radar_job(ctx, "Equity Cash", "NIFTY 50", "1D", False, None)


class WorkerSettings:
    functions = [run_radar_job]
    cron_jobs = [cron(cron_warmup_default, minute={0, 15, 30, 45})]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
    max_jobs = int(os.environ.get("ARTHAPULSE_WORKER_CONCURRENCY", "4"))
    job_timeout = int(os.environ.get("ARTHAPULSE_JOB_TIMEOUT_SEC", "120"))
