"""Universe constituent resolution and 21-sector mapping for ArthaPulse."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .config import COMMODITIES_UNIVERSE, DATA_DIR, OPTIONS_UNDERLYINGS

logger = logging.getLogger(__name__)

UNIVERSE_CACHE_PATH = DATA_DIR / "universe_cache.json"

# Curated fallback lists (used if nselib is offline or rate-limited)
FALLBACK_NIFTY50 = [
    ("RELIANCE", "Oil & Gas"), ("HDFCBANK", "Financial Services"), ("ICICIBANK", "Financial Services"),
    ("INFY", "Information Technology"), ("TCS", "Information Technology"), ("BHARTIARTL", "Telecommunication"),
    ("SBIN", "Financial Services"), ("LT", "Construction"), ("ITC", "Fast Moving Consumer Goods"),
    ("AXISBANK", "Financial Services"), ("KOTAKBANK", "Financial Services"), ("HINDUNILVR", "Fast Moving Consumer Goods"),
    ("BAJFINANCE", "Financial Services"), ("MARUTI", "Automobile and Auto Components"), ("SUNPHARMA", "Healthcare"),
    ("TITAN", "Consumer Durables"), ("M&M", "Automobile and Auto Components"), ("ULTRACEMCO", "Construction Materials"),
    ("NTPC", "Power"), ("ONGC", "Oil Gas & Consumable Fuels"), ("POWERGRID", "Power"),
    ("TATASTEEL", "Metals & Mining"), ("HCLTECH", "Information Technology"), ("ADANIPORTS", "Services"),
    ("WIPRO", "Information Technology"), ("BAJAJFINSV", "Financial Services"), ("COALINDIA", "Metals & Mining"),
    ("TRENT", "Consumer Services"), ("BEL", "Capital Goods"), ("JSWSTEEL", "Metals & Mining"),
    ("ASIANPAINT", "Consumer Durables"), ("NESTLEIND", "Fast Moving Consumer Goods"), ("TECHM", "Information Technology"),
    ("HINDALCO", "Metals & Mining"), ("BAJAJ-AUTO", "Automobile and Auto Components"), ("GRASIM", "Construction Materials"),
    ("EICHERMOT", "Automobile and Auto Components"), ("CIPLA", "Healthcare"), ("DRREDDY", "Healthcare"),
    ("SHRIRAMFIN", "Financial Services"), ("SBILIFE", "Financial Services"), ("HDFCLIFE", "Financial Services"),
    ("APOLLOHOSP", "Healthcare"), ("TATACONSUM", "Fast Moving Consumer Goods"), ("BPCL", "Oil Gas & Consumable Fuels"),
    ("ADANIENT", "Metals & Mining"), ("INDUSINDBK", "Financial Services"), ("HEROMOTOCO", "Automobile and Auto Components"),
    ("MAXHEALTH", "Healthcare"), ("INDIGO", "Services"),
]

FALLBACK_NIFTY_NEXT50 = [
    ("HAL", "Capital Goods"), ("DIVISLAB", "Healthcare"), ("DLF", "Realty"), ("PIDILITIND", "Chemicals"),
    ("SIEMENS", "Capital Goods"), ("VBL", "Fast Moving Consumer Goods"), ("CHOLAFIN", "Financial Services"),
    ("BANKBARODA", "Financial Services"), ("PNB", "Financial Services"), ("CANBK", "Financial Services"),
    ("PFC", "Financial Services"), ("RECLTD", "Financial Services"), ("GAIL", "Oil Gas & Consumable Fuels"),
    ("IOC", "Oil Gas & Consumable Fuels"), ("ABB", "Capital Goods"), ("CGPOWER", "Capital Goods"),
    ("TVSMOTOR", "Automobile and Auto Components"), ("MOTHERSON", "Automobile and Auto Components"),
    ("BHEL", "Capital Goods"), ("AMBUJACEM", "Construction Materials"), ("LODHA", "Realty"),
    ("OBEROIRLTY", "Realty"), ("GODREJPROP", "Realty"), ("LTIM", "Information Technology"),
    ("PERSISTENT", "Information Technology"), ("COFORGE", "Information Technology"), ("MPHASIS", "Information Technology"),
    ("TORNTPHARM", "Healthcare"), ("LUPIN", "Healthcare"), ("AUROPHARMA", "Healthcare"),
    ("ZYDUSLIFE", "Healthcare"), ("DABUR", "Fast Moving Consumer Goods"), ("GODREJCP", "Fast Moving Consumer Goods"),
    ("MARICO", "Fast Moving Consumer Goods"), ("COLPAL", "Fast Moving Consumer Goods"), ("BRITANNIA", "Fast Moving Consumer Goods"),
    ("VEDL", "Metals & Mining"), ("JINDALSTEL", "Metals & Mining"), ("NMDC", "Metals & Mining"),
    ("NAUKRI", "Consumer Services"), ("DMART", "Consumer Services"), ("IRCTC", "Consumer Services"),
    ("HAVELLS", "Consumer Durables"), ("DIXON", "Consumer Durables"), ("POLYCAB", "Capital Goods"),
    ("MCX", "Financial Services"), ("BSE", "Financial Services"), ("ANGELONE", "Financial Services"),
    ("MAZDOCK", "Capital Goods"), ("SOLARINDS", "Chemicals"),
]

FALLBACK_EXTRA_FNO = [
    ("KAYNES", "Capital Goods"), ("BHARATFORG", "Automobile and Auto Components"), ("CUMMINSIND", "Capital Goods"),
    ("ASTRAL", "Capital Goods"), ("SUPREMEIND", "Capital Goods"), ("PERSISTENT", "Information Technology"),
    ("FEDERALBNK", "Financial Services"), ("IDFCFIRSTB", "Financial Services"), ("AUBANK", "Financial Services"),
    ("BANDHANBNK", "Financial Services"), ("UNIONBANK", "Financial Services"), ("INDIANB", "Financial Services"),
    ("MUTHOOTFIN", "Financial Services"), ("MANAPPURAM", "Financial Services"), ("LICHSGFIN", "Financial Services"),
    ("CDSL", "Financial Services"), ("CAMS", "Financial Services"), ("KFINTECH", "Financial Services"),
    ("TATAPOWER", "Power"), ("NHPC", "Power"), ("SJVN", "Power"), ("TORNTPOWER", "Power"),
    ("NATIONALUM", "Metals & Mining"), ("SAIL", "Metals & Mining"), ("HINDZINC", "Metals & Mining"),
    ("PRESTIGE", "Realty"), ("PHOENIXLTD", "Realty"), ("BRIGADE", "Realty"),
    ("ZEEL", "Media Entertainment & Publication"), ("SUNTV", "Media Entertainment & Publication"),
    ("PVRINOX", "Media Entertainment & Publication"), ("NAZARA", "Media Entertainment & Publication"),
    ("LAURUSLABS", "Healthcare"), ("BIOCON", "Healthcare"), ("ALKEM", "Healthcare"), ("GLENMARK", "Healthcare"),
    ("FORTIS", "Healthcare"), ("SYNGENE", "Healthcare"), ("PETRONET", "Oil Gas & Consumable Fuels"),
    ("IGL", "Oil Gas & Consumable Fuels"), ("MGL", "Oil Gas & Consumable Fuels"), ("OIL", "Oil Gas & Consumable Fuels"),
    ("HPCL", "Oil Gas & Consumable Fuels"), ("ASHOKLEY", "Automobile and Auto Components"),
    ("TIINDIA", "Automobile and Auto Components"), ("ESCORTS", "Automobile and Auto Components"),
    ("EXIDEIND", "Automobile and Auto Components"), ("APOLLOTYRE", "Automobile and Auto Components"),
    ("BDL", "Capital Goods"), ("COCHINSHIP", "Capital Goods"), ("GRSE", "Capital Goods"),
]

# Explicit symbol-to-21-sector overrides for clean NSE sector mapping
SYMBOL_SECTOR_OVERRIDES: dict[str, str] = {
    "HDFCBANK": "PVTBANK", "ICICIBANK": "PVTBANK", "AXISBANK": "PVTBANK", "KOTAKBANK": "PVTBANK",
    "INDUSINDBK": "PVTBANK", "FEDERALBNK": "PVTBANK", "IDFCFIRSTB": "PVTBANK", "AUBANK": "PVTBANK",
    "BANDHANBNK": "PVTBANK", "RBLBANK": "PVTBANK",
    "SBIN": "PSUBANK", "BANKBARODA": "PSUBANK", "PNB": "PSUBANK", "CANBK": "PSUBANK",
    "UNIONBANK": "PSUBANK", "INDIANB": "PSUBANK", "BANKINDIA": "PSUBANK",
    "BAJFINANCE": "FINSERV", "BAJAJFINSV": "FINSERV", "SHRIRAMFIN": "FINSERV", "CHOLAFIN": "FINSERV",
    "SBILIFE": "FINSERV", "HDFCLIFE": "FINSERV", "ICICIGI": "FINSERV", "PFC": "FINSERV",
    "RECLTD": "FINSERV", "MUTHOOTFIN": "FINSERV", "MANAPPURAM": "FINSERV", "LICHSGFIN": "FINSERV",
    "JIOFIN": "FINSERV",
    "BSE": "CAPMKT", "MCX": "CAPMKT", "CDSL": "CAPMKT", "CAMS": "CAPMKT", "ANGELONE": "CAPMKT",
    "KFINTECH": "CAPMKT", "360ONE": "CAPMKT", "NUVAMA": "CAPMKT",
    "BEL": "DEFENCE", "HAL": "DEFENCE", "MAZDOCK": "DEFENCE", "BDL": "DEFENCE",
    "COCHINSHIP": "DEFENCE", "GRSE": "DEFENCE", "SOLARINDS": "DEFENCE", "DATAPATTNS": "DEFENCE",
    "NTPC": "CPSE", "POWERGRID": "CPSE", "COALINDIA": "CPSE", "BHEL": "PSE", "NHPC": "PSE",
    "SJVN": "PSE", "IRCTC": "PSE", "CONCOR": "PSE", "NBCC": "PSE", "RVNL": "PSE", "IRFC": "PSE",
    "RELIANCE": "OILGAS", "ONGC": "OILGAS", "BPCL": "OILGAS", "IOC": "OILGAS", "GAIL": "OILGAS",
    "HPCL": "OILGAS", "OIL": "OILGAS", "PETRONET": "OILGAS", "IGL": "OILGAS", "MGL": "OILGAS",
    "TATAPOWER": "ENERGY", "ADANIGREEN": "ENERGY", "ADANIPOWER": "ENERGY", "JSWENERGY": "ENERGY",
    "TORNTPOWER": "ENERGY",
    "TCS": "IT", "INFY": "IT", "HCLTECH": "IT", "WIPRO": "IT", "TECHM": "IT", "LTIM": "IT",
    "PERSISTENT": "IT", "COFORGE": "IT", "MPHASIS": "IT", "TATAELXSI": "IT", "KPITTECH": "IT",
    "SUNPHARMA": "PHARMA", "CIPLA": "PHARMA", "DRREDDY": "PHARMA", "DIVISLAB": "PHARMA",
    "TORNTPHARM": "PHARMA", "LUPIN": "PHARMA", "AUROPHARMA": "PHARMA", "ZYDUSLIFE": "PHARMA",
    "BIOCON": "PHARMA", "ALKEM": "PHARMA", "GLENMARK": "PHARMA", "LAURUSLABS": "PHARMA",
    "APOLLOHOSP": "HEALTHCARE", "MAXHEALTH": "HEALTHCARE", "FORTIS": "HEALTHCARE", "SYNGENE": "HEALTHCARE",
    "ITC": "FMCG", "HINDUNILVR": "FMCG", "NESTLEIND": "FMCG", "TATACONSUM": "FMCG", "VBL": "FMCG",
    "DABUR": "FMCG", "GODREJCP": "FMCG", "MARICO": "FMCG", "COLPAL": "FMCG", "BRITANNIA": "FMCG",
    "MARUTI": "AUTO", "M&M": "AUTO", "BAJAJ-AUTO": "AUTO", "EICHERMOT": "AUTO", "HEROMOTOCO": "AUTO",
    "TVSMOTOR": "AUTO", "MOTHERSON": "AUTO", "BHARATFORG": "AUTO", "ASHOKLEY": "AUTO", "TMPV": "AUTO",
    "TATAMOTORS": "AUTO", "TIINDIA": "AUTO", "ESCORTS": "AUTO", "EXIDEIND": "AUTO",
    "TATASTEEL": "METAL", "JSWSTEEL": "METAL", "HINDALCO": "METAL", "VEDL": "METAL",
    "JINDALSTEL": "METAL", "NMDC": "METAL", "SAIL": "METAL", "NATIONALUM": "METAL", "HINDZINC": "METAL",
    "ADANIENT": "METAL",
    "DLF": "REALTY", "LODHA": "REALTY", "OBEROIRLTY": "REALTY", "GODREJPROP": "REALTY",
    "PRESTIGE": "REALTY", "PHOENIXLTD": "REALTY", "BRIGADE": "REALTY",
    "LT": "INFRA", "ULTRACEMCO": "INFRA", "GRASIM": "INFRA", "AMBUJACEM": "INFRA",
    "ADANIPORTS": "INFRA", "SIEMENS": "INFRA", "ABB": "INFRA", "CUMMINSIND": "INFRA",
    "CGPOWER": "INFRA", "POLYCAB": "INFRA", "KAYNES": "INFRA", "INDIGO": "INFRA",
    "TITAN": "CONSUMPTION", "TRENT": "CONSUMPTION", "ASIANPAINT": "CONSUMPTION", "DMART": "CONSUMPTION",
    "NAUKRI": "CONSUMPTION", "HAVELLS": "CONSUMPTION", "DIXON": "CONSUMPTION", "ETERNAL": "CONSUMPTION",
    "PIDILITIND": "MNC", "BOSCHLTD": "MNC", "HONAUT": "MNC", "3MINDIA": "MNC", "LINDEINDIA": "MNC",
    "ZEEL": "MEDIA", "SUNTV": "MEDIA", "PVRINOX": "MEDIA", "NAZARA": "MEDIA",
}


def map_industry_to_sector(symbol: str, industry: str | None = None) -> str:
    """Map an NSE equity symbol + industry string to one of the 21 ArthaPulse sectors."""
    sym = symbol.upper().replace(".NS", "").replace(".BO", "")
    if sym in SYMBOL_SECTOR_OVERRIDES:
        return SYMBOL_SECTOR_OVERRIDES[sym]
    ind = (industry or "").lower()
    if "information technology" in ind or "software" in ind:
        return "IT"
    if "bank" in ind:
        return "BANK"
    if "financial" in ind or "finance" in ind or "insurance" in ind:
        return "FINSERV"
    if "auto" in ind:
        return "AUTO"
    if "pharma" in ind:
        return "PHARMA"
    if "health" in ind:
        return "HEALTHCARE"
    if "fmcg" in ind or "consumer goods" in ind:
        return "FMCG"
    if "metal" in ind or "mining" in ind:
        return "METAL"
    if "realty" in ind or "real estate" in ind:
        return "REALTY"
    if "oil" in ind or "gas" in ind:
        return "OILGAS"
    if "power" in ind or "energy" in ind:
        return "ENERGY"
    if "media" in ind or "entertainment" in ind:
        return "MEDIA"
    if "construction" in ind or "cement" in ind or "capital goods" in ind or "infra" in ind:
        return "INFRA"
    if "consumer" in ind or "retail" in ind:
        return "CONSUMPTION"
    return "MNC"


def _load_universe_cache() -> dict[str, Any]:
    if UNIVERSE_CACHE_PATH.exists():
        try:
            return json.loads(UNIVERSE_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_universe_cache(payload: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UNIVERSE_CACHE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def fetch_nse_universes(use_live: bool = True) -> dict[str, Any]:
    """Fetch NIFTY 50, NIFTY Next 50, and F&O equity lists via nselib with 12h cache/fallback."""
    import time

    cache = _load_universe_cache()
    if cache and UNIVERSE_CACHE_PATH.exists():
        age_sec = time.time() - UNIVERSE_CACHE_PATH.stat().st_mtime
        if not use_live or age_sec < 12 * 3600:
            return cache

    n50: list[dict[str, str]] = []
    nn50: list[dict[str, str]] = []
    fno_syms: list[str] = []

    if use_live:
        try:
            import nselib.capital_market as cm

            df50 = cm.nifty50_equity_list()
            if df50 is not None and not df50.empty:
                for _, r in df50.iterrows():
                    sym = str(r.get("Symbol", "")).strip().upper()
                    ind = str(r.get("Industry", "")).strip()
                    if sym:
                        n50.append({"symbol": sym, "sector": map_industry_to_sector(sym, ind)})

            dfnn50 = cm.niftynext50_equity_list()
            if dfnn50 is not None and not dfnn50.empty:
                for _, r in dfnn50.iterrows():
                    sym = str(r.get("Symbol", "")).strip().upper()
                    ind = str(r.get("Industry", "")).strip()
                    if sym:
                        nn50.append({"symbol": sym, "sector": map_industry_to_sector(sym, ind)})

            dffno = cm.fno_equity_list()
            if dffno is not None and not dffno.empty:
                col = "symbol" if "symbol" in dffno.columns else dffno.columns[0]
                fno_syms = [
                    str(x).strip().upper()
                    for x in dffno[col].dropna().tolist()
                    if str(x).strip() and "NIFTY" not in str(x).upper() and "SENSEX" not in str(x).upper()
                ]
        except Exception as exc:
            logger.warning("nselib universe fetch failed, using cache/fallback: %s", exc)

    if not n50:
        n50 = cache.get("nifty50") or [
            {"symbol": s, "sector": map_industry_to_sector(s, i)} for s, i in FALLBACK_NIFTY50
        ]
    if not nn50:
        nn50 = cache.get("niftynext50") or [
            {"symbol": s, "sector": map_industry_to_sector(s, i)} for s, i in FALLBACK_NIFTY_NEXT50
        ]
    if not fno_syms:
        fno_syms = cache.get("fno_symbols") or sorted(
            {s["symbol"] for s in n50 + nn50} | {s for s, _ in FALLBACK_EXTRA_FNO}
        )

    out = {"nifty50": n50, "niftynext50": nn50, "fno_symbols": fno_syms}
    if use_live and (n50 or nn50):
        try:
            _save_universe_cache(out)
        except Exception:
            pass
    return out


def resolve_universe(asset_class: str, universe_name: str, use_live: bool = True) -> list[dict[str, Any]]:
    """Return list of instrument dicts for the selected (asset_class, universe_name)."""
    u_data = fetch_nse_universes(use_live=use_live)
    n50 = u_data["nifty50"]
    nn50 = u_data["niftynext50"]
    fno_set = set(u_data["fno_symbols"])

    # Normalize Yahoo special ticker swaps if needed (e.g. TATAMOTORS -> TMPV/TATAMOTORS)
    def _equity_item(sym: str, sec: str) -> dict[str, Any]:
        return {
            "symbol": sym,
            "yf_symbol": f"{sym}.NS",
            "display": sym,
            "sector": sec,
            "is_fno": sym in fno_set,
            "unit": "INR",
        }

    if asset_class == "Commodities":
        return [
            {
                "symbol": c["symbol"],
                "yf_symbol": c["symbol"],
                "display": c["display"],
                "sector": c["sector"],
                "is_fno": True,
                "unit": c["unit"],
                "proxy": c.get("proxy"),
            }
            for c in COMMODITIES_UNIVERSE
        ]

    if asset_class == "Options":
        return [
            {
                "symbol": o["symbol"].replace(".NS", "").replace("^", ""),
                "yf_symbol": o["symbol"],
                "display": o["display"],
                "sector": o["sector"],
                "is_fno": True,
                "unit": "INR",
            }
            for o in OPTIONS_UNDERLYINGS
        ]

    if asset_class == "Futures":
        idx_proxies = [
            {"symbol": "NIFTY_FUT", "yf_symbol": "^NSEI", "display": "NIFTY FUT PROXY", "sector": "BANK", "is_fno": True, "unit": "PTS"},
            {"symbol": "BANKNIFTY_FUT", "yf_symbol": "^NSEBANK", "display": "BANKNIFTY FUT PROXY", "sector": "BANK", "is_fno": True, "unit": "PTS"},
            {"symbol": "FINNIFTY_FUT", "yf_symbol": "NIFTY_FIN_SERVICE.NS", "display": "FINNIFTY FUT PROXY", "sector": "FINSERV", "is_fno": True, "unit": "PTS"},
            {"symbol": "MIDCPNIFTY_FUT", "yf_symbol": "NIFTYMIDCAP150.NS", "display": "MIDCAP FUT PROXY", "sector": "INFRA", "is_fno": True, "unit": "PTS"},
        ]
        if universe_name == "NIFTY 50":
            base = [_equity_item(x["symbol"], x["sector"]) for x in n50 if x["symbol"] in fno_set]
            return idx_proxies + base
        if universe_name == "Top F&O Liquid 150":
            seen = set()
            items = list(idx_proxies)
            for x in n50 + nn50:
                if x["symbol"] not in seen and x["symbol"] in fno_set:
                    seen.add(x["symbol"])
                    items.append(_equity_item(x["symbol"], x["sector"]))
            for sym, ind in FALLBACK_EXTRA_FNO:
                if sym not in seen and len(items) < 150:
                    seen.add(sym)
                    items.append(_equity_item(sym, map_industry_to_sector(sym, ind)))
            return items[:150]
        # Default "Index & Top F&O Futures": top 46 F&O stocks + 4 index proxies = 50
        base = [_equity_item(x["symbol"], x["sector"]) for x in n50 if x["symbol"] in fno_set][:46]
        return idx_proxies + base

    # Equity Cash (default)
    if universe_name == "NIFTY Next 50":
        return [_equity_item(x["symbol"], x["sector"]) for x in nn50[:50]]
    if universe_name == "NIFTY 100":
        seen = set()
        items = []
        for x in n50 + nn50:
            if x["symbol"] not in seen:
                seen.add(x["symbol"])
                items.append(_equity_item(x["symbol"], x["sector"]))
        return items[:100]
    if universe_name == "Top F&O Liquid 150":
        seen = set()
        items = []
        for x in n50 + nn50:
            if x["symbol"] not in seen:
                seen.add(x["symbol"])
                items.append(_equity_item(x["symbol"], x["sector"]))
        for sym in u_data["fno_symbols"]:
            if sym not in seen and len(items) < 150:
                seen.add(sym)
                items.append(_equity_item(sym, map_industry_to_sector(sym)))
        for sym, ind in FALLBACK_EXTRA_FNO:
            if sym not in seen and len(items) < 150:
                seen.add(sym)
                items.append(_equity_item(sym, map_industry_to_sector(sym, ind)))
        return items[:150]
    # Default: NIFTY 50
    return [_equity_item(x["symbol"], x["sector"]) for x in n50[:50]]
