"""Self-contained HTML5/Canvas/SVG interactive engine renderer for ArthaPulse."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def render_engine_html(
    snapshot: dict[str, Any],
    live_api_base: str = "",
    embed_mode: bool = False,
) -> str:
    """Render the complete ArthaPulse interactive quantitative engine HTML."""
    snap_json = json.dumps(snapshot, ensure_ascii=False).replace("</", "<\\/")
    api_base_js = json.dumps(live_api_base)
    embed_js = "true" if embed_mode else "false"
    title = snapshot.get("meta", {}).get("title", "ArthaPulse")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title} — Agentic Multi-Asset Quantitative Engine</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet" />
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<style>
:root {{
  --bg: #05080d;
  --bg-elev: #090e17;
  --bg-card: #0c1320;
  --bg-card-hover: #111b2d;
  --border: rgba(148, 163, 184, 0.14);
  --border-strong: rgba(148, 163, 184, 0.28);
  --text: #e2e8f0;
  --muted: #8494ad;
  --bull: #10b981;
  --bull-bright: #34d399;
  --bear: #ef4444;
  --bear-bright: #f87171;
  --cyan: #06b6d4;
  --amber: #f59e0b;
  --violet: #8b5cf6;
  --mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
  --sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}}
* {{ box-sizing: border-box; }}
html, body {{
  margin: 0; padding: 0;
  background: radial-gradient(circle at 20% 0%, rgba(16,185,129,0.06), transparent 36%),
              radial-gradient(circle at 80% 15%, rgba(239,68,68,0.05), transparent 34%),
              var(--bg);
  color: var(--text);
  font-family: var(--sans);
  font-size: 13px;
  line-height: 1.4;
  overflow-x: hidden;
  overflow-anchor: none;
}}
.shell {{ max-width: 1620px; margin: 0 auto; padding: 14px 16px 26px; }}
body.embed-mode .shell {{ padding-top: 2px; padding-bottom: 12px; }}

/* Header */
.topbar {{
  display: flex; flex-direction: column; gap: 10px;
  padding: 14px 18px;
  background: linear-gradient(180deg, rgba(12,19,32,0.96), rgba(8,12,21,0.96));
  border: 1px solid var(--border); border-radius: 12px;
  box-shadow: 0 10px 30px rgba(0,0,0,0.45);
}}
.topbar-head {{
  display: flex; align-items: center; justify-content: space-between;
  flex-wrap: wrap; gap: 10px 18px; width: 100%;
}}
.brand-row {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
.status-pills {{
  display: flex; align-items: center; justify-content: flex-end;
  gap: 9px; flex-wrap: wrap; margin-left: auto;
}}
.status-pills .pill {{
  padding: 5px 12px;
  font-size: 11px;
}}
.topbar-controls {{
  display: flex; align-items: flex-end; justify-content: space-between;
  flex-wrap: wrap; gap: 10px 14px; width: 100%;
  padding-top: 11px; border-top: 1px solid rgba(148,163,184,0.1);
}}
.control-actions {{ display: flex; align-items: center; gap: 10px; margin-left: auto; flex-wrap: wrap; }}
body.embed-mode .topbar {{ display: none; }}
.logo-dot {{
  width: 12px; height: 12px; border-radius: 50%;
  background: var(--bull-bright); box-shadow: 0 0 14px var(--bull-bright);
  animation: pulseDot 2s infinite;
}}
@keyframes pulseDot {{
  0%, 100% {{ transform: scale(1); opacity: 1; }}
  50% {{ transform: scale(1.35); opacity: 0.6; }}
}}
.brand-title {{
  font-size: 25px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.15;
  background: linear-gradient(90deg, #f8fafc, #34d399, #38bdf8);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}}
.brand-sub {{ font-size: 13.5px; color: var(--muted); line-height: 1.45; margin-bottom: 2px; }}
.pill {{
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 8px; border-radius: 999px;
  font-size: 10px; font-weight: 600; font-family: var(--mono);
  border: 1px solid var(--border); background: rgba(15,23,42,0.8);
}}
.pill-bull {{ color: var(--bull-bright); border-color: rgba(16,185,129,0.42); background: rgba(16,185,129,0.1); }}
.pill-bear {{ color: var(--bear-bright); border-color: rgba(239,68,68,0.42); background: rgba(239,68,68,0.1); }}
.pill-amber {{ color: #fbbf24; border-color: rgba(245,158,11,0.42); background: rgba(245,158,11,0.1); }}
.pill-cyan {{ color: #22d3ee; border-color: rgba(6,182,212,0.38); background: rgba(6,182,212,0.1); }}

.controls {{ display: flex; flex-wrap: wrap; align-items: flex-end; gap: 11px; }}
.ctrl-group {{ display: flex; flex-direction: column; gap: 3px; }}
.ctrl-label {{ font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }}
select, input[type="number"] {{
  background: #060a13; color: var(--text);
  border: 1px solid var(--border-strong); border-radius: 8px;
  height: 36px; padding: 6px 12px; font-size: 12.5px; font-family: var(--mono); outline: none;
}}
select:focus, input[type="number"]:focus {{ border-color: var(--cyan); }}
.btn {{
  cursor: pointer; border: 1px solid var(--border-strong);
  background: #101a2e; color: var(--text);
  padding: 5px 10px; border-radius: 7px; font-size: 11px; font-weight: 600;
  transition: all 0.15s ease;
}}
.topbar-controls .btn {{
  height: 36px; padding: 0 16px; border-radius: 8px; font-size: 12.5px;
  display: inline-flex; align-items: center; justify-content: center;
}}
.btn:hover {{ background: #182744; border-color: var(--cyan); }}
.btn-primary {{
  background: linear-gradient(135deg, rgba(16,185,129,0.28), rgba(6,182,212,0.22));
  border-color: rgba(52,211,153,0.55); color: #ecfdf5;
}}
.btn-pending {{
  border-color: #fbbf24 !important;
  box-shadow: 0 0 14px rgba(245, 158, 11, 0.45);
  color: #fef3c7 !important;
}}
.btn-replay {{
  background: linear-gradient(135deg, rgba(139,92,246,0.24), rgba(6,182,212,0.2));
  border-color: rgba(139,92,246,0.45);
}}

/* Macro Tape Strip with Mini Green-over-Red Charts */
.macro-strip {{
  display: grid;
  grid-template-columns: repeat(3, minmax(230px, 1.1fr)) minmax(280px, 1.35fr);
  gap: 10px;
  margin-top: 10px;
}}
@media (max-width: 1200px) {{ .macro-strip {{ grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }} }}
.macro-card {{
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 10px; padding: 8px 11px;
  transition: transform 0.15s ease, border-color 0.15s ease;
}}
.macro-card.clickable {{ cursor: pointer; }}
.macro-card.clickable:hover {{ transform: translateY(-2px); border-color: var(--cyan); background: var(--bg-card-hover); }}
.bench-grid {{
  display: grid; grid-template-columns: 112px 1fr; gap: 8px; align-items: center;
}}
.mc-name {{ font-weight: 700; font-size: 11px; letter-spacing: 0.04em; color: #f1f5f9; }}
.mc-price-pill {{
  display: inline-block; margin-top: 4px; padding: 2px 6px; border-radius: 4px;
  background: rgba(248,250,252,0.92); color: #05080d;
  font-family: var(--mono); font-size: 10.5px; font-weight: 800;
}}
.mc-sub {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 5px; font-family: var(--mono); font-size: 9.5px; color: var(--muted); }}
.up {{ color: var(--bull-bright); }}
.dn {{ color: var(--bear-bright); }}
.inst-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 5px; }}
.inst-cell {{ background: rgba(6,10,19,0.75); border-radius: 6px; padding: 4px 6px; border: 1px solid rgba(148,163,184,0.09); }}
.inst-k {{ font-size: 9px; color: var(--muted); text-transform: uppercase; }}
.inst-v {{ font-family: var(--mono); font-size: 11.5px; font-weight: 700; }}

/* Dot-Cluster Strip (Chart #2 above main centerpiece) */
.cluster-strip {{
  margin-top: 10px;
  background: #070b13;
  border: 1px solid var(--border);
  border-radius: 11px;
  padding: 7px 12px 4px;
}}
.cluster-hdr {{
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
  font-family: var(--mono); font-size: 10.5px; margin-bottom: 2px;
}}
#dotClusterCanvas {{ width: 100%; height: 94px; display: block; }}

/* Signature Flow Animation Centerpiece */
.centerpiece {{
  margin-top: 10px;
  background: linear-gradient(180deg, rgba(8,13,23,0.98), rgba(5,8,14,0.98));
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 10px 12px;
  position: relative;
}}
.flow-grid {{
  display: grid;
  grid-template-columns: minmax(420px, 1.08fr) 156px minmax(460px, 1.25fr);
  gap: 0;
  align-items: stretch;
}}
@media (max-width: 1220px) {{
  .flow-grid {{ grid-template-columns: 1fr; gap: 12px; }}
  .spine-col {{ display: none; }}
}}
.disp-stage {{
  position: relative;
  background: #060a11;
  border: 1px solid var(--border);
  border-radius: 10px;
  height: 100%;
  min-height: 580px;
  overflow: hidden;
}}
#dispCanvas {{
  position: absolute; inset: 0; width: 100%; height: 100%; display: block; cursor: crosshair;
}}
.sector-overlay-col {{
  position: absolute;
  left: 34px; top: 8px; bottom: 8px; width: 158px;
  display: flex; flex-direction: column; justify-content: space-between;
  pointer-events: none; z-index: 3;
}}
.sec-pill-group {{ display: flex; flex-direction: column; gap: 3px; }}
.sec-float-row {{
  pointer-events: auto; cursor: pointer;
  background: rgba(8, 13, 22, 0.82);
  border: 1px solid rgba(148,163,184,0.14);
  border-radius: 4px; padding: 2px 5px;
  font-family: var(--mono); font-size: 9px;
  transition: border-color 0.15s ease;
}}
.sec-float-row:hover, .sec-float-row.active {{ border-color: #fbbf24; background: rgba(15,23,42,0.94); }}
.sec-float-top {{ display: flex; justify-content: space-between; align-items: center; gap: 4px; }}
.sec-float-bar {{ height: 2.5px; border-radius: 2px; margin-top: 2px; background: rgba(148,163,184,0.15); overflow: hidden; }}
.sec-float-fill {{ height: 100%; }}

/* Floating Curve Hover HUD */
.curve-hud {{
  position: absolute; right: 10px; bottom: 10px; z-index: 5;
  background: rgba(6, 10, 19, 0.94);
  border: 1px solid rgba(148,163,184,0.34);
  border-radius: 8px; padding: 8px 11px; min-width: 215px;
  font-family: var(--mono); font-size: 10px;
  pointer-events: none; display: none;
  box-shadow: 0 12px 28px rgba(0,0,0,0.7);
}}

/* Center Spine Column */
.spine-col {{
  position: relative;
  height: 100%;
  min-height: 580px;
  display: flex; flex-direction: column;
}}
.spine-counter-top {{
  text-align: center; font-family: var(--mono); padding: 2px 4px 4px;
  display: flex; justify-content: center; gap: 10px; font-size: 11px; font-weight: 800;
}}
.spine-stage {{ position: relative; flex: 1; min-height: 0; width: 100%; overflow: hidden; }}
#spineCanvas {{ position: absolute; inset: 0; width: 100%; height: 100%; display: block; }}

/* Right 4-Column Bullish & Bearish Ranked Cards (exact 50/50 vertical split matching 0 baseline) */
.cards-area {{
  display: flex; flex-direction: column; height: 100%; min-height: 580px;
  padding-left: 4px;
}}
.cards-half-bull {{
  flex: 1; display: flex; flex-direction: column; justify-content: flex-start;
  padding-bottom: 10px;
  border-bottom: 1.5px solid rgba(241, 245, 249, 0.45);
}}
.cards-half-bear {{
  flex: 1; display: flex; flex-direction: column; justify-content: flex-start;
  padding-top: 10px;
}}
.cards-band-hdr {{
  display: flex; justify-content: space-between; align-items: center;
  font-size: 10px; font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase;
  margin-bottom: 5px;
}}
.cards-4col {{
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 5px;
}}
@media (max-width: 1220px) {{ .cards-4col {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@media (max-width: 780px) {{ .cards-4col {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}

.stock-card {{
  position: relative; background: #0a1220; border: 1px solid var(--border);
  border-radius: 7px; padding: 5px 7px; cursor: pointer;
  opacity: 0; transform: translateX(8px);
  transition: transform 0.14s ease, border-color 0.14s ease, box-shadow 0.14s ease;
}}
.stock-card.entered {{
  opacity: 1; transform: translateX(0);
  transition: opacity 0.3s ease, transform 0.3s ease, border-color 0.14s ease, box-shadow 0.14s ease;
}}
.stock-card.bull {{ border-left: 2.5px solid rgba(16,185,129,0.78); }}
.stock-card.bear {{ border-left: 2.5px solid rgba(239,68,68,0.78); }}
.stock-card.bull:hover {{ border-color: var(--bull-bright); box-shadow: 0 4px 16px rgba(16,185,129,0.22); transform: translateY(-1px); }}
.stock-card.bear:hover {{ border-color: var(--bear-bright); box-shadow: 0 4px 16px rgba(239,68,68,0.22); transform: translateY(-1px); }}
.stock-card.card-highlighted {{
  border-color: #fffbeb !important;
  box-shadow: 0 0 18px rgba(255, 251, 235, 0.38), 0 0 0 1px #fffbeb !important;
  transform: translateY(-2px);
}}

.sc-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 3px; }}
.sc-sym {{ font-size: 11px; font-weight: 800; color: #f8fafc; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 96px; }}
.sc-rank-badge {{
  font-family: var(--mono); font-size: 9px; font-weight: 700;
  padding: 1px 4px; border-radius: 3px; background: rgba(148,163,184,0.14); color: #cbd5e1;
}}
.sc-mid {{ display: flex; justify-content: space-between; align-items: center; margin: 3px 0; font-family: var(--mono); }}
.sc-chg {{ font-size: 10.5px; font-weight: 700; }}
.sc-px-val {{ font-size: 10px; color: #cbd5e1; }}
.conv-dots {{ display: flex; gap: 2px; align-items: center; }}
.conv-dot {{ width: 4.5px; height: 4.5px; border-radius: 50%; background: rgba(148,163,184,0.2); }}
.conv-dot.on-bull {{ background: var(--bull-bright); }}
.conv-dot.on-bear {{ background: var(--bear-bright); }}
.struct-pill {{
  font-family: var(--mono); font-size: 8.5px; font-weight: 700;
  padding: 1px 5px; border-radius: 4px; border: 1px solid var(--border);
}}
.dot-matrix {{ display: flex; gap: 1.5px; margin: 3px 0; }}
.dm-sq {{ flex: 1; height: 3.5px; border-radius: 1px; background: rgba(148,163,184,0.18); }}
.dm-sq.p {{ background: var(--bull); }}
.dm-sq.n {{ background: var(--bear); }}
.sc-dists {{
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 2px;
  font-family: var(--mono); font-size: 8px; color: var(--muted);
  border-top: 1px solid rgba(148,163,184,0.08); padding-top: 3px;
}}
.sc-dist-cell span {{ display: block; color: #cbd5e1; font-weight: 600; font-size: 8.5px; }}
.sc-foot {{ display: flex; gap: 3px; flex-wrap: wrap; margin-top: 3px; font-family: var(--mono); font-size: 8px; }}
.badge-mini {{ padding: 0 4px; border-radius: 3px; background: rgba(6,182,212,0.12); color: #67e8f9; border: 1px solid rgba(6,182,212,0.28); }}
.badge-warn {{ padding: 0 4px; border-radius: 3px; font-weight: 700; background: rgba(245,158,11,0.14); color: #fcd34d; border: 1px solid rgba(245,158,11,0.35); }}

/* 21-Sector Heatmap Matrix & Institutional Strip */
.panel {{
  background: var(--bg-elev); border: 1px solid var(--border);
  border-radius: 12px; padding: 11px 13px; margin-top: 10px;
}}
.panel-hdr {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }}
.panel-title {{ font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.07em; color: #cbd5e1; }}
.heatmap-grid {{ display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; }}
@media (max-width: 900px) {{ .heatmap-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
.hm-cell {{
  position: relative; border-radius: 8px; padding: 6px 7px;
  border: 1px solid rgba(148,163,184,0.14); cursor: pointer;
  transition: transform 0.15s ease, border-color 0.15s ease;
}}
.hm-cell:hover {{ transform: translateY(-2px); border-color: #38bdf8; }}
.hm-cell.active-filter {{ border-color: #fbbf24; box-shadow: 0 0 0 1px #fbbf24; }}
.hm-name {{ font-size: 10px; font-weight: 700; }}
.hm-chg {{ font-family: var(--mono); font-size: 11.5px; font-weight: 800; margin-top: 1px; }}
.hm-quad {{ font-family: var(--mono); font-size: 8.5px; opacity: 0.85; }}
.hm-pulse {{ position: absolute; top: 5px; right: 5px; width: 5px; height: 5px; border-radius: 50%; animation: pulseDot 2.2s infinite; }}

.extra-strip {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
@media (max-width: 960px) {{ .extra-strip {{ grid-template-columns: 1fr; }} }}
.deals-table {{ width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 10.5px; }}
.deals-table th {{ text-align: left; color: var(--muted); font-weight: 600; padding: 4px 6px; border-bottom: 1px solid var(--border); }}
.deals-table td {{ padding: 4px 6px; border-bottom: 1px solid rgba(148,163,184,0.07); }}

.tooltip {{
  position: fixed; z-index: 9999; pointer-events: none;
  background: rgba(6, 10, 19, 0.96); border: 1px solid var(--cyan);
  border-radius: 9px; padding: 8px 10px; min-width: 210px; max-width: 270px;
  box-shadow: 0 14px 32px rgba(0,0,0,0.65); font-size: 10.5px; display: none;
}}

/* Drill-Down Modal */
.modal-backdrop {{
  position: fixed; inset: 0; z-index: 1000;
  background: rgba(2, 6, 15, 0.84); backdrop-filter: blur(6px);
  display: none; align-items: center; justify-content: center; padding: 14px;
}}
body.embed-mode .modal-backdrop {{ align-items: flex-start; overflow-y: auto; }}
.modal-backdrop.open {{ display: flex; }}
.modal-box {{
  width: min(1340px, 98vw); max-height: 92vh;
  background: #080d18; border: 1px solid var(--border-strong);
  border-radius: 14px; display: flex; flex-direction: column; overflow: hidden;
  box-shadow: 0 24px 64px rgba(0,0,0,0.75);
}}
body.embed-mode .modal-box {{ max-height: 720px; margin-top: 24px; }}
.modal-hdr {{
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
  padding: 10px 14px; background: #0b1324; border-bottom: 1px solid var(--border);
}}
.modal-pills {{ display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }}
.toggle-pill {{
  cursor: pointer; padding: 4px 9px; border-radius: 999px; font-size: 10.5px; font-weight: 600;
  border: 1px solid var(--border-strong); background: #070b14; color: var(--muted);
}}
.toggle-pill.active {{ background: rgba(6,182,212,0.18); color: #67e8f9; border-color: rgba(6,182,212,0.55); }}
.modal-body {{ display: grid; grid-template-columns: 1fr 305px; min-height: 520px; overflow: auto; }}
@media (max-width: 980px) {{ .modal-body {{ grid-template-columns: 1fr; }} }}
.chart-stage {{ position: relative; padding: 10px; min-height: 490px; background: #060a13; }}
#lwChartWrap {{ width: 100%; height: 470px; position: relative; }}
#zoneOverlayCanvas {{ position: absolute; inset: 0; pointer-events: none; z-index: 4; }}
.modal-sidebar {{
  border-left: 1px solid var(--border); padding: 11px; background: #09101e;
  display: flex; flex-direction: column; gap: 9px; overflow-y: auto;
}}
.sb-sec {{ background: #0d1628; border: 1px solid rgba(148,163,184,0.12); border-radius: 9px; padding: 8px 10px; }}
.sb-title {{ font-size: 9.5px; font-weight: 800; letter-spacing: 0.08em; color: #38bdf8; text-transform: uppercase; margin-bottom: 4px; }}
.sb-row {{ display: flex; justify-content: space-between; font-family: var(--mono); font-size: 10.5px; padding: 2px 0; }}
.footer {{
  margin-top: 16px; padding-top: 10px; border-top: 1px solid rgba(148,163,184,0.12);
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px 16px;
  font-size: 11px; color: var(--muted);
}}
.footer-left {{ text-align: left; }}
.footer-right {{ text-align: right; margin-left: auto; }}
</style>
</head>
<body>
<div class="shell">
  <!-- 1. Header & Controls -->
  <header class="topbar">
    <div class="topbar-head">
      <div class="brand-row">
        <span class="logo-dot"></span>
        <span class="brand-title" id="brandTitle">ArthaPulse</span>
      </div>
      <div class="status-pills">
        <span class="pill pill-cyan" id="regimeBadge">REGIME: ...</span>
        <span class="pill pill-amber" id="vixBadge">INDIA VIX: ...</span>
        <span class="pill" id="sessionBadge">SESSION</span>
      </div>
    </div>
    <div class="brand-sub" id="brandSub">Agentic Multi-Asset Quantitative Engine · Zero-Look-Ahead Causal Market Structure, Unsupervised Anomaly Detection &amp; Institutional Flows</div>

    <div class="topbar-controls">
      <div class="controls">
        <div class="ctrl-group"><span class="ctrl-label">Asset Class</span><select id="selAsset"></select></div>
        <div class="ctrl-group"><span class="ctrl-label">Universe</span><select id="selUniverse"></select></div>
        <div class="ctrl-group"><span class="ctrl-label">Timeframe</span><select id="selTimeframe"></select></div>
        <div class="ctrl-group">
          <span class="ctrl-label">Refresh</span>
          <select id="selRefreshMode"><option value="manual">Manual</option><option value="auto">Auto</option></select>
        </div>
        <div class="ctrl-group">
          <span class="ctrl-label">Sec</span>
          <input id="inpInterval" type="number" min="15" max="900" value="60" style="width:76px;" />
        </div>
      </div>
      <div class="control-actions">
        <button class="btn btn-primary" id="btnRefreshNow">Apply &amp; Refresh</button>
        <button class="btn btn-replay" id="btnReplayFlow">Replay Flow Animation</button>
      </div>
    </div>
  </header>

  <!-- 1b. Macro Tape Strip (with green-over-red Benchmark Displacement strips + Institutional Flows) -->
  <section class="macro-strip" id="macroStrip"></section>

  <!-- Options Banner -->
  <section id="optionsBanner" class="panel" style="display:none;"></section>

  <!-- 2. Leading vs Lagging Sector Breadth Dot-Cluster Strip -->
  <section class="cluster-strip">
    <div class="cluster-hdr">
      <span id="laggingLabel">LAGGING SECTOR: —</span>
      <span style="color:var(--muted);" id="clusterMidLabel">BREADTH DISPLACEMENT CLUSTER (HOVER CURVES BELOW TO HIGHLIGHT)</span>
      <span id="leadingLabel">LEADING SECTOR: —</span>
    </div>
    <canvas id="dotClusterCanvas"></canvas>
  </section>

  <!-- 3. Signature Live Flow Animation Centerpiece -->
  <section class="centerpiece">
    <div class="panel-hdr" style="margin-bottom:8px;">
      <div>
        <span class="panel-title" style="font-size:12.5px;">Signature Causal Structure &amp; Order-Flow Radar</span>
        <span style="margin-left:8px;font-size:10.5px;color:var(--muted);" id="radarMetaNote"></span>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;" id="radarStatsPills"></div>
    </div>

    <div class="flow-grid">
      <!-- Left: Full-height Green-over-Red Multi-Stock Displacement Curves + Floating Sector Bars -->
      <div class="disp-stage" id="dispStage">
        <canvas id="dispCanvas"></canvas>
        <div class="sector-overlay-col" id="sectorOverlayCol"></div>
        <div class="curve-hud" id="curveHud"></div>
      </div>

      <!-- Center: Tapered Vertical Split Spine Waterfall + Animated Dotted Bezier Streams -->
      <div class="spine-col">
        <div class="spine-counter-top" id="spineCounterTop"></div>
        <div class="spine-stage"><canvas id="spineCanvas"></canvas></div>
      </div>

      <!-- Right: 4-Column Bullish & Bearish Ranked Cards -->
      <div class="cards-area" id="cardsArea">
        <div class="cards-half-bull" id="cardsHalfBull">
          <div class="cards-band-hdr">
            <span class="up">&#9650; BULLISH INSTITUTIONAL LEADERS</span>
            <span style="color:var(--muted);font-family:var(--mono);font-size:9.5px;">CLICK ANY CARD FOR CAUSAL STRUCTURE CHART</span>
          </div>
          <div class="cards-4col" id="bullCards"></div>
        </div>
        <div class="cards-half-bear" id="cardsHalfBear">
          <div class="cards-band-hdr">
            <span class="dn">&#9660; BEARISH DISTRIBUTION / PRESSURE</span>
            <span style="color:var(--muted);font-family:var(--mono);font-size:9.5px;">MAD VOL Z + ISOLATION FOREST</span>
          </div>
          <div class="cards-4col" id="bearCards"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- 4. Animated 21-Sector Heatmap Matrix -->
  <section class="panel">
    <div class="panel-hdr">
      <span class="panel-title">Animated 21-Sector Heatmap Matrix (RRG + Flow)</span>
      <div style="display:flex;gap:6px;align-items:center;">
        <span class="pill" id="tiltBadge">Tilt: Mixed</span>
        <button class="btn" id="btnClearSecFilter" style="padding:3px 8px;font-size:10px;display:none;">Clear Sector Filter</button>
      </div>
    </div>
    <div class="heatmap-grid" id="heatmapGrid"></div>
  </section>

  <!-- Institutional Bulk/Block Deals & NSDL FPI Derivatives Strip -->
  <section class="extra-strip">
    <div class="panel">
      <div class="panel-hdr">
        <span class="panel-title">Recent NSE Bulk &amp; Block Institutional Deals</span>
        <span class="pill" id="banBadge">F&amp;O Ban: 0</span>
      </div>
      <div style="max-height:190px;overflow:auto;"><table class="deals-table" id="dealsTable"></table></div>
    </div>
    <div class="panel">
      <div class="panel-hdr">
        <span class="panel-title">NSDL FPI Derivatives &amp; Participant Positioning</span>
        <span class="pill pill-cyan" id="oiDateBadge">OI Date</span>
      </div>
      <div style="max-height:190px;overflow:auto;"><table class="deals-table" id="derivTable"></table></div>
    </div>
  </section>

  <footer class="footer" id="footerNote">
    <span class="footer-left" id="footerLeft"></span>
    <span class="footer-right" id="footerRight"></span>
  </footer>
</div>

<div class="tooltip" id="cardTooltip"></div>

<!-- Drill-Down Candlestick Chart Modal -->
<div class="modal-backdrop" id="chartModal">
  <div class="modal-box">
    <div class="modal-hdr">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
        <strong id="modalTitle" style="font-size:15px;">SYMBOL</strong>
        <span class="pill" id="modalPricePill">--</span>
        <div class="modal-pills" id="modalTfBtns">
          <button class="toggle-pill" data-tf="15m">15m</button>
          <button class="toggle-pill" data-tf="1H">1H</button>
          <button class="toggle-pill active" data-tf="1D">1D</button>
        </div>
      </div>
      <div class="modal-pills" id="modalLayerBtns">
        <button class="toggle-pill active" data-layer="ob">Order block</button>
        <button class="toggle-pill active" data-layer="fvg">Fair value gaps</button>
        <button class="toggle-pill active" data-layer="structure">Structure</button>
        <button class="toggle-pill active" data-layer="liquidity">Liquidity</button>
        <button class="toggle-pill active" data-layer="vwap">VWAP</button>
        <button class="toggle-pill active" data-layer="vdelta">Volume Delta</button>
      </div>
      <button class="btn" id="btnCloseModal">Close &times;</button>
    </div>
    <div class="modal-body">
      <div class="chart-stage">
        <div id="lwChartWrap"><canvas id="zoneOverlayCanvas"></canvas></div>
      </div>
      <aside class="modal-sidebar" id="modalSidebar"></aside>
    </div>
  </div>
</div>

<script>
let SNAPSHOT = {snap_json};
const API_BASE = {api_base_js};
const EMBED_MODE = {embed_js};
if (EMBED_MODE) document.body.classList.add("embed-mode");
let committedRefreshMode = "manual";
let committedIntervalSec = 60;
let lastClickPageY = 180;
document.addEventListener("pointerdown", e => {{ lastClickPageY = e.pageY || 180; }});
let activeSectorFilter = null;
let autoTimer = null;
let pulseFrameId = null;
let dispAnimProgress = 0.05;
let hoveredCurveSymbol = null;
let hoveredPointIdx = null;
let curveScreenPaths = [];
let dispStaticCanvas = document.createElement("canvas");
let dispCachedMidY = 300;
let dispCachedPadL = 32;
let dispCachedPadR = 14;

let modalSymbol = null;
let modalTf = "1D";
let modalLayers = {{ ob: true, fvg: true, structure: true, liquidity: true, vwap: true, vdelta: true }};
let lwChart = null;
let lwCandleSeries = null;

function fmtNum(v, d=2) {{
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  return Number(v).toLocaleString("en-IN", {{ minimumFractionDigits: d, maximumFractionDigits: d }});
}}
function fmtPct(v, showPlus=true) {{
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  const n = Number(v);
  return (showPlus && n > 0 ? "+" : "") + n.toFixed(2) + "%";
}}
function fmtCr(v) {{
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  const n = Number(v);
  return (n > 0 ? "+" : (n < 0 ? "-" : "")) + "₹" + Math.abs(n).toLocaleString("en-IN", {{ maximumFractionDigits: 0 }}) + " Cr";
}}

function populateControls() {{
  const meta = SNAPSHOT.meta;
  const selAsset = document.getElementById("selAsset");
  const selUniv = document.getElementById("selUniverse");
  const selTf = document.getElementById("selTimeframe");
  selAsset.innerHTML = meta.available_asset_classes.map(a =>
    `<option value="${{a}}" ${{a === meta.asset_class ? "selected" : ""}}>${{a}}</option>`
  ).join("");
  const univs = meta.universes_by_asset[meta.asset_class] || [];
  selUniv.innerHTML = univs.map(u =>
    `<option value="${{u}}" ${{u === meta.universe ? "selected" : ""}}>${{u}}</option>`
  ).join("");
  selTf.innerHTML = meta.available_timeframes.map(t =>
    `<option value="${{t}}" ${{t === meta.timeframe ? "selected" : ""}}>${{t}}</option>`
  ).join("");
}}

function drawBenchmarkMiniChart(canvas, points) {{
  if (!canvas || !points || points.length < 2) return;
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth || 150;
  const h = canvas.clientHeight || 48;
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const midY = h * 0.5;
  const maxAbs = Math.max(1.5, ...points.map(v => Math.abs(v)));
  ctx.strokeStyle = "rgba(148,163,184,0.28)";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(0, midY); ctx.lineTo(w, midY); ctx.stroke();

  const barW = Math.max(2, (w - 4) / points.length - 1);
  points.forEach((v, i) => {{
    const x = 2 + (i / points.length) * (w - 4);
    const barH = (Math.abs(v) / maxAbs) * (h * 0.44);
    ctx.fillStyle = v >= 0 ? "rgba(52, 211, 153, 0.55)" : "rgba(248, 113, 113, 0.55)";
    if (v >= 0) ctx.fillRect(x, midY - barH, barW, barH);
    else ctx.fillRect(x, midY, barW, barH);
  }});

  ctx.beginPath();
  points.forEach((v, i) => {{
    const x = 2 + (i / (points.length - 1)) * (w - 4);
    const y = midY - (v / maxAbs) * (h * 0.44);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }});
  ctx.strokeStyle = "#e2e8f0";
  ctx.lineWidth = 1.25;
  ctx.stroke();
}}

function renderHeaderAndMacro() {{
  const m = SNAPSHOT.meta;
  const reg = SNAPSHOT.regime || {{}};
  const inst = SNAPSHOT.institutional || {{}};
  document.getElementById("brandTitle").textContent = m.title;
  document.getElementById("brandSub").textContent = m.subtitle;

  const regScore = reg.risk_score ?? 50;
  const regBadge = document.getElementById("regimeBadge");
  regBadge.textContent = `REGIME: ${{(reg.label || "NEUTRAL").toUpperCase()}} (${{regScore}}/100 · ${{reg.exposure_ceiling_pct ?? 50}}% CAP)`;
  regBadge.className = "pill " + (regScore <= 35 ? "pill-bull" : (regScore >= 60 ? "pill-bear" : "pill-amber"));

  const vix = inst.india_vix || {{}};
  document.getElementById("vixBadge").textContent = vix.value ? `INDIA VIX: ${{vix.value}} (${{vix.change >= 0 ? "+" : ""}}${{vix.change}})` : "INDIA VIX: N/A";
  document.getElementById("sessionBadge").textContent = `${{m.market_status}} · ${{m.generated_at}}`;

  const strip = document.getElementById("macroStrip");
  const bCards = (SNAPSHOT.benchmarks || []).map((b, idx) => {{
    const cls = b.change_pct >= 0 ? "up" : "dn";
    return `<div class="macro-card clickable" onclick="openDrilldown('${{b.symbol}}')">
      <div class="bench-grid">
        <div>
          <div class="mc-name">${{b.display}}</div>
          <div class="${{cls}}" style="font-family:var(--mono);font-weight:800;font-size:12px;">${{fmtPct(b.change_pct)}}</div>
          <div style="margin-top:3px;"><span class="pill ${{b.structure_dir >= 0 ? 'pill-bull' : 'pill-bear'}}">${{b.structure}}</span></div>
          <div class="mc-price-pill">${{fmtNum(b.price)}}</div>
        </div>
        <div>
          <canvas id="benchMini_${{idx}}" style="width:100%;height:54px;display:block;"></canvas>
          <div class="mc-sub">
            <span>OB: ${{b.ob_dist_pct !== null ? fmtPct(b.ob_dist_pct) : "—"}}</span>
            <span>LIQ: ${{b.liq_status}}</span>
          </div>
        </div>
      </div>
    </div>`;
  }}).join("");

  const fiiCls = (inst.fii_net_cr ?? 0) >= 0 ? "up" : "dn";
  const diiCls = (inst.dii_net_cr ?? 0) >= 0 ? "up" : "dn";
  const fiiFutPct = inst.fii_idx_fut_long_pct;
  const fiiFutCls = fiiFutPct !== null && fiiFutPct >= 50 ? "up" : "dn";

  const instCard = `<div class="macro-card">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <span class="mc-name">INSTITUTIONAL FLOWS (${{inst.cash_date || "LATEST"}})</span>
      <span class="pill pill-cyan">${{inst.oi_flag || "F&O"}}</span>
    </div>
    <div class="inst-grid">
      <div class="inst-cell">
        <div class="inst-k">FII/FPI Cash</div>
        <div class="inst-v ${{fiiCls}}">${{fmtCr(inst.fii_net_cr)}}</div>
      </div>
      <div class="inst-cell">
        <div class="inst-k">DII / Abs %</div>
        <div class="inst-v ${{diiCls}}">${{inst.dii_net_cr !== null ? fmtCr(inst.dii_net_cr) : (inst.dii_absorption_pct !== null ? inst.dii_absorption_pct + "% Abs" : "—")}}</div>
      </div>
      <div class="inst-cell">
        <div class="inst-k">FII Fut L%</div>
        <div class="inst-v ${{fiiFutCls}}">${{fiiFutPct !== null && fiiFutPct !== undefined ? fiiFutPct.toFixed(1) + "%" : "—"}}</div>
      </div>
    </div>
    <div class="mc-sub">
      <span>USD/INR: ${{inst.usdinr ? "₹" + inst.usdinr.toFixed(2) : "—"}}</span>
      <span>Client L%: ${{inst.client_idx_fut_long_pct ? inst.client_idx_fut_long_pct.toFixed(1) + "%" : "—"}}</span>
      <span>Anomalies: ${{SNAPSHOT.counts?.anomalies_count || 0}}</span>
    </div>
  </div>`;

  strip.innerHTML = bCards + instCard;
  (SNAPSHOT.benchmarks || []).forEach((b, idx) => {{
    drawBenchmarkMiniChart(document.getElementById(`benchMini_${{idx}}`), b.displacement_curve || []);
  }});

  const optEl = document.getElementById("optionsBanner");
  if (m.asset_class === "Options") {{
    const os = SNAPSHOT.options_summary || {{}};
    optEl.style.display = "block";
    optEl.innerHTML = `<div class="panel-hdr" style="margin-bottom:4px;">
      <span class="panel-title">Options Institutional Flow Summary (Cloud Automated Mode)</span>
      <span class="pill pill-amber">Phase 2 Read-Only Kite MCP unlocks Strike Option Chain OI Heatmap, PCR &amp; Max Pain</span>
    </div>
    <div style="display:flex;gap:18px;flex-wrap:wrap;font-family:var(--mono);font-size:11px;">
      <span>FII Index Calls Net: <strong class="${{(os.fii_idx_call_net||0)>=0?'up':'dn'}}">${{fmtNum(os.fii_idx_call_net,0)}}</strong></span>
      <span>FII Index Puts Net: <strong class="${{(os.fii_idx_put_net||0)>=0?'up':'dn'}}">${{fmtNum(os.fii_idx_put_net,0)}}</strong></span>
      <span>FII Index Futures Long %: <strong>${{os.fii_idx_fut_long_pct ?? "—"}}%</strong></span>
      <span style="color:var(--muted);">${{os.phase2_note || ""}}</span>
    </div>`;
  }} else {{
    optEl.style.display = "none";
  }}
}}

function getFilteredCurves() {{
  const all = (SNAPSHOT.flow_centerpiece || {{}}).curves || [];
  if (!activeSectorFilter) return all;
  return all.filter(c => c.sector === activeSectorFilter);
}}

function getSplitYRatio() {{
  const area = document.getElementById("cardsArea");
  const bullHalf = document.getElementById("cardsHalfBull");
  if (!area || !bullHalf) return 0.5;
  const ah = area.getBoundingClientRect().height;
  const bh = bullHalf.getBoundingClientRect().height;
  if (ah > 50 && bh > 20) return Math.min(0.75, Math.max(0.25, bh / ah));
  return 0.5;
}}

function drawDotClusterStrip() {{
  const canvas = document.getElementById("dotClusterCanvas");
  if (!canvas) return;
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth || 1200;
  const h = canvas.clientHeight || 94;
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const ranked = (SNAPSHOT.sector_matrix || {{}}).ranked_sectors || [];
  const leading = ranked[0];
  const lagging = ranked[ranked.length - 1];
  document.getElementById("laggingLabel").innerHTML = lagging
    ? `LAGGING SECTOR <strong class="dn">${{lagging.key}} ${{fmtPct(lagging.change_1d_pct)}}</strong>` : "LAGGING: —";
  document.getElementById("leadingLabel").innerHTML = leading
    ? `LEADING SECTOR <strong class="up">${{leading.key}} ${{fmtPct(leading.change_1d_pct)}}</strong>` : "LEADING: —";

  const midY = h * 0.5;
  ctx.strokeStyle = "rgba(148,163,184,0.38)";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(12, midY); ctx.lineTo(w - 12, midY); ctx.stroke();

  const curves = getFilteredCurves();
  if (!curves.length) return;
  const maxAbsChg = Math.max(2.5, ...curves.map(c => Math.abs(c.change_pct || 0)));

  // Bin dots horizontally by % change so identical bins stack into dense clusters (green above, red below)
  const bins = new Map();
  curves.forEach(c => {{
    const xNorm = Math.max(-1, Math.min(1, (c.change_pct || 0) / maxAbsChg));
    const binIdx = Math.round(((xNorm + 1) / 2) * 58);
    if (!bins.has(binIdx)) bins.set(binIdx, []);
    bins.get(binIdx).push(c);
  }});

  bins.forEach((arr, binIdx) => {{
    const x = 24 + (binIdx / 58) * (w - 48);
    let upRow = 0, dnRow = 0;
    arr.forEach(c => {{
      const isBull = c.direction === "BULLISH";
      const isHov = hoveredCurveSymbol === c.symbol;
      const row = isBull ? ++upRow : ++dnRow;
      const y = isBull ? (midY - 6 - (row - 1) * 6.5) : (midY + 6 + (row - 1) * 6.5);
      if (y < 6 || y > h - 6) return;
      ctx.fillStyle = isHov ? "#fffbeb" : (isBull ? "rgba(52, 211, 153, 0.85)" : "rgba(248, 113, 113, 0.85)");
      if (isHov) {{
        ctx.shadowColor = "#fffbeb"; ctx.shadowBlur = 10;
      }}
      ctx.beginPath();
      ctx.arc(x, y, isHov ? 4.2 : 2.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;

      if (isHov) {{
        ctx.strokeStyle = "rgba(255,251,235,0.65)";
        ctx.beginPath(); ctx.moveTo(x, 4); ctx.lineTo(x, h - 4); ctx.stroke();
        ctx.fillStyle = "#fffbeb";
        ctx.font = "700 10px JetBrains Mono, monospace";
        const lbl = `${{c.symbol}} ${{fmtPct(c.change_pct)}}`;
        ctx.fillText(lbl, Math.min(w - 110, Math.max(8, x - 34)), isBull ? 12 : h - 6);
      }}
    }});
  }});

  // Milestone pulse nodes along horizontal axis
  [0.12, 0.35, 0.5, 0.65, 0.88].forEach(frac => {{
    const nx = w * frac;
    ctx.fillStyle = frac >= 0.5 ? "#34d399" : "#f87171";
    ctx.shadowColor = frac >= 0.5 ? "#10b981" : "#ef4444";
    ctx.shadowBlur = 8;
    ctx.beginPath(); ctx.arc(nx, midY, 3.2, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0;
  }});
}}

function renderFloatingSectorBars() {{
  const ranked = (SNAPSHOT.sector_matrix || {{}}).ranked_sectors || [];
  const posSecs = ranked.filter(s => s.change_1d_pct >= 0).slice(0, 6);
  const negSecs = ranked.filter(s => s.change_1d_pct < 0).slice(-10).reverse();
  const maxAbs = Math.max(1.0, ...ranked.map(s => Math.abs(s.change_1d_pct || 0)));

  const mkRow = (s, isPos) => {{
    const w = Math.min(100, Math.max(10, Math.round(100 * Math.abs(s.change_1d_pct) / maxAbs)));
    const isAct = activeSectorFilter === s.key ? "active" : "";
    return `<div class="sec-float-row ${{isAct}}" onclick="toggleSectorFilter('${{s.key}}')">
      <div class="sec-float-top">
        <span style="color:#cbd5e1;font-weight:700;">${{s.key}}</span>
        <span class="${{isPos ? 'up' : 'dn'}}" style="font-weight:700;">${{fmtPct(s.change_1d_pct)}}</span>
      </div>
      <div class="sec-float-bar"><div class="sec-float-fill" style="width:${{w}}%;background:${{isPos ? '#10b981' : '#ef4444'}};"></div></div>
    </div>`;
  }};

  document.getElementById("sectorOverlayCol").innerHTML = `
    <div class="sec-pill-group">${{posSecs.map(s => mkRow(s, true)).join("")}}</div>
    <div class="sec-pill-group">${{negSecs.map(s => mkRow(s, false)).join("")}}</div>
  `;
}}

function syncCardHoverHighlight() {{
  document.querySelectorAll(".stock-card.card-highlighted").forEach(el => el.classList.remove("card-highlighted"));
  if (hoveredCurveSymbol) {{
    const card = document.querySelector(`.stock-card[data-symbol="${{CSS.escape(hoveredCurveSymbol)}}"]`);
    if (card) card.classList.add("card-highlighted");
  }}
}}

function drawDisplacementCurves(progress = 1.0) {{
  const canvas = document.getElementById("dispCanvas");
  if (!canvas) return;
  const stage = canvas.parentElement || canvas;
  const dpr = window.devicePixelRatio || 1;
  const w = stage.clientWidth || canvas.clientWidth || 540;
  const h = stage.clientHeight || canvas.clientHeight || 600;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {{
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }}
  if (dispStaticCanvas.width !== canvas.width || dispStaticCanvas.height !== canvas.height) {{
    dispStaticCanvas.width = canvas.width;
    dispStaticCanvas.height = canvas.height;
  }}
  const ctx = dispStaticCanvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const padL = 32, padR = 14, padT = 18, padB = 18;
  const plotW = w - padL - padR;
  const midY = h * getSplitYRatio();
  dispCachedMidY = midY;
  dispCachedPadL = padL;
  dispCachedPadR = padR;

  const curves = getFilteredCurves();
  const benchCurves = activeSectorFilter ? [] : ((SNAPSHOT.flow_centerpiece || {{}}).benchmark_curves || []);
  const maxVal = Math.max(2.5, ...curves.flatMap(c => (c.points || []).map(v => Math.abs(v))));

  // Horizontal grid + Y-axis labels around 0
  const ticks = [3, 2, 1, 0.5, 0, -0.5, -1, -2, -3];
  ctx.font = "9px JetBrains Mono, monospace";
  ticks.forEach(tv => {{
    if (Math.abs(tv) > maxVal + 0.5) return;
    const spanY = tv >= 0 ? (midY - padT) : (h - padB - midY);
    const y = midY - (tv / maxVal) * spanY;
    ctx.strokeStyle = tv === 0 ? "rgba(241,245,249,0.62)" : "rgba(148,163,184,0.09)";
    ctx.lineWidth = tv === 0 ? 1.4 : 1;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
    ctx.fillStyle = tv === 0 ? "#f8fafc" : "rgba(148,163,184,0.7)";
    ctx.fillText((tv > 0 ? "+" : "") + tv, 3, y + 3);
  }});

  // Vertical left zero-spine accent
  ctx.fillStyle = "#10b981"; ctx.fillRect(padL - 2, padT, 2, midY - padT);
  ctx.fillStyle = "#ef4444"; ctx.fillRect(padL - 2, midY, 2, h - padB - midY);

  curveScreenPaths = [];

  if (!curves.length) {{
    ctx.fillStyle = "rgba(148,163,184,0.72)";
    ctx.font = "600 11px JetBrains Mono, monospace";
    ctx.fillText("No curves matching selected sector filter.", padL + 180, midY - 12);
    renderDispCanvasWithPulse(0);
    return;
  }}

  // Draw all non-hovered filtered curves first (colored purely green above 0, red below 0)
  curves.forEach(curve => {{
    const pts = curve.points || [];
    if (pts.length < 2) return;
    const isHovered = hoveredCurveSymbol === curve.symbol;
    const maxDraw = Math.max(2, Math.floor(pts.length * progress));
    const coords = [];
    for (let i = 0; i < maxDraw; i++) {{
      const x = padL + (i / (pts.length - 1)) * plotW;
      const spanY = pts[i] >= 0 ? (midY - padT) : (h - padB - midY);
      const y = midY - (pts[i] / maxVal) * spanY;
      coords.push({{ x, y, val: pts[i] }});
    }}
    curveScreenPaths.push({{ curve, coords }});
    if (isHovered) return;

    const alpha = hoveredCurveSymbol ? 0.16 : 0.50;
    ctx.lineWidth = activeSectorFilter ? 1.65 : 1.25;
    for (let i = 1; i < coords.length; i++) {{
      const prev = coords[i - 1];
      const cur = coords[i];
      const segBull = ((prev.val + cur.val) * 0.5) >= 0;
      ctx.beginPath();
      ctx.moveTo(prev.x, prev.y);
      ctx.lineTo(cur.x, cur.y);
      ctx.strokeStyle = segBull ? `rgba(16, 185, 129, ${{alpha}})` : `rgba(239, 68, 68, ${{alpha}})`;
      ctx.stroke();
    }}
  }});

  // Draw benchmark dashed overlays (only when unfiltered)
  benchCurves.forEach(bc => {{
    const pts = bc.points || [];
    if (pts.length < 2) return;
    const maxDraw = Math.max(2, Math.floor(pts.length * progress));
    ctx.save();
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    let lastX = padL, lastY = midY;
    for (let i = 0; i < maxDraw; i++) {{
      const x = padL + (i / (pts.length - 1)) * plotW;
      const spanY = pts[i] >= 0 ? (midY - padT) : (h - padB - midY);
      const y = midY - (pts[i] / maxVal) * spanY;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      lastX = x; lastY = y;
    }}
    ctx.strokeStyle = "rgba(226, 232, 240, 0.58)";
    ctx.lineWidth = 1.2;
    ctx.stroke();
    ctx.restore();
    ctx.fillStyle = "rgba(226, 232, 240, 0.85)";
    ctx.font = "700 8.5px JetBrains Mono, monospace";
    ctx.fillText(bc.symbol, Math.min(w - 58, lastX - 38), lastY - 4);
  }});

  // Draw hovered curve in bright glowing white/cream on top
  if (hoveredCurveSymbol) {{
    const entry = curveScreenPaths.find(e => e.curve.symbol === hoveredCurveSymbol);
    if (entry) {{
      const {{ curve, coords }} = entry;
      ctx.save();
      ctx.beginPath();
      coords.forEach((p, i) => {{
        if (i === 0) ctx.moveTo(p.x, p.y);
        else {{
          const prev = coords[i - 1];
          ctx.quadraticCurveTo(prev.x, prev.y, (prev.x + p.x) / 2, (prev.y + p.y) / 2);
          if (i === coords.length - 1) ctx.lineTo(p.x, p.y);
        }}
      }});
      ctx.strokeStyle = "#fffbeb";
      ctx.lineWidth = 2.6;
      ctx.shadowColor = curve.direction === "BULLISH" ? "#34d399" : "#f87171";
      ctx.shadowBlur = 14;
      ctx.stroke();
      ctx.restore();

      const ptIdx = Math.min(coords.length - 1, Math.max(0, hoveredPointIdx ?? (coords.length - 1)));
      const pt = coords[ptIdx];
      ctx.fillStyle = "#fffbeb";
      ctx.beginPath(); ctx.arc(pt.x, pt.y, 4.5, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = curve.direction === "BULLISH" ? "#10b981" : "#ef4444";
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(pt.x, pt.y, 7.5, 0, Math.PI * 2); ctx.stroke();
    }}
  }}

  renderDispCanvasWithPulse(0);
}}

function renderDispCanvasWithPulse(midFrac) {{
  const canvas = document.getElementById("dispCanvas");
  if (!canvas || !dispStaticCanvas.width) return;
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth || 540;
  const h = canvas.clientHeight || 600;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(dispStaticCanvas, 0, 0);

  // Draw traveling luminous pulse along the 0 baseline (0 <= midFrac <= 0.78 spans dispCanvas)
  if (midFrac >= 0 && midFrac <= 0.78) {{
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const localU = midFrac / 0.78;
    const px = dispCachedPadL + localU * (w - dispCachedPadR - dispCachedPadL);
    const py = dispCachedMidY;
    const tailW = 54;
    const grad = ctx.createLinearGradient(Math.max(dispCachedPadL, px - tailW), py, px, py);
    grad.addColorStop(0, "rgba(255,251,235,0)");
    grad.addColorStop(1, "rgba(255,251,235,0.92)");
    ctx.strokeStyle = grad;
    ctx.lineWidth = 2.4;
    ctx.beginPath(); ctx.moveTo(Math.max(dispCachedPadL, px - tailW), py); ctx.lineTo(px, py); ctx.stroke();

    ctx.fillStyle = "#fffbeb";
    ctx.shadowColor = "#f8fafc";
    ctx.shadowBlur = 12;
    ctx.beginPath(); ctx.arc(px, py, 3.6, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0;
  }}
}}

function updateCurveHud(curve) {{
  const hud = document.getElementById("curveHud");
  if (!curve) {{
    hud.style.display = "none";
    return;
  }}
  const isBull = curve.direction === "BULLISH";
  hud.style.display = "block";
  hud.style.borderColor = isBull ? "rgba(52,211,153,0.6)" : "rgba(248,113,113,0.6)";
  hud.innerHTML = `
    <div style="display:flex;justify-content:space-between;gap:12px;margin-bottom:3px;">
      <strong style="color:#fffbeb;font-size:11.5px;">${{curve.symbol}} · ${{curve.sector}}</strong>
      <span class="${{isBull ? 'up' : 'dn'}}" style="font-weight:800;">${{curve.direction}}</span>
    </div>
    <div>₹${{fmtNum(curve.price)}} &nbsp;<span class="${{curve.change_pct>=0?'up':'dn'}}">${{fmtPct(curve.change_pct)}}</span></div>
    <div>DISPLACEMENT <strong class="${{curve.displacement>=0?'up':'dn'}}">${{curve.displacement>=0?'+':''}}${{curve.displacement}}</strong></div>
    <div>FROM OPEN <span class="${{(curve.open_chg_pct||0)>=0?'up':'dn'}}">${{fmtPct(curve.open_chg_pct)}}</span> &nbsp;|&nbsp; Vz ${{curve.mad_vol_z>=0?'+':''}}${{curve.mad_vol_z}}</div>
    <div>STRUCTURE <strong>${{curve.structure}}</strong> ${{curve.structure_date ? "· " + curve.structure_date : ""}}</div>
    <div style="color:var(--muted);font-size:8.5px;margin-top:2px;">Click to open causal structure chart</div>
  `;
}}

function wireDispCanvasHover() {{
  const canvas = document.getElementById("dispCanvas");
  if (!canvas) return;
  canvas.addEventListener("mousemove", ev => {{
    if (!curveScreenPaths.length) return;
    const rect = canvas.getBoundingClientRect();
    const mx = ev.clientX - rect.left;
    const my = ev.clientY - rect.top;
    let bestSym = null, bestPtIdx = null, bestDist = 26, bestCurve = null;

    curveScreenPaths.forEach(({{ curve, coords }}) => {{
      coords.forEach((p, idx) => {{
        const d = Math.hypot(p.x - mx, p.y - my);
        if (d < bestDist) {{
          bestDist = d;
          bestSym = curve.symbol;
          bestPtIdx = idx;
          bestCurve = curve;
        }}
      }});
    }});

    if (bestSym !== hoveredCurveSymbol || bestPtIdx !== hoveredPointIdx) {{
      hoveredCurveSymbol = bestSym;
      hoveredPointIdx = bestPtIdx;
      updateCurveHud(bestCurve);
      syncCardHoverHighlight();
      drawDisplacementCurves(dispAnimProgress);
      drawDotClusterStrip();
    }}
  }});

  canvas.addEventListener("mouseleave", () => {{
    if (hoveredCurveSymbol !== null) {{
      hoveredCurveSymbol = null;
      hoveredPointIdx = null;
      updateCurveHud(null);
      syncCardHoverHighlight();
      drawDisplacementCurves(dispAnimProgress);
      drawDotClusterStrip();
    }}
  }});

  canvas.addEventListener("click", () => {{
    if (hoveredCurveSymbol) openDrilldown(hoveredCurveSymbol);
  }});
}}

function getCardTargets(selector, canvasRect, midY, isBull) {{
  const cards = Array.from(document.querySelectorAll(selector));
  if (!cards.length) return [];
  const targets = [];
  cards.forEach((card, idx) => {{
    const r = card.getBoundingClientRect();
    const cy = r.top + r.height * 0.5 - canvasRect.top;
    if (isBull && cy >= midY - 4) return;
    if (!isBull && cy <= midY + 4) return;
    // Fan 12 cables into distinct vertical slots within each row (matches reel S-curve fan)
    const colOffset = ((idx % 4) - 1.5) * 9.0;
    targets.push({{ endY: cy + colOffset, idx, symbol: card.dataset.symbol || "" }});
  }});
  return targets;
}}

function startSpinePulseAnimation() {{
  if (pulseFrameId) cancelAnimationFrame(pulseFrameId);
  const canvas = document.getElementById("spineCanvas");
  const fc = SNAPSHOT.flow_centerpiece || {{}};
  let bullScores = [];
  let bearScores = [];
  let bullSyms = [];
  let bearSyms = [];
  let bullCountDisplay = 0;
  let bearCountDisplay = 0;

  if (activeSectorFilter) {{
    const filteredBulls = (fc.bullish_cards || []).filter(c => c.sector === activeSectorFilter);
    const filteredBears = (fc.bearish_cards || []).filter(c => c.sector === activeSectorFilter);
    bullScores = filteredBulls.map(c => Math.abs(c.signed_score || 20));
    bearScores = filteredBears.map(c => Math.abs(c.signed_score || 20));
    bullSyms = filteredBulls.map(c => c.symbol);
    bearSyms = filteredBears.map(c => c.symbol);
    bullCountDisplay = filteredBulls.length;
    bearCountDisplay = filteredBears.length;
  }} else {{
    const spineData = fc.spine_bars || {{}};
    bullScores = spineData.bull_scores || [];
    bearScores = spineData.bear_scores || [];
    bullSyms = spineData.bull_symbols || [];
    bearSyms = spineData.bear_symbols || [];
    bullCountDisplay = (SNAPSHOT.counts || {{}}).bullish_count || bullScores.length;
    bearCountDisplay = (SNAPSHOT.counts || {{}}).bearish_count || bearScores.length;
  }}

  document.getElementById("spineCounterTop").innerHTML =
    `<span class="up">&#9650; ${{bullCountDisplay}}</span><span class="dn">&#9660; ${{bearCountDisplay}}</span>`;
  if (!canvas || canvas.offsetParent === null) return;

  const maxScore = Math.max(25, ...bullScores, ...bearScores);

  let t0 = performance.now();
  function frame(now) {{
    const dt = (now - t0) / 1000.0;
    const dpr = window.devicePixelRatio || 1;
    const wrap = canvas.parentElement || canvas;
    const rect = wrap.getBoundingClientRect();
    const w = rect.width || 156;
    const h = rect.height || 560;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {{
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }}
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const bullHalfEl = document.getElementById("cardsHalfBull");
    let midY = h * 0.5;
    if (bullHalfEl) {{
      const bRect = bullHalfEl.getBoundingClientRect();
      const candidate = bRect.bottom - rect.top;
      if (candidate > 60 && candidate < h - 60) midY = candidate;
    }}

    const spineX = 6;
    const maxBarW = 66;
    const topPad = 8;
    const botPad = 8;
    const topSpan = Math.max(40, midY - topPad - 4);
    const botSpan = Math.max(40, h - midY - botPad - 4);

    const bullTargets = bullScores.length > 0 ? getCardTargets("#bullCards .stock-card", rect, midY, true) : [];
    const bearTargets = bearScores.length > 0 ? getCardTargets("#bearCards .stock-card", rect, midY, false) : [];
    const promotedBullN = Math.min(bullTargets.length, bullScores.length);
    const promotedBearN = Math.min(bearTargets.length, bearScores.length);

    // Dense Tightly-Packed Green Horizontal Bars (1px seam, zero large gaps!)
    let bTopEdge = topPad, bBracketBot = topPad;
    if (bullScores.length > 0) {{
      const visibleB = bullScores.slice(0, 45);
      const bStep = topSpan / visibleB.length;
      const barH = Math.max(1.5, bStep - 1.0);
      for (let i = 0; i < visibleB.length; i++) {{
        const frac = Math.max(0.08, visibleB[i] / maxScore);
        const bw = Math.max(5, frac * maxBarW);
        const y = topPad + i * bStep;
        const isHovBar = hoveredCurveSymbol && bullSyms[i] === hoveredCurveSymbol;
        ctx.fillStyle = isHovBar ? "#fffbeb" : (i < promotedBullN ? "rgba(52, 211, 153, 0.90)" : "rgba(16, 185, 129, 0.34)");
        ctx.fillRect(spineX, y, bw, barH);
      }}
      bBracketBot = topPad + Math.max(1, promotedBullN) * bStep;
    }}

    // Dense Tightly-Packed Red Horizontal Bars (1px seam, zero large gaps!)
    let rBracketTop = h - botPad, rBotEdge = h - botPad;
    if (bearScores.length > 0) {{
      const dList = bearScores.slice(0, 45).reverse();
      const dSyms = bearSyms.slice(0, 45).reverse();
      const dStep = botSpan / dList.length;
      const barH = Math.max(1.5, dStep - 1.0);
      for (let i = 0; i < dList.length; i++) {{
        const frac = Math.max(0.08, dList[i] / maxScore);
        const bw = Math.max(5, frac * maxBarW);
        const y = midY + 4 + i * dStep;
        const isHovBar = hoveredCurveSymbol && dSyms[i] === hoveredCurveSymbol;
        ctx.fillStyle = isHovBar ? "#fffbeb" : (i >= dList.length - promotedBearN ? "rgba(248, 113, 113, 0.90)" : "rgba(239, 68, 68, 0.34)");
        ctx.fillRect(spineX, y, bw, barH);
      }}
      rBracketTop = h - botPad - Math.max(1, promotedBearN) * dStep;
    }}

    // Center white divider line + traveling left-to-right pulse across dispCanvas -> spineCanvas
    ctx.strokeStyle = "rgba(241,245,249,0.58)";
    ctx.lineWidth = 1.3;
    ctx.beginPath(); ctx.moveTo(0, midY); ctx.lineTo(w, midY); ctx.stroke();

    const midFrac = (dt * 0.28) % 1.0;
    if (dispAnimProgress >= 1.0) renderDispCanvasWithPulse(midFrac);
    if (midFrac > 0.78) {{
      const sU = (midFrac - 0.78) / 0.22;
      const mx = sU * w;
      const grad = ctx.createLinearGradient(Math.max(0, mx - 38), midY, mx, midY);
      grad.addColorStop(0, "rgba(255,251,235,0)");
      grad.addColorStop(1, "rgba(255,251,235,0.95)");
      ctx.strokeStyle = grad;
      ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.moveTo(Math.max(0, mx - 38), midY); ctx.lineTo(mx, midY); ctx.stroke();

      ctx.fillStyle = "#fffbeb";
      ctx.shadowColor = "#f8fafc";
      ctx.shadowBlur = 12;
      ctx.beginPath(); ctx.arc(mx, midY, 3.6, 0, Math.PI * 2); ctx.fill();
      ctx.shadowBlur = 0;
    }}

    const totalScanned = bullCountDisplay + bearCountDisplay;
    const totalPromoted = bullTargets.length + bearTargets.length;
    ctx.fillStyle = "rgba(226,232,240,0.88)";
    ctx.font = "700 9px JetBrains Mono, monospace";
    ctx.fillText(`${{totalScanned}}`, 4, midY - 4);
    ctx.fillText(`${{totalPromoted}}`, spineX + maxBarW + 18, midY - 4);

    // Brackets [ ] + 1-to-1 Anchor Port Ticks ONLY for promoted cards
    const bracketX = spineX + maxBarW + 6;
    const portX = bracketX + 5;
    const bullPortYs = [];
    const bearPortYs = [];

    ctx.strokeStyle = "rgba(226,232,240,0.75)";
    ctx.lineWidth = 1.3;
    if (bullTargets.length > 0) {{
      const y0 = bTopEdge + 2;
      const y1 = Math.min(midY - 8, Math.max(y0 + 18, bBracketBot - 2));
      ctx.beginPath(); ctx.moveTo(bracketX - 5, y0); ctx.lineTo(bracketX, y0);
      ctx.lineTo(bracketX, y1); ctx.lineTo(bracketX - 5, y1); ctx.stroke();
      for (let i = 0; i < bullTargets.length; i++) {{
        const frac = bullTargets.length === 1 ? 0.5 : i / (bullTargets.length - 1);
        const py = y0 + 2 + frac * Math.max(8, y1 - y0 - 4);
        bullPortYs.push(py);
        ctx.fillStyle = hoveredCurveSymbol === bullTargets[i].symbol ? "#fffbeb" : "#6ee7b7";
        ctx.fillRect(portX - 2, py - 1, 3.5, 2);
      }}
    }}
    if (bearTargets.length > 0) {{
      const y1 = rBotEdge - 2;
      const y0 = Math.max(midY + 8, Math.min(y1 - 18, rBracketTop + 2));
      ctx.beginPath(); ctx.moveTo(bracketX - 5, y0); ctx.lineTo(bracketX, y0);
      ctx.lineTo(bracketX, y1); ctx.lineTo(bracketX - 5, y1); ctx.stroke();
      for (let i = 0; i < bearTargets.length; i++) {{
        const frac = bearTargets.length === 1 ? 0.5 : i / (bearTargets.length - 1);
        const py = y0 + 2 + frac * Math.max(8, y1 - y0 - 4);
        bearPortYs.push(py);
        ctx.fillStyle = hoveredCurveSymbol === bearTargets[i].symbol ? "#fffbeb" : "#fca5a5";
        ctx.fillRect(portX - 2, py - 1, 3.5, 2);
      }}
    }}

    // 1-to-1 Reel-Style S-Curve Dotted Bezier Cables + Full Hover Highlight
    const cableStartX = portX + 3;
    const drawCables = (targets, portYs, isBull) => {{
      if (!targets.length || !portYs.length) return;
      // Draw non-hovered cables first, hovered cable last on top
      const ordered = targets.map((t, idx) => ({{ t, idx, isHov: hoveredCurveSymbol === t.symbol }}));
      ordered.sort((a, b) => Number(a.isHov) - Number(b.isHov));

      ordered.forEach(({{ t, idx, isHov }}) => {{
        const startY = portYs[idx] ?? portYs[portYs.length - 1];
        const endY = t.endY;
        const cp1x = cableStartX + (w - cableStartX) * 0.38;
        const cp2x = cableStartX + (w - cableStartX) * 0.68;

        ctx.save();
        ctx.strokeStyle = isHov
          ? "#fffbeb"
          : (hoveredCurveSymbol
              ? (isBull ? "rgba(52,211,153,0.22)" : "rgba(248,113,113,0.22)")
              : (isBull ? "rgba(52,211,153,0.62)" : "rgba(248,113,113,0.62)"));
        ctx.lineWidth = isHov ? 2.5 : 1.4;
        if (isHov) {{
          ctx.shadowColor = isBull ? "#34d399" : "#f87171";
          ctx.shadowBlur = 12;
        }}
        ctx.setLineDash([4, 3]);
        ctx.lineDashOffset = -(dt * 28);
        ctx.beginPath();
        ctx.moveTo(cableStartX, startY);
        ctx.bezierCurveTo(cp1x, startY, cp2x, endY, w - 2, endY);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.restore();

        const u = (dt * 0.62 + idx * 0.11) % 1.0;
        const mu = 1 - u;
        const px = mu*mu*mu*cableStartX + 3*mu*mu*u*cp1x + 3*mu*u*u*cp2x + u*u*u*(w - 2);
        const py = mu*mu*mu*startY + 3*mu*mu*u*startY + 3*mu*u*u*endY + u*u*u*endY;

        ctx.fillStyle = isHov ? "#fffbeb" : (isBull ? "#6ee7b7" : "#fca5a5");
        ctx.shadowColor = isHov ? "#fffbeb" : (isBull ? "#10b981" : "#ef4444");
        ctx.shadowBlur = isHov ? 12 : 7;
        ctx.beginPath(); ctx.arc(px, py, isHov ? 3.2 : 2.1, 0, Math.PI * 2); ctx.fill();
        ctx.shadowBlur = 0;
      }});
    }};
    drawCables(bullTargets, bullPortYs, true);
    drawCables(bearTargets, bearPortYs, false);

    if (dispAnimProgress < 1.0) {{
      dispAnimProgress = Math.min(1.0, dispAnimProgress + 0.04);
      drawDisplacementCurves(dispAnimProgress);
    }}
    pulseFrameId = requestAnimationFrame(frame);
  }}
  pulseFrameId = requestAnimationFrame(frame);
}}

function renderCards() {{
  const fc = SNAPSHOT.flow_centerpiece || {{}};
  let bulls = fc.bullish_cards || [];
  let bears = fc.bearish_cards || [];
  if (activeSectorFilter) {{
    bulls = bulls.filter(c => c.sector === activeSectorFilter);
    bears = bears.filter(c => c.sector === activeSectorFilter);
  }}

  const meta = SNAPSHOT.meta;
  document.getElementById("radarMetaNote").textContent =
    `${{meta.asset_class}} · ${{meta.universe}} · ${{meta.timeframe}} · Last bar ${{meta.last_bar_date}}${{activeSectorFilter ? " · Sector: " + activeSectorFilter : ""}}`;
  document.getElementById("radarStatsPills").innerHTML = `
    <span class="pill pill-bull">Zero-Look-Ahead Non-Repainting</span>
    <span class="pill pill-cyan">Auto-Adjusted Structure</span>
  `;

  function buildCardHtml(c, isBull, idx) {{
    const cls = isBull ? "bull" : "bear";
    const chgCls = c.change_pct >= 0 ? "up" : "dn";
    const dots = [1,2,3,4,5].map(k =>
      `<span class="conv-dot ${{k <= c.conviction ? (isBull ? 'on-bull' : 'on-bear') : ''}}"></span>`
    ).join("");
    const matrix = (c.dot_matrix || []).map(v =>
      `<span class="dm-sq ${{v > 0 ? 'p' : (v < 0 ? 'n' : '')}}"></span>`
    ).join("");
    const structCls = c.structure_dir > 0 ? "pill-bull" : (c.structure_dir < 0 ? "pill-bear" : "");
    const delivBadge = c.delivery_pct ? `<span class="badge-mini">Del ${{c.delivery_pct.toFixed(0)}}%</span>` : "";
    const volBadge = `<span class="badge-mini">Vz ${{c.mad_vol_z >= 0 ? '+' : ''}}${{c.mad_vol_z.toFixed(1)}}</span>`;
    const warnBadge = c.exhaustion_alert ? `<span class="badge-warn">${{c.exhaustion_alert}}</span>` :
                      (c.fno_ban ? `<span class="badge-warn">F&O BAN</span>` :
                      (c.is_anomaly ? `<span class="badge-mini" style="color:#fbbf24;border-color:rgba(245,158,11,0.4);">ML ${{c.anomaly_score}}</span>` : ""));

    const cardJson = encodeURIComponent(JSON.stringify({{
      symbol: c.symbol, sector: c.sector, anomaly: c.anomaly_score,
      volz: c.mad_vol_z, deliv: c.delivery_pct, deliv_d: c.delivery_delta,
      climax: c.climax_score, deal: c.deal_net_cr, corp: c.corp_action
    }}));

    return `<div class="stock-card ${{cls}}" data-symbol="${{c.symbol}}" onclick="openDrilldown('${{c.symbol}}')"
      onmouseenter="highlightFromCard('${{c.symbol}}'); showTooltip(event, '${{cardJson}}')"
      onmouseleave="highlightFromCard(null); hideTooltip()">
      <div class="sc-top">
        <span class="sc-sym">${{c.display}}</span>
        <span class="sc-rank-badge">${{c.rank || String(idx+1).padStart(2,'0')}}</span>
      </div>
      <div class="sc-mid">
        <span class="sc-chg ${{chgCls}}">${{fmtPct(c.change_pct)}}</span>
        <span class="sc-px-val">${{fmtNum(c.price)}}</span>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
        <div class="conv-dots">${{dots}}</div>
        <span class="struct-pill ${{structCls}}">${{c.structure || "RANGE"}}</span>
      </div>
      <div class="dot-matrix">${{matrix}}</div>
      <div class="sc-dists">
        <div class="sc-dist-cell">ST<span>${{c.st_dist_pct !== null ? fmtPct(c.st_dist_pct) : "—"}}</span></div>
        <div class="sc-dist-cell">OB<span>${{c.ob_dist_pct !== null ? fmtPct(c.ob_dist_pct) : "—"}}</span></div>
        <div class="sc-dist-cell">FVG<span>${{c.fvg_dist_pct !== null ? fmtPct(c.fvg_dist_pct) : "—"}}</span></div>
        <div class="sc-dist-cell">LIQ<span>${{c.liq_dist_pct !== null ? fmtPct(c.liq_dist_pct) : c.liq_status}}</span></div>
      </div>
      <div class="sc-foot">${{volBadge}}${{delivBadge}}${{warnBadge}}</div>
    </div>`;
  }}

  document.getElementById("bullCards").innerHTML = bulls.length ? bulls.map((c, i) => buildCardHtml(c, true, i)).join("") : `<div style="color:var(--muted);padding:10px;">No bullish cards in filter.</div>`;
  document.getElementById("bearCards").innerHTML = bears.length ? bears.map((c, i) => buildCardHtml(c, false, i)).join("") : `<div style="color:var(--muted);padding:10px;">No bearish cards in filter.</div>`;
  document.querySelectorAll(".stock-card").forEach((el, idx) => {{
    setTimeout(() => el.classList.add("entered"), 24 * idx);
  }});
}}

function highlightFromCard(sym) {{
  hoveredCurveSymbol = sym;
  hoveredPointIdx = null;
  const curve = sym ? ((SNAPSHOT.flow_centerpiece || {{}}).curves || []).find(c => c.symbol === sym) : null;
  updateCurveHud(curve || null);
  syncCardHoverHighlight();
  drawDisplacementCurves(dispAnimProgress);
  drawDotClusterStrip();
}}

function renderSectors() {{
  const sm = SNAPSHOT.sector_matrix || {{}};
  const sectors = sm.sectors || [];
  const tiltBadge = document.getElementById("tiltBadge");
  tiltBadge.textContent = `Tilt: ${{sm.tilt || "Mixed"}}`;
  tiltBadge.className = "pill " + (sm.tilt === "Risk-on" ? "pill-bull" : (sm.tilt === "Defensive" ? "pill-amber" : ""));

  document.getElementById("heatmapGrid").innerHTML = sectors.map(s => {{
    const chg = Number(s.change_1d_pct || 0);
    const intensity = Math.min(0.45, Math.max(0.08, Math.abs(chg) * 0.14 + Math.abs(s.rrg_score || 0) * 0.03));
    const bg = chg >= 0
      ? `linear-gradient(145deg, rgba(16,185,129,${{intensity}}), rgba(10,16,29,0.92))`
      : `linear-gradient(145deg, rgba(239,68,68,${{intensity}}), rgba(10,16,29,0.92))`;
    const dotCol = s.quadrant === "Leading" ? "#34d399" : (s.quadrant === "Improving" ? "#22d3ee" : (s.quadrant === "Weakening" ? "#fbbf24" : "#f87171"));
    const isAct = activeSectorFilter === s.key ? "active-filter" : "";
    return `<div class="hm-cell ${{isAct}}" style="background:${{bg}};" onclick="toggleSectorFilter('${{s.key}}')" title="${{s.label}} · ${{s.quadrant}} · 1M: ${{fmtPct(s.return_1m_pct)}} · Breadth: ${{s.breadth_pct}}%">
      <span class="hm-pulse" style="background:${{dotCol}};"></span>
      <div class="hm-name">${{s.key}}</div>
      <div class="hm-chg ${{chg >= 0 ? 'up' : 'dn'}}">${{fmtPct(chg)}}</div>
      <div class="hm-quad">${{s.quadrant}} · ${{s.breadth_pct.toFixed(0)}}%B</div>
    </div>`;
  }}).join("");

  document.getElementById("btnClearSecFilter").style.display = activeSectorFilter ? "inline-block" : "none";
  renderFloatingSectorBars();
}}

function toggleSectorFilter(secKey) {{
  activeSectorFilter = activeSectorFilter === secKey ? null : secKey;
  hoveredCurveSymbol = null;
  hoveredPointIdx = null;
  updateCurveHud(null);
  renderSectors();
  renderCards();
  drawDotClusterStrip();
  drawDisplacementCurves(dispAnimProgress);
  startSpinePulseAnimation();
}}

function replayFlowAnimation() {{
  dispAnimProgress = 0.05;
  document.querySelectorAll(".stock-card").forEach(el => el.classList.remove("entered"));
  setTimeout(() => {{
    document.querySelectorAll(".stock-card").forEach((el, idx) => {{
      setTimeout(() => el.classList.add("entered"), 32 * idx);
    }});
  }}, 40);
  startSpinePulseAnimation();
}}

function renderInstitutionalTables() {{
  const inst = SNAPSHOT.institutional || {{}};
  const ban = inst.fno_ban_list || [];
  document.getElementById("banBadge").textContent = `F&O Ban (${{ban.length}}): ${{ban.slice(0,4).join(", ") || "None"}}`;
  const deals = (inst.recent_deals || []).slice(0, 10);
  document.getElementById("dealsTable").innerHTML =
    `<thead><tr><th>Type</th><th>Symbol</th><th>Side</th><th>Value</th><th>Client</th></tr></thead><tbody>` +
    (deals.length ? deals.map(d => `<tr>
      <td>${{d.kind}}</td><td><strong>${{d.symbol}}</strong></td>
      <td class="${{d.side==='BUY'?'up':'dn'}}">${{d.side}}</td>
      <td>₹${{fmtNum(d.value_cr,1)}} Cr</td>
      <td style="color:var(--muted);">${{(d.client||"").slice(0,26)}}</td>
    </tr>`).join("") : `<tr><td colspan="5" style="color:var(--muted);">No recent bulk/block deals cached.</td></tr>`) + `</tbody>`;

  document.getElementById("oiDateBadge").textContent = `OI: ${{inst.oi_date || "Latest"}}`;
  const deriv = inst.nsdl_derivatives || {{}};
  const dRows = Object.entries(deriv);
  document.getElementById("derivTable").innerHTML =
    `<thead><tr><th>Segment</th><th>FPI Buy</th><th>FPI Sell</th><th>Net Cr</th><th>OI Cr</th></tr></thead><tbody>` +
    (dRows.length ? dRows.map(([seg, v]) => `<tr>
      <td><strong>${{seg}}</strong></td><td>₹${{fmtNum(v.buy_cr,0)}}</td><td>₹${{fmtNum(v.sell_cr,0)}}</td>
      <td class="${{(v.net_cr||0)>=0?'up':'dn'}}">${{fmtCr(v.net_cr)}}</td><td>₹${{fmtNum(v.oi_cr,0)}}</td>
    </tr>`).join("") : `<tr><td colspan="5" style="color:var(--muted);">NSDL FPI derivatives table pending refresh.</td></tr>`) + `</tbody>`;

  const m = SNAPSHOT.meta;
  document.getElementById("footerLeft").textContent =
    `${{m.title}}: Built by ${{m.author}} using Python, Pandas, scikit-learn, yfinance, TradingView Lightweight Charts, CSS & JavaScript. Served via Starlette/Uvicorn, GitHub Pages & Streamlit`;
  document.getElementById("footerRight").textContent =
    "Delayed Market Data · Educational analysis only";
}}

function showTooltip(ev, encoded) {{
  const d = JSON.parse(decodeURIComponent(encoded));
  const tip = document.getElementById("cardTooltip");
  tip.innerHTML = `
    <div style="font-weight:800;font-size:11.5px;margin-bottom:3px;">${{d.symbol}} · <span style="color:#38bdf8;">${{d.sector}}</span></div>
    <div style="font-family:var(--mono);font-size:10px;display:grid;gap:2px;">
      <div>MAD Vol Z-Score: <strong>${{d.volz >= 0 ? "+" : ""}}${{d.volz}}</strong></div>
      <div>IsolationForest Anomaly: <strong>${{d.anomaly}}/100</strong></div>
      <div>Delivery %: <strong>${{d.deliv !== null && d.deliv !== undefined ? d.deliv + "%" : "—"}}</strong> ${{d.deliv_d ? "(" + (d.deliv_d > 0 ? "+" : "") + d.deliv_d + "% DoD)" : ""}}</div>
      <div>Exhaustion Climax: <strong>${{d.climax}}/100</strong></div>
      ${{d.deal ? `<div>Bulk/Block Net: <strong>${{fmtCr(d.deal)}}</strong></div>` : ""}}
      ${{d.corp ? `<div style="color:#fbbf24;">Corp Action: ${{d.corp.purpose}} (${{d.corp.ex_date}})</div>` : ""}}
    </div>`;
  tip.style.display = "block";
  tip.style.left = Math.min(window.innerWidth - 280, ev.clientX + 14) + "px";
  tip.style.top = Math.min(window.innerHeight - 160, ev.clientY + 14) + "px";
}}
function hideTooltip() {{ document.getElementById("cardTooltip").style.display = "none"; }}

// ---------------- Drill-Down Modal ----------------
function isLiveApiAvailable() {{
  return Boolean(!EMBED_MODE && (API_BASE || window.location.protocol.startsWith("http")));
}}

function markPendingRefresh() {{
  const btn = document.getElementById("btnRefreshNow");
  if (!btn) return;
  const meta = SNAPSHOT.meta || {{}};
  const selMode = document.getElementById("selRefreshMode").value;
  const selSec = Math.max(15, parseInt(document.getElementById("inpInterval").value || "60", 10));
  const changed =
    document.getElementById("selAsset").value !== meta.asset_class ||
    document.getElementById("selUniverse").value !== meta.universe ||
    document.getElementById("selTimeframe").value !== meta.timeframe ||
    selMode !== committedRefreshMode ||
    selSec !== committedIntervalSec;
  btn.classList.toggle("btn-pending", changed);
  btn.textContent = "Apply & Refresh";
}}

function positionEmbedModal() {{
  if (!EMBED_MODE) return;
  const box = document.querySelector("#chartModal .modal-box");
  if (!box) return;
  let topPx = 28;
  let modalH = 680;
  try {{
    const fe = window.frameElement;
    if (fe && window.parent) {{
      const rect = fe.getBoundingClientRect();
      const winH = window.parent.innerHeight || 800;
      modalH = Math.min(720, Math.max(480, winH - 90));
      const visibleTopInFrame = Math.max(16, -rect.top + 28);
      const shell = document.querySelector(".shell");
      const maxH = shell ? shell.scrollHeight : document.documentElement.scrollHeight;
      const maxTop = Math.max(16, maxH - modalH - 20);
      topPx = Math.min(maxTop, Math.max(16, visibleTopInFrame + Math.max(0, (winH - modalH) * 0.18)));
    }}
  }} catch (e) {{
    topPx = Math.max(16, (lastClickPageY || 180) - 240);
  }}
  box.style.maxHeight = modalH + "px";
  box.style.marginTop = Math.round(topPx) + "px";
}}

function openDrilldown(symbol) {{
  modalSymbol = symbol;
  const dd = (SNAPSHOT.drilldowns || {{}})[symbol];
  if (!dd) {{
    if (isLiveApiAvailable()) {{
      fetch(`${{API_BASE}}/api/drilldown?symbol=${{encodeURIComponent(symbol)}}&timeframe=${{modalTf}}`)
        .then(r => r.json())
        .then(payload => {{
          SNAPSHOT.drilldowns[symbol] = payload;
          openDrilldown(symbol);
        }}).catch(() => {{}});
    }}
    return;
  }}
  const tfs = Object.keys(dd.timeframes || {{}});
  if (!dd.timeframes[modalTf] && tfs.length) modalTf = tfs[0];
  positionEmbedModal();
  document.getElementById("chartModal").classList.add("open");
  document.querySelectorAll("#modalTfBtns .toggle-pill").forEach(b => b.classList.toggle("active", b.dataset.tf === modalTf));
  renderModalContent();
}}

function renderModalContent() {{
  const dd = (SNAPSHOT.drilldowns || {{}})[modalSymbol];
  if (!dd) return;
  const tfData = (dd.timeframes || {{}})[modalTf];
  document.getElementById("modalTitle").textContent = `${{dd.display || dd.symbol}} (${{modalTf}})`;
  const pill = document.getElementById("modalPricePill");
  pill.textContent = `${{fmtNum(dd.price)}} (${{fmtPct(dd.change_pct)}})`;
  pill.className = "pill " + ((dd.change_pct || 0) >= 0 ? "pill-bull" : "pill-bear");
  if (!tfData || !tfData.candles || !tfData.candles.length) {{
    if (isLiveApiAvailable() && !dd._fetchingTf) {{
      dd._fetchingTf = true;
      document.getElementById("modalSidebar").innerHTML = `<div class="sb-sec">Loading ${{modalTf}} live bars...</div>`;
      fetch(`${{API_BASE}}/api/drilldown?symbol=${{encodeURIComponent(modalSymbol)}}&timeframe=${{modalTf}}`)
        .then(r => r.json())
        .then(payload => {{
          dd.timeframes = Object.assign({{}}, dd.timeframes || {{}}, payload.timeframes || {{}});
          dd._fetchingTf = false;
          if (dd.timeframes[modalTf]) renderModalContent();
          else document.getElementById("modalSidebar").innerHTML = `<div class="sb-sec">No bars for ${{modalTf}}.</div>`;
        }})
        .catch(() => {{
          dd._fetchingTf = false;
          document.getElementById("modalSidebar").innerHTML = `<div class="sb-sec">No bars for ${{modalTf}}.</div>`;
        }});
      return;
    }}
    const avail = Object.keys(dd.timeframes || {{}}).join(", ") || "none";
    document.getElementById("modalSidebar").innerHTML = `<div class="sb-sec">No preloaded bars for ${{modalTf}} in static snapshot (available: ${{avail}}).</div>`;
    return;
  }}
  renderChartAndOverlays(tfData);
  renderModalSidebar(dd, tfData);
}}

function renderChartAndOverlays(tfData) {{
  const wrap = document.getElementById("lwChartWrap");
  const overlayCanvas = document.getElementById("zoneOverlayCanvas");
  Array.from(wrap.children).forEach(ch => {{ if (ch !== overlayCanvas) ch.remove(); }});
  if (lwChart) {{ try {{ lwChart.remove(); }} catch(e) {{}} lwChart = null; }}

  const candles = tfData.candles;
  if (window.LightweightCharts && typeof window.LightweightCharts.createChart === "function") {{
    lwChart = window.LightweightCharts.createChart(wrap, {{
      width: wrap.clientWidth || 860, height: 470,
      layout: {{ background: {{ color: "#060a13" }}, textColor: "#94a3b8", fontFamily: "JetBrains Mono, monospace" }},
      grid: {{ vertLines: {{ color: "rgba(148,163,184,0.07)" }}, horzLines: {{ color: "rgba(148,163,184,0.07)" }} }},
      crosshair: {{ mode: 0 }},
      rightPriceScale: {{ borderColor: "rgba(148,163,184,0.2)" }},
      timeScale: {{ borderColor: "rgba(148,163,184,0.2)", timeVisible: modalTf !== "1D" }},
    }});
    lwCandleSeries = lwChart.addCandlestickSeries({{
      upColor: "#10b981", downColor: "#ef4444",
      borderUpColor: "#34d399", borderDownColor: "#f87171",
      wickUpColor: "#34d399", wickDownColor: "#f87171",
    }});
    lwCandleSeries.setData(candles.map(c => ({{ time: c.time, open: c.open, high: c.high, low: c.low, close: c.close }})));

    if (modalLayers.vwap && tfData.vwap_series && tfData.vwap_series.length) {{
      const vwapLine = lwChart.addLineSeries({{ color: "#e2e8f0", lineWidth: 1.4, lineStyle: 1, title: "VWAP" }});
      vwapLine.setData(tfData.vwap_series);
    }}
    if (modalLayers.vdelta && tfData.vol_delta_series && tfData.vol_delta_series.length) {{
      const vdHist = lwChart.addHistogramSeries({{ priceFormat: {{ type: "volume" }}, priceScaleId: "" }});
      vdHist.priceScale().applyOptions({{ scaleMargins: {{ top: 0.80, bottom: 0.0 }} }});
      vdHist.setData(tfData.vol_delta_series);
    }}
    const addPriceLine = (price, color, title, style=2) => {{
      if (price === null || price === undefined) return;
      lwCandleSeries.createPriceLine({{ price, color, lineWidth: 1, lineStyle: style, axisLabelVisible: true, title }});
    }};
    addPriceLine(tfData.pdh, "rgba(245,158,11,0.78)", "PDH", 2);
    addPriceLine(tfData.pdl, "rgba(245,158,11,0.78)", "PDL", 2);
    addPriceLine(tfData.orh, "rgba(139,92,246,0.72)", "ORH", 3);
    addPriceLine(tfData.orl, "rgba(139,92,246,0.72)", "ORL", 3);
    if (modalLayers.liquidity) {{
      (tfData.liquidity_pools || []).filter(q => !q.swept).slice(-4).forEach(q => {{
        addPriceLine(q.level, q.dir > 0 ? "rgba(52,211,153,0.65)" : "rgba(248,113,113,0.65)", q.side, 1);
      }});
    }}
    if (modalLayers.structure && tfData.bos_events) {{
      lwCandleSeries.setMarkers(tfData.bos_events.slice(-10).map(ev => ({{
        time: ev.time, position: ev.dir > 0 ? "aboveBar" : "belowBar",
        color: ev.dir > 0 ? "#34d399" : "#f87171", shape: ev.dir > 0 ? "arrowUp" : "arrowDown", text: ev.short,
      }})));
    }}
    lwChart.timeScale().fitContent();
    const drawBoxes = () => drawZoneBoxesOnOverlay(overlayCanvas, wrap, tfData);
    lwChart.timeScale().subscribeVisibleLogicalRangeChange(drawBoxes);
    setTimeout(drawBoxes, 60);
  }} else {{
    drawFallbackCandlestickCanvas(overlayCanvas, wrap, tfData);
  }}
}}

function drawZoneBoxesOnOverlay(canvas, wrap, tfData) {{
  if (!lwChart || !lwCandleSeries) return;
  const dpr = window.devicePixelRatio || 1;
  const w = wrap.clientWidth || 860, h = wrap.clientHeight || 470;
  canvas.width = w * dpr; canvas.height = h * dpr;
  canvas.style.width = w + "px"; canvas.style.height = h + "px";
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const ts = lwChart.timeScale();
  const drawRects = (items, fillBull, fillBear, strokeBull, strokeBear, tagPrefix) => {{
    (items || []).filter(z => !z.mitigated).slice(-5).forEach(z => {{
      const y1 = lwCandleSeries.priceToCoordinate(z.top);
      const y2 = lwCandleSeries.priceToCoordinate(z.bottom);
      if (y1 === null || y2 === null) return;
      let x1 = ts.timeToCoordinate(z.start_time), x2 = ts.timeToCoordinate(z.end_time);
      if (x1 === null) x1 = 40;
      if (x2 === null) x2 = w - 70;
      const rx = Math.max(0, Math.min(x1, x2)), rw = Math.max(24, Math.abs(x2 - x1));
      const ry = Math.min(y1, y2), rh = Math.max(4, Math.abs(y2 - y1));
      ctx.fillStyle = z.dir > 0 ? fillBull : fillBear;
      ctx.strokeStyle = z.dir > 0 ? strokeBull : strokeBear;
      ctx.lineWidth = 1;
      ctx.fillRect(rx, ry, rw, rh); ctx.strokeRect(rx, ry, rw, rh);
      ctx.fillStyle = z.dir > 0 ? "#6ee7b7" : "#fca5a5";
      ctx.font = "600 9px JetBrains Mono, monospace";
      ctx.fillText(`${{tagPrefix}} ${{fmtNum(z.bottom)}}-${{fmtNum(z.top)}}`, rx + 4, ry + 10);
    }});
  }};
  if (modalLayers.ob) drawRects(tfData.order_blocks, "rgba(16,185,129,0.16)", "rgba(239,68,68,0.16)", "rgba(52,211,153,0.55)", "rgba(248,113,113,0.55)", "Order Block");
  if (modalLayers.fvg) drawRects(tfData.fvgs, "rgba(6,182,212,0.15)", "rgba(245,158,11,0.15)", "rgba(34,211,238,0.5)", "rgba(251,191,36,0.5)", "FVG");
}}

function drawFallbackCandlestickCanvas(canvas, wrap, tfData) {{
  const dpr = window.devicePixelRatio || 1;
  const w = wrap.clientWidth || 860, h = wrap.clientHeight || 470;
  canvas.width = w * dpr; canvas.height = h * dpr;
  canvas.style.width = w + "px"; canvas.style.height = h + "px";
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const candles = tfData.candles || [];
  if (!candles.length) return;
  const minP = Math.min(...candles.map(c => c.low)) * 0.995, maxP = Math.max(...candles.map(c => c.high)) * 1.005;
  const py = p => 20 + ((maxP - p) / Math.max(maxP - minP, 1e-6)) * (h - 60);
  const step = (w - 60) / candles.length;
  candles.forEach((c, i) => {{
    const x = 20 + i * step + step * 0.5, up = c.close >= c.open;
    ctx.strokeStyle = up ? "#34d399" : "#f87171"; ctx.fillStyle = up ? "#10b981" : "#ef4444";
    ctx.beginPath(); ctx.moveTo(x, py(c.high)); ctx.lineTo(x, py(c.low)); ctx.stroke();
    const yO = py(c.open), yC = py(c.close);
    ctx.fillRect(x - step * 0.32, Math.min(yO, yC), Math.max(2, step * 0.64), Math.max(2, Math.abs(yC - yO)));
  }});
}}

function renderModalSidebar(dd, tfData) {{
  const nob = tfData.nearest_ob, nfvg = tfData.nearest_fvg, nliq = tfData.nearest_liq;
  document.getElementById("modalSidebar").innerHTML = `
    <div class="sb-sec">
      <div class="sb-title">1. STRUCTURE</div>
      <div class="sb-row"><span>Causal Bias</span><strong class="${{tfData.bias==='BULLISH'?'up':'dn'}}">${{tfData.bias}}</strong></div>
      <div class="sb-row"><span>Latest Event</span><strong>${{tfData.structure_label || tfData.structure}}</strong></div>
      <div class="sb-row"><span>Dist to Struct</span><strong>${{tfData.st_dist_pct !== null ? fmtPct(tfData.st_dist_pct) : "—"}}</strong></div>
      <div class="sb-row"><span>VWAP</span><strong>${{fmtNum(tfData.latest_vwap)}}</strong></div>
    </div>
    <div class="sb-sec">
      <div class="sb-title">2. ZONES (OB &amp; FVG)</div>
      <div class="sb-row"><span>Nearest OB</span><strong>${{nob ? (nob.dir>0?'Bull':'Bear') + ' ' + fmtNum(nob.bottom) + '–' + fmtNum(nob.top) : 'None'}}</strong></div>
      <div class="sb-row"><span>OB Distance</span><strong>${{nob ? fmtPct(nob.dist_pct) : '—'}}</strong></div>
      <div class="sb-row"><span>Nearest FVG</span><strong>${{nfvg ? (nfvg.dir>0?'Bull':'Bear') + ' ' + fmtNum(nfvg.bottom) + '–' + fmtNum(nfvg.top) : 'None'}}</strong></div>
      <div class="sb-row"><span>FVG Distance</span><strong>${{nfvg ? fmtPct(nfvg.dist_pct) : '—'}}</strong></div>
    </div>
    <div class="sb-sec">
      <div class="sb-title">3. LIQUIDITY</div>
      <div class="sb-row"><span>Pool Status</span><strong>${{tfData.liq_status}}</strong></div>
      <div class="sb-row"><span>Nearest Pool</span><strong>${{nliq ? nliq.side + ' ' + fmtNum(nliq.level) : '—'}}</strong></div>
      <div class="sb-row"><span>PDH / PDL</span><strong>${{fmtNum(tfData.pdh)}} / ${{fmtNum(tfData.pdl)}}</strong></div>
      <div class="sb-row"><span>ORH / ORL</span><strong>${{fmtNum(tfData.orh)}} / ${{fmtNum(tfData.orl)}}</strong></div>
    </div>
    <div class="sb-sec">
      <div class="sb-title">4. ORDER FLOW + INSTITUTIONAL</div>
      <div class="sb-row"><span>Volume Delta</span><strong class="${{(tfData.latest_vol_delta||0)>=0?'up':'dn'}}">${{fmtNum(tfData.latest_vol_delta, 0)}}</strong></div>
      <div class="sb-row"><span>MAD Vol Z</span><strong>${{dd.mad_vol_z >= 0 ? '+' : ''}}${{dd.mad_vol_z}}</strong></div>
      <div class="sb-row"><span>ML Anomaly</span><strong>${{dd.anomaly_score}}/100</strong></div>
      <div class="sb-row"><span>Delivery %</span><strong>${{dd.delivery_pct !== null && dd.delivery_pct !== undefined ? dd.delivery_pct + '%' : '—'}}</strong></div>
      <div class="sb-row"><span>FII / DII Net</span><strong>${{fmtCr(dd.fii_net_cr)}} / ${{fmtCr(dd.dii_net_cr)}}</strong></div>
      <div class="sb-row"><span>FII Idx Fut L%</span><strong>${{dd.fii_idx_fut_long_pct ?? '—'}}%</strong></div>
      <div class="sb-row"><span>Climax Score</span><strong>${{dd.climax_score}}/100</strong></div>
    </div>
  `;
}}

// ---------------- Live Server / Refresh Wiring ----------------
async function fetchLiveSnapshot() {{
  const asset = document.getElementById("selAsset").value;
  const univ = document.getElementById("selUniverse").value;
  const tf = document.getElementById("selTimeframe").value;
  committedRefreshMode = document.getElementById("selRefreshMode").value;
  committedIntervalSec = Math.max(15, parseInt(document.getElementById("inpInterval").value || "60", 10));
  const canCallApi = isLiveApiAvailable();
  if (!canCallApi) {{
    if (EMBED_MODE) window.parent.postMessage({{ type: "arthapulse_controls", asset_class: asset, universe: univ, timeframe: tf }}, "*");
    const noteEl = document.getElementById("radarMetaNote");
    if (noteEl && (asset !== SNAPSHOT.meta.asset_class || univ !== SNAPSHOT.meta.universe || tf !== SNAPSHOT.meta.timeframe)) {{
      noteEl.textContent = `Static snapshot (${{SNAPSHOT.meta.asset_class}} · ${{SNAPSHOT.meta.universe}} · ${{SNAPSHOT.meta.timeframe}}) · Use Live Server or Streamlit for live switching`;
    }}
    markPendingRefresh();
    replayFlowAnimation();
    return;
  }}
  setupAutoRefresh();
  const btn = document.getElementById("btnRefreshNow");
  btn.textContent = "Refreshing..."; btn.disabled = true; btn.classList.remove("btn-pending");
  try {{
    const url = `${{API_BASE}}/api/snapshot?asset_class=${{encodeURIComponent(asset)}}&universe=${{encodeURIComponent(univ)}}&timeframe=${{encodeURIComponent(tf)}}&refresh=1`;
    const resp = await fetch(url);
    if (resp.ok) {{
      SNAPSHOT = await resp.json();
      activeSectorFilter = null;
      bootRender();
    }}
  }} catch (e) {{ console.warn("Live refresh failed:", e); }}
  finally {{ btn.disabled = false; markPendingRefresh(); }}
}}

function handleControlChange() {{
  markPendingRefresh();
}}

function wireEvents() {{
  document.getElementById("selAsset").addEventListener("change", () => {{
    const asset = document.getElementById("selAsset").value;
    const univs = SNAPSHOT.meta.universes_by_asset[asset] || [];
    document.getElementById("selUniverse").innerHTML = univs.map(u => `<option value="${{u}}">${{u}}</option>`).join("");
    handleControlChange();
  }});
  document.getElementById("selUniverse").addEventListener("change", handleControlChange);
  document.getElementById("selTimeframe").addEventListener("change", handleControlChange);
  document.getElementById("btnRefreshNow").addEventListener("click", fetchLiveSnapshot);
  document.getElementById("btnReplayFlow").addEventListener("click", replayFlowAnimation);
  document.getElementById("btnClearSecFilter").addEventListener("click", () => {{
    activeSectorFilter = null;
    hoveredCurveSymbol = null;
    hoveredPointIdx = null;
    updateCurveHud(null);
    renderSectors();
    renderCards();
    drawDotClusterStrip();
    drawDisplacementCurves(dispAnimProgress);
    startSpinePulseAnimation();
  }});
  document.getElementById("selRefreshMode").addEventListener("change", markPendingRefresh);
  document.getElementById("inpInterval").addEventListener("change", markPendingRefresh);

  document.getElementById("btnCloseModal").addEventListener("click", () => document.getElementById("chartModal").classList.remove("open"));
  document.getElementById("chartModal").addEventListener("click", e => {{ if (e.target.id === "chartModal") document.getElementById("chartModal").classList.remove("open"); }});
  document.querySelectorAll("#modalTfBtns .toggle-pill").forEach(btn => {{
    btn.addEventListener("click", () => {{
      modalTf = btn.dataset.tf;
      document.querySelectorAll("#modalTfBtns .toggle-pill").forEach(b => b.classList.toggle("active", b === btn));
      renderModalContent();
    }});
  }});
  document.querySelectorAll("#modalLayerBtns .toggle-pill").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const l = btn.dataset.layer;
      modalLayers[l] = !modalLayers[l];
      btn.classList.toggle("active", modalLayers[l]);
      renderModalContent();
    }});
  }});
  wireDispCanvasHover();
}}

function setupAutoRefresh() {{
  if (autoTimer) clearInterval(autoTimer);
  if (committedRefreshMode === "auto" && isLiveApiAvailable()) {{
    const sec = Math.max(15, committedIntervalSec || 60);
    autoTimer = setInterval(fetchLiveSnapshot, sec * 1000);
  }}
}}

function resizeEmbedFrame() {{
  if (!EMBED_MODE) return;
  try {{
    const fe = window.frameElement;
    const shell = document.querySelector(".shell");
    if (fe && shell) {{
      document.documentElement.style.overflowY = "hidden";
      document.body.style.overflowY = "hidden";
      const targetH = Math.ceil(shell.getBoundingClientRect().height) + 8;
      const curH = parseFloat(fe.style.height || "0") || fe.clientHeight || 0;
      if (Math.abs(targetH - curH) > 4) {{
        fe.style.height = targetH + "px";
      }}
    }}
  }} catch (e) {{}}
}}

function bootRender() {{
  populateControls();
  markPendingRefresh();
  renderHeaderAndMacro();
  renderSectors();
  renderCards();
  renderInstitutionalTables();
  drawDotClusterStrip();
  dispAnimProgress = 0.05;
  drawDisplacementCurves(0.2);
  startSpinePulseAnimation();
  setTimeout(resizeEmbedFrame, 60);
}}

wireEvents();
bootRender();
window.addEventListener("resize", () => {{
  drawDisplacementCurves(1.0);
  drawDotClusterStrip();
  resizeEmbedFrame();
}});
</script>
</body>
</html>
"""


def write_engine_html(
    snapshot: dict[str, Any],
    out_path: str | Path,
    live_api_base: str = "",
    embed_mode: bool = False,
) -> Path:
    """Render and write the interactive engine HTML view to disk using UTF-8."""
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    html = render_engine_html(snapshot, live_api_base=live_api_base, embed_mode=embed_mode)
    dest.write_text(html, encoding="utf-8")
    return dest
