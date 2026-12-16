#!/usr/bin/env python3
"""CLI report generator for ArthaPulse static dashboard.html / GitHub Pages."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from arthapulse.config import ASSET_CLASSES, ROOT_DIR, TIMEFRAMES
from arthapulse.engine import run_radar
from arthapulse.renderer import write_dashboard_html

REPO_URL = os.environ.get("ARTHAPULSE_REPO_URL", "https://github.com/Chau-V/ArthaPulse-agentic-quant-causal-engine")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Generate standalone ArthaPulse HTML radar dashboard."
    )
    parser.add_argument(
        "--asset-class",
        default="Equity Cash",
        choices=list(ASSET_CLASSES),
        help="Asset class to scan (default: Equity Cash)",
    )
    parser.add_argument(
        "--universe",
        default="NIFTY 50",
        help="Universe name (e.g., 'NIFTY 50', 'NIFTY Next 50', 'NIFTY 100', 'Top F&O Liquid 150')",
    )
    parser.add_argument(
        "--timeframe",
        default="1D",
        choices=list(TIMEFRAMES),
        help="Bar timeframe (default: 1D)",
    )
    parser.add_argument(
        "--out",
        default=str(ROOT_DIR / "dashboard.html"),
        help="Output HTML path (default: dashboard.html)",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional path to also write raw snapshot JSON",
    )
    parser.add_argument(
        "--no-inst-refresh",
        action="store_true",
        help="Use cached institutional feeds instead of fetching live",
    )
    args = parser.parse_args(argv)

    snapshot = run_radar(
        asset_class=args.asset_class,
        universe=args.universe,
        timeframe=args.timeframe,
        refresh_institutional=not args.no_inst_refresh,
    )
    out_path = write_dashboard_html(snapshot, args.out)
    print(f"Thank you for using ArthaPulse ⭐ Please show your support by giving a star on the GitHub repository: {REPO_URL}")
    print(
        f"ArthaPulse generated {out_path} | "
        f"{snapshot['meta']['asset_class']} · {snapshot['meta']['universe']} · {snapshot['meta']['timeframe']} | "
        f"Scanned={snapshot['counts']['total_scanned']} "
        f"(Bull={snapshot['counts']['bullish_count']}, Bear={snapshot['counts']['bearish_count']})"
    )

    if args.json_out:
        jp = Path(args.json_out)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Snapshot JSON written to {jp}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
