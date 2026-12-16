# ArthaPulse

**Live Smart Money, Order-Flow & Institutional Radar Dashboard for Equity, Futures, Options & Commodities**  
*Built by Chau* · [Repository](https://github.com/Chau-V/ArthaPulse-agentic-quant-causal-engine) · [Live Static Dashboard (GitHub Pages)](https://chau-v.github.io/ArthaPulse-agentic-quant-causal-engine/)

ArthaPulse is an automated, cloud-safe market intelligence engine for Indian equities, futures proxies, options institutional flow, and global/Indian commodity benchmarks. It combines zero-look-ahead causal Smart Money Concepts (`smartmoneyconcepts`), market regime risk scoring, 21-sector Relative Rotation Graphs (RRG), automated institutional flows (`fpi.nsdl.co.in`, `nselib`, `api.bseindia.com`), Robust MAD Volume Z-Scores, `scikit-learn` `IsolationForest` anomaly detection, and exhaustion/climax alerts across five delivery surfaces.

---

## Key Capabilities (Phase 1)

- **Multi-Asset & Multi-Timeframe Controls:**
  - **Asset Class:** `Equity Cash` *(default)*, `Futures`, `Options`, `Commodities`
  - **Universe:** `NIFTY 50`, `NIFTY Next 50`, `NIFTY 100`, `Top F&O Liquid 150` (adapts automatically by asset class)
  - **Timeframe:** `1D`, `1H`, `15m`, `5m`
- **Macro Tape & Market Regime:**
  - `NIFTY`, `BANKNIFTY`, and `SENSEX` cards with causal `CHoCH`/`BOS`, Order Block distance, and Liquidity status
  - Market Regime badge (`Confirmed uptrend` / `Uptrend under pressure` / `Rally attempt` / `Correction`), Risk Score (`0-100`), Exposure Ceiling %, and live `India VIX`
  - Automated FII/FPI Cash, DII Cash & Absorption %, FII Index Futures Long % & DoD delta, USD/INR, and live Bullish vs Bearish breadth counters
- **Animated 21-Sector Heatmap & Breadth Dot-Cluster:**
  - All 21 NSE sectors/themes (`BANK`, `PVTBANK`, `PSUBANK`, `FINSERV`, `IT`, `AUTO`, `PHARMA`, `HEALTHCARE`, `FMCG`, `METAL`, `REALTY`, `ENERGY`, `OILGAS`, `INFRA`, `PSE`, `CPSE`, `DEFENCE`, `CAPMKT`, `CONSUMPTION`, `MNC`, `MEDIA`) with RRG quadrant, breadth %, and click-to-filter support
- **Signature Live Flow Animation Centerpiece:**
  - Left: Multi-stock ATR-normalized Displacement Curves around a `0` baseline + Ranked Sector Flow Bars
  - Center: Vertical split spine with animated glowing dotted Bezier streams and traveling directional pulses
  - Right: 4-column ranked Bullish and Bearish cards (`01..12`) with 5-dot conviction meter, causal `BOS`/`CHoCH` pills, 12-bar dot-matrix trend, `ST/OB/FVG/LIQ` distances, MAD Volume Z-Score, Delivery %, and ML/Exhaustion badges
- **Interactive Drill-Down Candlestick Chart Modal:**
  - TradingView Lightweight Charts (with zero-dependency HTML5 Canvas fallback)
  - `15m` / `1H` / `1D` timeframe toggle + layer pills (`Order block`, `Fair value gaps`, `Structure`, `Liquidity`, `VWAP`, `Volume Delta`) + `PDH` / `PDL` / `ORH` / `ORL` lines and a 4-section analytical sidebar (`STRUCTURE`, `ZONES`, `LIQUIDITY`, `ORDER FLOW + INSTITUTIONAL`)
- **Quantitative Integrity:**
  - **No Look-Ahead Bias:** Causal bar-close confirmation wrapper around `smartmoneyconcepts`
  - **Corporate-Action Hygiene:** `auto_adjust=True` historical OHLCV for structure detection + BSE upcoming corporate-action awareness
  - **Zero Manual CSV Uploads:** Automated feeds persisted to `data/institutional_cache.json` with graceful fallback

---

## Project Structure

```text
arthapulse/
├── arthapulse/
│   ├── __init__.py
│   ├── config.py                # Asset classes, universes, 21-sector taxonomy
│   ├── universes.py             # Automated NSE constituent lists & sector mapper
│   ├── institutional_feeds.py   # NSDL FPI, nselib OI/delivery/deals, BSE actions, JSON cache
│   ├── causal_smc.py            # Zero-look-ahead causal SMC wrapper + VWAP/VolDelta
│   ├── quant_ml.py              # Regime, 21-sector RRG, MAD Vol Z, IsolationForest, Exhaustion
│   ├── data_loader.py           # Batch yfinance OHLCV loader (auto_adjust=True)
│   ├── engine.py                # Core RadarSnapshot orchestrator
│   └── renderer.py              # Self-contained HTML/Canvas/SVG + Lightweight Charts renderer
├── .streamlit/config.toml       # Dark theme configuration for Streamlit Community Cloud
├── .github/workflows/deploy.yml # Scheduled NSE market-hours GitHub Pages auto-deploy
├── generate_dashboard.py        # CLI static dashboard generator (dashboard.html)
├── live_dashboard_server.py     # Local Starlette + Uvicorn live interactive server
├── streamlit_app.py             # Streamlit Community Cloud entrypoint
├── arthapulse_lab.ipynb         # Interactive Jupyter Notebook (india-market kernel)
└── requirements.txt
```

---

## Running Locally (Windows PowerShell 5.1)

Run all commands in **Windows PowerShell** from `D:\CV\DSAIML\Projects\arthapulse` using the `india-market` Conda environment (`C:\Users\CV\miniconda3\envs\india-market\python.exe`).

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
```

### 1. Generate Standalone CLI Report (`dashboard.html`)
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe generate_dashboard.py --asset-class "Equity Cash" --universe "NIFTY 50" --timeframe "1D" --out dashboard.html
```

### 2. Run Local Live Interactive Server
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe live_dashboard_server.py --host 127.0.0.1 --port 5678
```
Open `http://127.0.0.1:5678` in your browser for live dropdown switching, auto-refresh, and on-demand drill-down charts.

### 3. Run Streamlit App
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe -m streamlit run streamlit_app.py
```

### 4. Run Jupyter Lab / Notebook
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe -m jupyter lab arthapulse_lab.ipynb
```

---

## Phase 2 Roadmap (Local Read-Only Kite MCP)

Phase 2 connects locally to a strictly read-only Zerodha Kite MCP configuration (zero order/GTT execution tools, never committing API keys or secrets) to unlock live Futures OI & basis, strike-wise Option Chain OI Heatmaps, PCR, Max Pain, and live MCX INR commodity futures.

---

_Educational analysis, not investment advice._
