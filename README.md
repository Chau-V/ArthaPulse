# ArthaPulse

**Live Smart Money, Order-Flow & Institutional Radar Dashboard for Equity, Futures, Options & Commodities**  
*Built by Chau* · [Repository](https://github.com/Chau-V/ArthaPulse-agentic-quant-causal-engine) · [Live Static Dashboard (GitHub Pages)](https://chau-v.github.io/ArthaPulse-agentic-quant-causal-engine/)

ArthaPulse is a **skill-orchestrated quantitative & unsupervised ML engine** for Indian equities, futures proxies, options institutional flows, and commodity benchmarks. It pairs **zero-look-ahead bar-close causal market-structure inference** with **robust MAD statistics**, **cross-sectional `IsolationForest` anomaly scoring**, **21-sector Relative Rotation Graphs (RRG)**, and **automated institutional flow pipelines** across five synchronized delivery surfaces.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Ingestion["1. Automated Data & Institutional Pipelines"]
        YF["yfinance OHLCV (auto_adjust=True)"]
        NSDL["fpi.nsdl.co.in (FPI Cash & Derivatives)"]
        NSE["nselib (Participant OI, Delivery %, Bulk/Block, Ban, VIX)"]
        BSE["api.bseindia.com (Corporate Actions)"]
    end

    subgraph Cache["2. Fault-Tolerant Cache Layer"]
        IC["data/institutional_cache.json (15m TTL)"]
        UC["data/universe_cache.json (12h TTL)"]
        SC["data/latest_snapshot.json (30m Warmup)"]
    end

    subgraph Core["3. Causal & Unsupervised ML Engine"]
        CSMC["causal_smc.py (Bar-Close Non-Repainting SMC)"]
        QML["quant_ml.py (MAD Z-Score, IsolationForest, Displacement)"]
        SK["Domain Skills (regime.py, sectors.py, exhaustion.py)"]
        ENG["engine.py (run_radar Orchestrator)"]
    end

    subgraph Surfaces["4. Delivery Surfaces"]
        CLI["generate_dashboard.py -> dashboard.html"]
        SRV["live_dashboard_server.py (Starlette/Uvicorn :5678)"]
        ST["streamlit_app.py (Streamlit Cloud)"]
        NB["arthapulse_lab.ipynb (JupyterLab)"]
        GHP["GitHub Actions CI/CD -> GitHub Pages (15m IST)"]
    end

    YF --> ENG
    NSDL --> IC --> ENG
    NSE --> IC
    NSE --> UC --> ENG
    BSE --> IC
    ENG --> CSMC
    ENG --> QML
    SK --> QML
    ENG --> SC
    ENG --> CLI
    ENG --> SRV
    ENG --> ST
    ENG --> NB
    CLI --> GHP
```

---

## Methodological & Mathematical Foundations

### 1. Formal Causal Bar-Close Temporal Invariance (`arthapulse/causal_smc.py`)
Standard Smart Money Concepts libraries rely on centered rolling extrema (`.shift(-L)`), which retroactively repaint past swings, structure breaks, and order blocks when future candles arrive. `causal_smc.py` enforces strict **non-anticipative bar-close confirmation**:

- **Causal Swing Pivots (`_causal_swings`):** A pivot at bar $t$ depends strictly on $[t - L, t + L]$ ($L = 5$ daily, $L = 4$ intraday) and becomes observable only at confirmation index $c_{\text{swing}}(t) = t + L$. Polarity alternation is resolved strictly left-to-right so no bar $k > c_{\text{swing}}(t)$ can alter an earlier confirmed pivot.
- **Fair Value Gaps (FVG):** A 3-candle imbalance $[t-1, t, t+1]$ is confirmed at $c_{\text{fvg}}(t) = t + 1$; mitigation is tracked strictly forward ($m > c_{\text{fvg}}(t)$).
- **BOS / CHoCH:** A break at candle $b$ against swing $s$ is confirmed at $c_{\text{bos}} = \max(b, c_{\text{swing}}(s))$ with $c_{\text{bos}} < T$.
- **Prefix Equivalence Invariant (tested in `tests/test_causal_smc.py`):** For any prefix truncation $k < T$ of an OHLCV series $X_{1:T}$,
  $$\mathcal{E}\big(X_{1:k}\big) = \big\{ e \in \mathcal{E}(X_{1:T}) : c(e) < k \big\}$$
  guaranteeing zero look-ahead bias on historical structure detection.

*(Reporting-lag hygiene: post-close NSE bhavcopy `DELIV_PER` and NSDL FPI figures are treated as contextual institutional overlays on intraday views rather than contemporaneous T+0 intraday signals.)*

### 2. Robust Statistics & Cross-Sectional Unsupervised ML (`arthapulse/quant_ml.py`)

- **Prior-Window Robust MAD Volume Z-Score (`compute_mad_volume_zscore`):**  
  Computed strictly against the trailing $W=60$ **prior** sessions $V_{t-W:t-1}$ (excluding the current bar $V_t$ to prevent self-masking):
  $$\text{MAD}_t = \operatorname{median}\!\left(\left|V_{t-W:t-1} - \tilde{V}_{t-W:t-1}\right|\right), \quad \sigma_{\text{rob},t} = \max\!\left(1.4826 \cdot \text{MAD}_t,\; 0.15\,\tilde{V}_{t-W:t-1},\; 1.0\right)$$
  $$Z_{\text{MAD},t} = \operatorname{clip}\!\left(\frac{V_t - \tilde{V}_{t-W:t-1}}{\sigma_{\text{rob},t}},\; -4.0,\; 12.0\right)$$

- **6-D Cross-Sectional `IsolationForest` (`extract_anomaly_features`, `score_isolation_forest`):**  
  Each instrument in the active universe is represented by a 6-dimensional microstructure/flow vector:
  $$\mathbf{x}_i = \left[\, z_{|r|,i},\;\; Z_{\text{MAD},i},\;\; \frac{H_i - L_i}{\text{ATR}_{14,i}},\;\; \text{CLV}_i,\;\; \frac{|O_i - C_{i-1}|}{\text{ATR}_{14,i}},\;\; \frac{\Delta\text{Deliv\%}_i}{10} \,\right]$$
  where $\text{CLV}_i = \frac{2C_i - H_i - L_i}{H_i - L_i} \in [-1, 1]$ is the Close Location Value. `IsolationForest(n_estimators=120, contamination=0.14, random_state=42)` scores the cross-section and min-max normalizes $-\text{decision\_function}(\mathbf{X})$ onto $[0, 100]$.

- **ATR-Normalized Displacement Curve (`compute_displacement_curve`):**  
  Produces the signed trajectory around a $0$ equilibrium baseline:
  $$D_t = \operatorname{clip}\!\left(\frac{C_t - \text{EMA}_{20,t}}{\text{ATR}_{14,t}} \sqrt{\operatorname{clip}\!\left(\frac{V_t}{\operatorname{median}_{20}(V)},\; 0.5,\; 2.5\right)},\; -4.5,\; 4.5\right)$$

### 3. Skill-Orchestrated Domain Modules (`.agents/skills/`)
`quant_ml.py` and `institutional_feeds.py` orchestrate modular quantitative skills:
- `market-regime` (`regime.py`): NIFTY/BANKNIFTY distribution-day clusters, ETF volume proxy (`NIFTYBEES`/`BANKBEES`), follow-through day state, India VIX adjustment, and exposure ceiling.
- `sector-rotation` (`sectors.py`): 21 NSE sectors/themes RRG (`RS-Ratio`, `RS-Momentum`, quadrant classification, cyclical-vs-defensive tilt, constituent breadth).
- `exhaustion-reversal` (`exhaustion.py`): Climax blow-off scoring ($0\text{–}100$) and reversal confirmation alerts.
- `fii-dii-flows`, `technical-analysis`, `indian-market-structure`, `momentum-scanner`, `breakout-planner`, `broker-integration` (Phase 2 Read-Only MCP blueprint).

---

## Key Dashboard Capabilities (Phase 1)

- **Multi-Asset & Multi-Timeframe Controls:** `Equity Cash`, `Futures`, `Options`, `Commodities` across `NIFTY 50`, `NIFTY Next 50`, `NIFTY 100`, `Top F&O Liquid 150`, and `1D` / `1H` / `15m` / `5m`, with synchronized `Manual` (hold-off until `Apply & Refresh`) and `Auto` refresh modes.
- **Macro Tape & Institutional Strip:** `NIFTY`, `BANKNIFTY`, and `SENSEX` cards with inline green-over-red displacement histograms, causal `CHoCH`/`BOS`, Market Regime risk score, `India VIX`, NSDL FPI Cash & Derivatives, Participant-wise F&O OI (`FII Index Futures Long %`), Bulk/Block Deals, and F&O Ban alerts.
- **Signature Flow Radar Centerpiece:** Lagging vs. Leading Sector Dot-Cluster Strip, full-height green-over-red displacement waves with 3-way synchronized hover highlighting (wave + dot + spine bar/Bezier cable + card), traveling `0`-baseline pulse, dense tapered spine waterfall, and 4-column ranked Bullish/Bearish cards.
- **Interactive Drill-Down Modal:** TradingView Lightweight Charts (with zero-dependency HTML5 Canvas fallback), `15m`/`1H`/`1D` lazy live switching, toggleable causal `Order block`, `Fair value gaps`, `Structure`, `Liquidity`, `VWAP`, `Volume Delta`, `PDH`/`PDL`, `ORH`/`ORL`, and a 4-section analytical sidebar.

---

## Reproducible Unit Tests & CI

Deterministic, offline-safe unit tests live in [`tests/`](tests/):
- [`tests/test_causal_smc.py`](tests/test_causal_smc.py): Prefix equivalence proving zero look-ahead bias (`_causal_swings`, `BOS`/`CHoCH`, `FVG`), boundary safety, and VWAP/Volume Delta validity.
- [`tests/test_quant_ml.py`](tests/test_quant_ml.py): Self-bar exclusion & outlier resistance in `compute_mad_volume_zscore`, 6-D feature extraction, `IsolationForest` shock detection, and displacement polarity.
- [`tests/test_universes_and_renderer.py`](tests/test_universes_and_renderer.py): Multi-asset universe resolution and HTML renderer structural/hygiene assertions.

Every push to `main` and every 15-minute NSE market-hours run in [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) executes `python -m unittest discover -s tests -v` before building and deploying GitHub Pages.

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
├── tests/                       # Deterministic unit tests (causal invariance, ML, renderer)
├── .agents/skills/              # Modular domain-skill scripts & references
├── .streamlit/config.toml       # Dark theme configuration for Streamlit Community Cloud
├── .github/workflows/deploy.yml # CI unit tests + 15-min NSE market-hours GitHub Pages deploy
├── generate_dashboard.py        # CLI static dashboard generator (dashboard.html)
├── live_dashboard_server.py     # Local Starlette + Uvicorn live interactive server (:5678)
├── streamlit_app.py             # Streamlit Community Cloud entrypoint
├── arthapulse_lab.ipynb         # Interactive Jupyter Notebook (india-market kernel)
└── requirements.txt
```

---

## Running Locally (Windows PowerShell 5.1)

Run all commands in **Windows PowerShell** (or **Anaconda PowerShell Prompt**) from `D:\CV\DSAIML\Projects\arthapulse` using the `india-market` Conda environment (`C:\Users\CV\miniconda3\envs\india-market\python.exe`).

```powershell
Set-Location D:\CV\DSAIML\Projects\arthapulse
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
```

### 1. Run Reproducible Unit Tests
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe -m unittest discover -s tests -v
```

### 2. Run Local Live Interactive Server
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe live_dashboard_server.py --host 127.0.0.1 --port 5678
```
Open `http://127.0.0.1:5678` in your browser for live dropdown switching, Manual/Auto refresh, and on-demand `15m`/`1H`/`1D` drill-down charts.

### 3. Generate Standalone CLI Report (`dashboard.html`)
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe generate_dashboard.py --asset-class "Equity Cash" --universe "NIFTY 50" --timeframe "1D" --out dashboard.html
```

### 4. Run Streamlit App or Jupyter Lab
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe -m streamlit run streamlit_app.py
```
```powershell
C:\Users\CV\miniconda3\envs\india-market\python.exe -m jupyter lab arthapulse_lab.ipynb
```

---

## Phase 2 Roadmap (Local Read-Only Broker MCP)

Phase 2 integrates locally with a strictly read-only Zerodha Kite MCP configuration (zero order/GTT execution tools, never committing API keys or secrets) to unlock live Futures OI & basis, strike-wise Option Chain OI Heatmaps, PCR, Max Pain, and live MCX INR commodity futures.

---

_Educational analysis, not investment advice._
