#!/usr/bin/env python3
"""Local live inference & API server for ArthaPulse (Starlette + Uvicorn)."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import sys
import threading
import time
import webbrowser
from typing import Any

import uvicorn
from starlette.applications import Starlette
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from arthapulse.config import SNAPSHOT_CACHE_PATH
from arthapulse.engine import build_symbol_drilldown, run_radar
from arthapulse.institutional_feeds import get_institutional_context
from arthapulse.renderer import render_dashboard_html

REPO_URL = os.environ.get(
    "ARTHAPULSE_REPO_URL",
    "https://github.com/Chau-V/ArthaPulse-agentic-quant-causal-engine",
)

_SNAPSHOT_CACHE: dict[tuple[str, str, str], tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SEC = 180.0


def _seed_cache_from_disk() -> None:
    if SNAPSHOT_CACHE_PATH.exists():
        try:
            age = time.time() - SNAPSHOT_CACHE_PATH.stat().st_mtime
            if age < 1800:
                snap = json.loads(SNAPSHOT_CACHE_PATH.read_text(encoding="utf-8"))
                m = snap.get("meta", {})
                key = (
                    m.get("asset_class", "Equity Cash"),
                    m.get("universe", "NIFTY 50"),
                    m.get("timeframe", "1D"),
                )
                _SNAPSHOT_CACHE[key] = (time.time() - age, snap)
        except Exception:
            pass


_seed_cache_from_disk()


def _get_snapshot(
    asset_class: str,
    universe: str,
    timeframe: str,
    force_refresh: bool = False,
) -> dict[str, Any]:
    key = (asset_class, universe, timeframe)
    now = time.time()
    if not force_refresh and key in _SNAPSHOT_CACHE:
        ts, snap = _SNAPSHOT_CACHE[key]
        if now - ts < _CACHE_TTL_SEC:
            return snap
    snap = run_radar(
        asset_class=asset_class,
        universe=universe,
        timeframe=timeframe,
        refresh_institutional=True,
        force_institutional=force_refresh,
        preload_intraday_modals=False,
    )
    _SNAPSHOT_CACHE[key] = (now, snap)
    return snap


async def homepage(request) -> HTMLResponse:
    asset_class = request.query_params.get("asset_class", "Equity Cash")
    universe = request.query_params.get("universe", "NIFTY 50")
    timeframe = request.query_params.get("timeframe", "1D")
    snap = await asyncio.to_thread(_get_snapshot, asset_class, universe, timeframe, False)
    html = render_dashboard_html(snap, live_api_base="")
    return HTMLResponse(html)


async def api_snapshot(request) -> JSONResponse:
    asset_class = request.query_params.get("asset_class", "Equity Cash")
    universe = request.query_params.get("universe", "NIFTY 50")
    timeframe = request.query_params.get("timeframe", "1D")
    refresh = request.query_params.get("refresh", "0") == "1"
    snap = await asyncio.to_thread(_get_snapshot, asset_class, universe, timeframe, refresh)
    return JSONResponse(snap)


async def api_drilldown(request) -> JSONResponse:
    symbol = request.query_params.get("symbol", "NIFTY").upper()
    yf_symbol = (
        "^NSEI"
        if symbol == "NIFTY"
        else (
            "^NSEBANK"
            if symbol == "BANKNIFTY"
            else (
                "^BSESN"
                if symbol == "SENSEX"
                else (symbol if "." in symbol or "=" in symbol or "^" in symbol else f"{symbol}.NS")
            )
        )
    )
    inst_ctx = await asyncio.to_thread(get_institutional_context, False)
    payload = await asyncio.to_thread(
        build_symbol_drilldown,
        symbol,
        yf_symbol,
        {"display": symbol, "sector": "", "price": None, "change_pct": 0.0},
        inst_ctx,
        None,
    )
    return JSONResponse(payload)


async def health(_request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "ArthaPulse"})


app = Starlette(
    routes=[
        Route("/", homepage),
        Route("/api/snapshot", api_snapshot),
        Route("/api/drilldown", api_drilldown),
        Route("/health", health),
    ]
)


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
