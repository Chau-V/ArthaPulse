#!/usr/bin/env python3
"""Local live inference & API server for ArthaPulse (Starlette + Uvicorn)."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import socket
import sys
import threading
import time
import uuid
import webbrowser
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from arthapulse.cache_utils import SingleFlightCache, atomic_read_json
from arthapulse.config import INSTITUTIONAL_CACHE_PATH, SNAPSHOT_CACHE_PATH
from arthapulse.distributed import DistributedBackend, drilldown_key, snapshot_key
from arthapulse.engine import build_symbol_drilldown, run_radar
from arthapulse.institutional_feeds import get_institutional_context
from arthapulse.metrics import (
    export_metrics,
    record_cache,
    record_http,
    record_job_enqueued,
    record_scan,
)
from arthapulse.renderer import render_engine_html

logger = logging.getLogger("arthapulse.server")

REPO_URL = os.environ.get(
    "ARTHAPULSE_REPO_URL",
    "https://github.com/Chau-V/ArthaPulse-agentic-quant-causal-engine",
)

_CACHE_TTL_SEC = float(os.environ.get("ARTHAPULSE_CACHE_TTL_SEC", "180"))
_REFRESH_COOLDOWN_SEC = float(os.environ.get("ARTHAPULSE_REFRESH_COOLDOWN_SEC", "10"))
_ROUTE_TIMEOUT_SEC = float(os.environ.get("ARTHAPULSE_ROUTE_TIMEOUT_SEC", "90"))

_SNAPSHOT_CACHE = SingleFlightCache(ttl_sec=_CACHE_TTL_SEC, cooldown_sec=_REFRESH_COOLDOWN_SEC)
_DRILLDOWN_CACHE = SingleFlightCache(ttl_sec=_CACHE_TTL_SEC, cooldown_sec=5.0)
_DISTRIBUTED = DistributedBackend()
_LOCAL_JOBS: dict[str, dict[str, Any]] = {}


def _log_event(event: str, **fields: Any) -> None:
    payload = {"event": event, **fields}
    logger.info(json.dumps(payload, default=str))


def _seed_cache_from_disk() -> None:
    if SNAPSHOT_CACHE_PATH.exists():
        try:
            age = time.time() - SNAPSHOT_CACHE_PATH.stat().st_mtime
            if age < 1800:
                snap = atomic_read_json(SNAPSHOT_CACHE_PATH)
                m = snap.get("meta", {})
                key = (
                    m.get("asset_class", "Equity Cash"),
                    m.get("universe", "NIFTY 50"),
                    m.get("timeframe", "1D"),
                )
                _SNAPSHOT_CACHE.seed(key, snap, timestamp=time.time() - age)
        except Exception:
            pass


_seed_cache_from_disk()


def _get_snapshot_with_status(
    asset_class: str,
    universe: str,
    timeframe: str,
    force_refresh: bool = False,
) -> tuple[dict[str, Any], str]:
    key = (asset_class, universe, timeframe)

    def _compute() -> dict[str, Any]:
        return run_radar(
            asset_class=asset_class,
            universe=universe,
            timeframe=timeframe,
            refresh_institutional=True,
            force_institutional=force_refresh,
            preload_intraday_modals=False,
        )

    return _SNAPSHOT_CACHE.get_or_run(key, _compute, force_refresh=force_refresh)


def _get_snapshot(
    asset_class: str,
    universe: str,
    timeframe: str,
    force_refresh: bool = False,
) -> dict[str, Any]:
    snap, _status = _get_snapshot_with_status(
        asset_class=asset_class,
        universe=universe,
        timeframe=timeframe,
        force_refresh=force_refresh,
    )
    return snap


def _resolve_yf_symbol(symbol: str) -> str:
    if symbol == "NIFTY":
        return "^NSEI"
    if symbol == "BANKNIFTY":
        return "^NSEBANK"
    if symbol == "SENSEX":
        return "^BSESN"
    if "." in symbol or "=" in symbol or "^" in symbol:
        return symbol
    return f"{symbol}.NS"


def _get_drilldown_with_status(symbol: str) -> tuple[dict[str, Any], str]:
    yf_symbol = _resolve_yf_symbol(symbol)

    def _compute() -> dict[str, Any]:
        inst_ctx = get_institutional_context(False)
        return build_symbol_drilldown(
            symbol,
            yf_symbol,
            {"display": symbol, "sector": "", "price": None, "change_pct": 0.0},
            inst_ctx,
            None,
        )

    return _DRILLDOWN_CACHE.get_or_run(symbol, _compute, force_refresh=False)


class RequestTelemetryMiddleware(BaseHTTPMiddleware):
    """Attach X-Request-ID and X-Process-Time-Ms headers and emit structured access logs & metrics."""

    async def dispatch(self, request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        t0 = time.perf_counter()
        response = await call_next(request)
        elapsed_sec = max(0.0, time.perf_counter() - t0)
        elapsed_ms = round(elapsed_sec * 1000.0, 2)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        record_http(request.method, request.url.path, response.status_code, elapsed_sec)
        _log_event(
            "http_request",
            request_id=req_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=elapsed_ms,
        )
        return response


async def _async_get_snapshot(
    asset_class: str,
    universe: str,
    timeframe: str,
    force_refresh: bool = False,
) -> tuple[dict[str, Any], str]:
    """Resolve snapshot via distributed Redis cache/lock when enabled, else single-flight local cache."""
    if not _DISTRIBUTED.enabled:
        t0 = time.perf_counter()
        snap, status = await asyncio.to_thread(
            _get_snapshot_with_status, asset_class, universe, timeframe, force_refresh
        )
        record_cache("snapshot", status)
        if status == "MISS":
            record_scan(asset_class, timeframe, time.perf_counter() - t0)
        return snap, status

    r_key = snapshot_key(asset_class, universe, timeframe)
    if not force_refresh:
        cached = await _DISTRIBUTED.get_json(r_key)
        if cached is not None:
            record_cache("snapshot", "REDIS_HIT")
            return cached, "REDIS_HIT"
    else:
        allowed = await _DISTRIBUTED.check_and_mark_cooldown(
            f"snap:{asset_class}:{universe}:{timeframe}", int(_REFRESH_COOLDOWN_SEC)
        )
        if not allowed:
            cached = await _DISTRIBUTED.get_json(r_key)
            if cached is not None:
                record_cache("snapshot", "COOLDOWN")
                return cached, "COOLDOWN"

    lock_name = f"scan:{asset_class}:{universe}:{timeframe}"
    token = await _DISTRIBUTED.acquire_lock(lock_name, ttl_ms=int(_ROUTE_TIMEOUT_SEC * 1000))
    if token is None:
        # Another worker is computing this exact slice; wait briefly for Redis population
        for _ in range(30):
            await asyncio.sleep(0.25)
            cached = await _DISTRIBUTED.get_json(r_key)
            if cached is not None:
                record_cache("snapshot", "COALESCED")
                return cached, "COALESCED"

    try:
        t0 = time.perf_counter()
        snap, status = await asyncio.to_thread(
            _get_snapshot_with_status, asset_class, universe, timeframe, force_refresh
        )
        if status == "MISS":
            record_scan(asset_class, timeframe, time.perf_counter() - t0)
        await _DISTRIBUTED.set_json(r_key, snap, ttl_sec=max(60, int(_CACHE_TTL_SEC)))
        record_cache("snapshot", status)
        return snap, status
    finally:
        if token is not None:
            await _DISTRIBUTED.release_lock(lock_name, token)


async def _async_get_drilldown(symbol: str) -> tuple[dict[str, Any], str]:
    if _DISTRIBUTED.enabled:
        r_key = drilldown_key(symbol)
        cached = await _DISTRIBUTED.get_json(r_key)
        if cached is not None:
            record_cache("drilldown", "REDIS_HIT")
            return cached, "REDIS_HIT"
        payload, status = await asyncio.to_thread(_get_drilldown_with_status, symbol)
        await _DISTRIBUTED.set_json(r_key, payload, ttl_sec=max(60, int(_CACHE_TTL_SEC)))
        record_cache("drilldown", status)
        return payload, status

    payload, status = await asyncio.to_thread(_get_drilldown_with_status, symbol)
    record_cache("drilldown", status)
    return payload, status


async def homepage(request) -> HTMLResponse:
    asset_class = request.query_params.get("asset_class", "Equity Cash")
    universe = request.query_params.get("universe", "NIFTY 50")
    timeframe = request.query_params.get("timeframe", "1D")
    try:
        snap, cache_status = await asyncio.wait_for(
            _async_get_snapshot(asset_class, universe, timeframe, False),
            timeout=_ROUTE_TIMEOUT_SEC,
        )
    except TimeoutError:
        return HTMLResponse("<h1>504 Gateway Timeout</h1><p>Snapshot scan exceeded deadline.</p>", status_code=504)
    html = render_engine_html(snap, live_api_base="")
    return HTMLResponse(html, headers={"X-Cache": cache_status})


async def api_snapshot(request) -> JSONResponse:
    asset_class = request.query_params.get("asset_class", "Equity Cash")
    universe = request.query_params.get("universe", "NIFTY 50")
    timeframe = request.query_params.get("timeframe", "1D")
    refresh = request.query_params.get("refresh", "0") == "1"
    try:
        snap, cache_status = await asyncio.wait_for(
            _async_get_snapshot(asset_class, universe, timeframe, refresh),
            timeout=_ROUTE_TIMEOUT_SEC,
        )
    except TimeoutError:
        return JSONResponse({"error": "Snapshot computation timed out"}, status_code=504)
    return JSONResponse(snap, headers={"X-Cache": cache_status})


async def api_drilldown(request) -> JSONResponse:
    symbol = request.query_params.get("symbol", "NIFTY").upper()
    try:
        payload, cache_status = await asyncio.wait_for(
            _async_get_drilldown(symbol),
            timeout=_ROUTE_TIMEOUT_SEC,
        )
    except TimeoutError:
        return JSONResponse({"error": f"Drilldown timed out for {symbol}"}, status_code=504)
    return JSONResponse(payload, headers={"X-Cache": cache_status})


async def _run_local_bg_job(job_id: str, asset_class: str, universe: str, timeframe: str, force_refresh: bool) -> None:
    _LOCAL_JOBS[job_id]["status"] = "running"
    try:
        await asyncio.to_thread(_get_snapshot_with_status, asset_class, universe, timeframe, force_refresh)
        _LOCAL_JOBS[job_id]["status"] = "completed"
        _LOCAL_JOBS[job_id]["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    except Exception as exc:
        _LOCAL_JOBS[job_id]["status"] = "failed"
        _LOCAL_JOBS[job_id]["error"] = str(exc)


async def api_jobs_scan(request) -> JSONResponse:
    asset_class = request.query_params.get("asset_class", "Equity Cash")
    universe = request.query_params.get("universe", "NIFTY 50")
    timeframe = request.query_params.get("timeframe", "1D")
    refresh = request.query_params.get("refresh", "0") == "1"
    record_job_enqueued(asset_class, universe, timeframe)

    if _DISTRIBUTED.enabled:
        state = await _DISTRIBUTED.enqueue_scan_job(asset_class, universe, timeframe, refresh)
        return JSONResponse(state, status_code=202)

    job_id = uuid.uuid4().hex[:16]
    state = {
        "job_id": job_id,
        "status": "queued",
        "asset_class": asset_class,
        "universe": universe,
        "timeframe": timeframe,
        "force_refresh": refresh,
        "mode": "standalone",
    }
    _LOCAL_JOBS[job_id] = state
    asyncio.create_task(_run_local_bg_job(job_id, asset_class, universe, timeframe, refresh))
    return JSONResponse(state, status_code=202)


async def api_job_status(request) -> JSONResponse:
    job_id = request.path_params["job_id"]
    if _DISTRIBUTED.enabled:
        state = await _DISTRIBUTED.get_job_state(job_id)
        if state is None:
            return JSONResponse({"error": "Job not found", "job_id": job_id}, status_code=404)
        return JSONResponse(state)
    state = _LOCAL_JOBS.get(job_id)
    if state is None:
        return JSONResponse({"error": "Job not found", "job_id": job_id}, status_code=404)
    return JSONResponse(state)


async def health(_request) -> JSONResponse:
    mode = "distributed" if _DISTRIBUTED.enabled else "standalone"
    return JSONResponse({"status": "ok", "service": "ArthaPulse", "mode": mode})


async def ready(_request) -> JSONResponse:
    inst_age = None
    if INSTITUTIONAL_CACHE_PATH.exists():
        inst_age = round(max(0.0, time.time() - INSTITUTIONAL_CACHE_PATH.stat().st_mtime), 2)

    mode = "distributed" if _DISTRIBUTED.enabled else "standalone"
    redis_info: dict[str, Any] = {"enabled": _DISTRIBUTED.enabled}
    is_ready = True
    if _DISTRIBUTED.enabled:
        ok, ping_ms, err = await _DISTRIBUTED.ping()
        q_depth = await _DISTRIBUTED.queue_depth() if ok else None
        redis_info.update({"connected": ok, "ping_ms": ping_ms, "queue_depth": q_depth, "error": err})
        is_ready = ok

    body = {
        "ready": is_ready,
        "service": "ArthaPulse",
        "mode": mode,
        "redis": redis_info,
        "snapshot_cache": _SNAPSHOT_CACHE.stats(),
        "drilldown_cache": _DRILLDOWN_CACHE.stats(),
        "institutional_disk_cache_age_sec": inst_age,
        "cpu_workers": os.environ.get("ARTHAPULSE_CPU_WORKERS", "auto"),
    }
    return JSONResponse(body, status_code=200 if is_ready else 503)


async def metrics_endpoint(_request) -> Response:
    payload, content_type = export_metrics()
    return Response(content=payload, media_type=content_type)


@asynccontextmanager
async def _app_lifespan(_app: Starlette):
    yield
    await _DISTRIBUTED.close()


app = Starlette(
    routes=[
        Route("/", homepage),
        Route("/api/snapshot", api_snapshot),
        Route("/api/drilldown", api_drilldown),
        Route("/api/jobs/scan", api_jobs_scan, methods=["POST"]),
        Route("/api/jobs/{job_id}", api_job_status, methods=["GET"]),
        Route("/health", health),
        Route("/ready", ready),
        Route("/metrics", metrics_endpoint),
    ],
    lifespan=_app_lifespan,
)
app.add_middleware(RequestTelemetryMiddleware)


def _open_browser_when_ready(host: str, port: int) -> None:
    """Wait until Uvicorn accepts TCP connections, then open the engine page once."""
    probe_host = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    url = f"http://{probe_host}:{port}"
    deadline = time.time() + 12.0
    while time.time() < deadline:
        try:
            with socket.create_connection((probe_host, port), timeout=0.4):
                webbrowser.open_new_tab(url)
                return
        except OSError:
            time.sleep(0.2)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run ArthaPulse local live engine & API server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5678)
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser tab.")
    args = parser.parse_args()
    print(f"Thank you for using ArthaPulse ⭐ Please show your support by giving a star on the GitHub repository: {REPO_URL}")
    print(f"ArthaPulse Engine Server starting at http://{args.host}:{args.port}")
    if not args.no_browser:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(args.host, args.port),
            daemon=True,
        ).start()
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
