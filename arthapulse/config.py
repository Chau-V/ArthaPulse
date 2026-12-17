"""Configuration, asset-class definitions, 21-sector taxonomy, and paths for ArthaPulse."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"
SKILLS_DIR = ROOT_DIR / ".agents" / "skills"
INSTITUTIONAL_CACHE_PATH = DATA_DIR / "institutional_cache.json"
SNAPSHOT_CACHE_PATH = DATA_DIR / "latest_snapshot.json"
SNAPSHOT_MTF_CACHE_PATH = DATA_DIR / "latest_snapshot_mtf.json"

ASSET_CLASSES = ("Equity Cash", "Futures", "Options", "Commodities")

UNIVERSES_BY_ASSET = {
    "Equity Cash": ("NIFTY 50", "NIFTY Next 50", "NIFTY 100", "Top F&O Liquid 150"),
    "Futures": ("Index & Top F&O Futures", "NIFTY 50", "Top F&O Liquid 150"),
    "Options": ("Index Options Radar", "F&O Liquid Leaders"),
    "Commodities": ("Global & MCX Proxies",),
}

TIMEFRAMES = ("1D", "1H", "15m", "5m")

TIMEFRAME_YF_PARAMS = {
    "1D": {"interval": "1d", "period": "1y"},
    "1H": {"interval": "1h", "period": "60d"},
    "15m": {"interval": "15m", "period": "20d"},
    "5m": {"interval": "5m", "period": "7d"},
}

BENCHMARKS = [
    {"key": "NIFTY", "label": "NIFTY 50", "yf": "^NSEI", "proxy": "NIFTYBEES.NS"},
    {"key": "BANKNIFTY", "label": "BANK NIFTY", "yf": "^NSEBANK", "proxy": "BANKBEES.NS"},
    {"key": "SENSEX", "label": "SENSEX", "yf": "^BSESN", "proxy": None},
]

# Exact 21 NSE Sectoral & Thematic Matrix matching sector-rotation + Heatmap spec
SECTOR_21 = [
    {"key": "BANK", "label": "Nifty Bank", "yf": "^NSEBANK", "group": "financial"},
    {"key": "PVTBANK", "label": "Pvt Bank", "yf": "NIFTY_PVT_BANK.NS", "group": "financial"},
    {"key": "PSUBANK", "label": "PSU Bank", "yf": "^CNXPSUBANK", "group": "cyclical"},
    {"key": "FINSERV", "label": "Fin Service", "yf": "NIFTY_FIN_SERVICE.NS", "group": "financial"},
    {"key": "IT", "label": "Nifty IT", "yf": "^CNXIT", "group": "defensive"},
    {"key": "AUTO", "label": "Nifty Auto", "yf": "^CNXAUTO", "group": "cyclical"},
    {"key": "PHARMA", "label": "Nifty Pharma", "yf": "^CNXPHARMA", "group": "defensive"},
    {"key": "HEALTHCARE", "label": "Healthcare", "yf": "NIFTY_HEALTHCARE.NS", "group": "defensive"},
    {"key": "FMCG", "label": "Nifty FMCG", "yf": "^CNXFMCG", "group": "defensive"},
    {"key": "METAL", "label": "Nifty Metal", "yf": "^CNXMETAL", "group": "cyclical"},
    {"key": "REALTY", "label": "Nifty Realty", "yf": "^CNXREALTY", "group": "cyclical"},
    {"key": "ENERGY", "label": "Nifty Energy", "yf": "^CNXENERGY", "group": "commodity"},
    {"key": "OILGAS", "label": "Oil & Gas", "yf": "NIFTY_OIL_AND_GAS.NS", "group": "commodity"},
    {"key": "INFRA", "label": "Nifty Infra", "yf": "^CNXINFRA", "group": "cyclical"},
    {"key": "PSE", "label": "Nifty PSE", "yf": "^CNXPSE", "group": "theme"},
    {"key": "CPSE", "label": "Nifty CPSE", "yf": "NIFTY_CPSE.NS", "group": "theme"},
    {"key": "DEFENCE", "label": "Defence", "yf": "NIFTY_IND_DEFENCE.NS", "group": "theme"},
    {"key": "CAPMKT", "label": "Cap Markets", "yf": "NIFTY_CAPITAL_MKT.NS", "group": "theme"},
    {"key": "CONSUMPTION", "label": "Consumption", "yf": "^CNXCONSUM", "group": "theme"},
    {"key": "MNC", "label": "Nifty MNC", "yf": "^CNXMNC", "group": "theme"},
    {"key": "MEDIA", "label": "Nifty Media", "yf": "^CNXMEDIA", "group": "theme"},
]

COMMODITIES_UNIVERSE = [
    {"symbol": "GC=F", "display": "GOLD (COMEX)", "sector": "COMMODITY", "unit": "$/oz", "proxy": "GOLDBEES.NS"},
    {"symbol": "SI=F", "display": "SILVER (COMEX)", "sector": "COMMODITY", "unit": "$/oz", "proxy": "SILVERBEES.NS"},
    {"symbol": "CL=F", "display": "WTI CRUDE", "sector": "ENERGY", "unit": "$/bbl", "proxy": None},
    {"symbol": "BZ=F", "display": "BRENT CRUDE", "sector": "ENERGY", "unit": "$/bbl", "proxy": None},
    {"symbol": "NG=F", "display": "NATURAL GAS", "sector": "ENERGY", "unit": "$/MMBtu", "proxy": None},
    {"symbol": "HG=F", "display": "COPPER", "sector": "METAL", "unit": "$/lb", "proxy": None},
    {"symbol": "GOLDBEES.NS", "display": "GOLD BEES (NSE)", "sector": "COMMODITY", "unit": "INR", "proxy": None},
    {"symbol": "SILVERBEES.NS", "display": "SILVER BEES (NSE)", "sector": "COMMODITY", "unit": "INR", "proxy": None},
]

OPTIONS_UNDERLYINGS = [
    {"symbol": "^NSEI", "display": "NIFTY 50 OPT", "sector": "INDEX"},
    {"symbol": "^NSEBANK", "display": "BANKNIFTY OPT", "sector": "BANK"},
    {"symbol": "NIFTY_FIN_SERVICE.NS", "display": "FINNIFTY OPT", "sector": "FINSERV"},
    {"symbol": "^BSESN", "display": "SENSEX OPT", "sector": "INDEX"},
    {"symbol": "RELIANCE.NS", "display": "RELIANCE OPT", "sector": "OILGAS"},
    {"symbol": "HDFCBANK.NS", "display": "HDFCBANK OPT", "sector": "BANK"},
    {"symbol": "ICICIBANK.NS", "display": "ICICIBANK OPT", "sector": "BANK"},
    {"symbol": "INFY.NS", "display": "INFY OPT", "sector": "IT"},
    {"symbol": "TCS.NS", "display": "TCS OPT", "sector": "IT"},
    {"symbol": "SBIN.NS", "display": "SBIN OPT", "sector": "PSUBANK"},
    {"symbol": "M&M.NS", "display": "M&M OPT", "sector": "AUTO"},
    {"symbol": "BAJFINANCE.NS", "display": "BAJFINANCE OPT", "sector": "FINSERV"},
]
