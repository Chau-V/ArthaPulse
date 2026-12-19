"""Distributed Redis cache, atomic lock, cooldown & ARQ job backend with standalone fallback."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger("arthapulse.distributed")
IST = timezone(timedelta(hours=5, minutes=30))

_RELEASE_LOCK_LUA = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""


def get_redis_url() -> str:
    return os.environ.get("REDIS_URL", "").strip()


def snapshot_key(asset_class: str, universe: str, timeframe: str) -> str:
    return f"arthapulse:snap:{asset_class}:{universe}:{timeframe}"


def drilldown_key(symbol: str) -> str:
    return f"arthapulse:dd:{symbol.upper()}"


def job_key(job_id: str) -> str:
    return f"arthapulse:job:{job_id}"


def lock_key(name: str) -> str:
    return f"arthapulse:lock:{name}"


def cooldown_key(name: str) -> str:
    return f"arthapulse:cooldown:{name}"


class DistributedBackend:
    """Async Redis + ARQ backend active when REDIS_URL or an explicit Redis client is supplied."""

    def __init__(self, redis_url: str | None = None, client: Any = None) -> None:
        self._explicit_url = redis_url
        self._injected_client = client
        self._clients_by_loop: dict[int, Any] = {}

    @property
    def redis_url(self) -> str:
        return self._explicit_url if self._explicit_url is not None else get_redis_url()

    @property
    def enabled(self) -> bool:
        return self._injected_client is not None or bool(self.redis_url)

    async def get_client(self) -> Any | None:
        if self._injected_client is not None:
            return self._injected_client
        dsn = self.redis_url
        if not dsn:
            return None
        try:
            import redis.asyncio as aioredis
        except ImportError:
            logger.warning("REDIS_URL set but redis package is not installed; falling back to standalone mode")
            return None

        loop_id = id(asyncio.get_running_loop())
        client = self._clients_by_loop.get(loop_id)
        if client is None:
            client = aioredis.from_url(
                dsn,
                decode_responses=True,
                socket_connect_timeout=2.5,
                socket_timeout=3.5,
            )
            self._clients_by_loop[loop_id] = client
        return client

    async def close(self) -> None:
        for client in list(self._clients_by_loop.values()):
            try:
                await client.aclose()
            except Exception:
                pass
        self._clients_by_loop.clear()

    async def ping(self) -> tuple[bool, float | None, str | None]:
        client = await self.get_client()
        if client is None:
            return False, None, "redis disabled"
        t0 = time.perf_counter()
        try:
            ok = bool(await client.ping())
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return ok, ms, None
        except Exception as exc:
            return False, None, str(exc)

    async def get_json(self, key: str) -> Any | None:
        client = await self.get_client()
        if client is None:
            return None
        try:
            raw = await client.get(key)
            if not raw:
                return None
            return json.loads(raw)
        except Exception as exc:
            logger.debug("Redis get_json failed for %s: %s", key, exc)
            return None

    async def set_json(self, key: str, payload: Any, ttl_sec: int = 180) -> bool:
        client = await self.get_client()
        if client is None:
            return False
        try:
            serialized = json.dumps(payload, ensure_ascii=False)
            await client.set(key, serialized, ex=max(1, int(ttl_sec)))
            return True
        except Exception as exc:
            logger.debug("Redis set_json failed for %s: %s", key, exc)
            return False

    async def acquire_lock(self, name: str, ttl_ms: int = 90_000) -> str | None:
        """Acquire a Redis distributed lock using atomic SET NX PX, returning an ownership token."""
        client = await self.get_client()
        if client is None:
            return None
        token = uuid.uuid4().hex
        try:
            acquired = await client.set(lock_key(name), token, nx=True, px=max(1000, int(ttl_ms)))
            return token if acquired else None
        except Exception as exc:
            logger.debug("Redis acquire_lock failed for %s: %s", name, exc)
            return None

    async def release_lock(self, name: str, token: str) -> bool:
        """Release a distributed lock only if the stored token still matches ownership."""
        if not token:
            return False
        client = await self.get_client()
        if client is None:
            return False
        k = lock_key(name)
        try:
            res = await client.eval(_RELEASE_LOCK_LUA, 1, k, token)
            return bool(res)
        except Exception:
            # Fallback if Lua engine (e.g., lupa in minimal fakeredis) is absent
            try:
                cur = await client.get(k)
                if cur == token:
                    return bool(await client.delete(k))
                return False
            except Exception:
                return False

    async def check_and_mark_cooldown(self, name: str, cooldown_sec: int = 10) -> bool:
        """Claim a distributed cooldown slot; returns True if allowed, False if cooling down."""
        if cooldown_sec <= 0:
            return True
        client = await self.get_client()
        if client is None:
            return True
        try:
            claimed = await client.set(cooldown_key(name), "1", nx=True, ex=int(cooldown_sec))
            return bool(claimed)
        except Exception:
            return True

    async def set_job_state(self, job_id: str, state: dict[str, Any], ttl_sec: int = 3600) -> bool:
        return await self.set_json(job_key(job_id), state, ttl_sec=ttl_sec)

    async def get_job_state(self, job_id: str) -> dict[str, Any] | None:
        val = await self.get_json(job_key(job_id))
        return val if isinstance(val, dict) else None

    async def enqueue_scan_job(
        self,
        asset_class: str,
        universe: str,
        timeframe: str,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        """Persist queued job metadata in Redis and enqueue execution onto the ARQ worker pool."""
        job_id = uuid.uuid4().hex[:16]
        state: dict[str, Any] = {
            "job_id": job_id,
            "status": "queued",
            "asset_class": asset_class,
            "universe": universe,
            "timeframe": timeframe,
            "force_refresh": force_refresh,
            "result_key": snapshot_key(asset_class, universe, timeframe),
            "created_at": datetime.now(IST).isoformat(timespec="seconds"),
            "completed_at": None,
            "error": None,
        }
        await self.set_job_state(job_id, state)

        dsn = self.redis_url
        if dsn and self._injected_client is None:
            from arq import create_pool
            from arq.connections import RedisSettings

            pool = await create_pool(RedisSettings.from_dsn(dsn))
            try:
                await pool.enqueue_job(
                    "run_radar_job",
                    asset_class,
                    universe,
                    timeframe,
                    force_refresh,
                    job_id,
                    _job_id=job_id,
                )
            finally:
                await pool.aclose()
        return state

    async def queue_depth(self) -> int | None:
        client = await self.get_client()
        if client is None:
            return None
        try:
            return int(await client.zcard("arq:queue"))
        except Exception:
            return None
