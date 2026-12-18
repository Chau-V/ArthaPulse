"""Automated institutional data feeds with rolling JSON cache and graceful fallback.

Zero manual CSV uploads. Uses documented public endpoints and installed packages:
- fpi.nsdl.co.in (FPI cash equity + derivative flows, USD/INR)
- nselib (Participant-wise F&O OI, Bhavcopy with Delivery %, Bulk/Block Deals, F&O Ban, India VIX)
- api.bseindia.com (Corporate actions for corporate-action awareness)
- Standard requests.Session for public JSON where permitted without bypassing bot challenges
"""

from __future__ import annotations

import json
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from .cache_utils import atomic_read_json, atomic_write_json
from .config import INSTITUTIONAL_CACHE_PATH

_INST_REFRESH_LOCK = threading.Lock()

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

STD_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def _today_ist() -> date:
    return datetime.now(IST).date()


def _recent_trading_dates(n_days: int = 12) -> list[date]:
    """Return trailing weekday dates in IST (most recent first)."""
    out: list[date] = []
    cur = _today_ist()
    while len(out) < n_days:
        if cur.weekday() < 5:
            out.append(cur)
        cur -= timedelta(days=1)
    return out


def _parse_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s.lower() in ("nan", "none", "-", "--", "na"):
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1]
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        x = float(m.group(0))
        return -x if neg else x
    except ValueError:
        return None


def _load_cache() -> dict[str, Any]:
    if INSTITUTIONAL_CACHE_PATH.exists():
        try:
            return atomic_read_json(INSTITUTIONAL_CACHE_PATH)
        except Exception:
            pass
    return {
        "fii_dii_history": [],
        "nsdl_fpi_latest": {},
        "participant_oi_history": [],
        "delivery_by_symbol": {},
        "delivery_date": None,
        "bulk_block_deals": [],
        "fno_ban_list": [],
        "corporate_actions": [],
        "india_vix": None,
        "updated_at": None,
    }


def _save_cache(cache: dict[str, Any]) -> None:
    atomic_write_json(INSTITUTIONAL_CACHE_PATH, cache, indent=2)


def fetch_nsdl_fpi(timeout: int = 10) -> dict[str, Any] | None:
    """Fetch daily FPI equity & derivatives summary from fpi.nsdl.co.in."""
    url = "https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx"
    try:
        resp = requests.get(url, headers=STD_HEADERS, timeout=timeout)
        if resp.status_code != 200:
            return None
        tables = pd.read_html(StringIO(resp.text), flavor="lxml")
        if not tables:
            return None

        result: dict[str, Any] = {"source": "fpi.nsdl.co.in"}
        t0 = tables[0]
        for _, row in t0.iterrows():
            vals = [str(x).strip() for x in row.values]
            if len(vals) >= 8 and vals[1].lower() == "equity":
                if "stock exchange" in vals[2].lower():
                    result["date"] = vals[0]
                    result["eq_exchange_buy_cr"] = _parse_float(vals[3])
                    result["eq_exchange_sell_cr"] = _parse_float(vals[4])
                    result["eq_exchange_net_cr"] = _parse_float(vals[5])
                    result["usdinr"] = _parse_float(vals[7])
                elif "sub-total" in vals[2].lower():
                    result["date"] = result.get("date") or vals[0]
                    result["eq_total_buy_cr"] = _parse_float(vals[3])
                    result["eq_total_sell_cr"] = _parse_float(vals[4])
                    result["eq_total_net_cr"] = _parse_float(vals[5])

        if len(tables) > 1:
            t1 = tables[1]
            deriv: dict[str, Any] = {}
            for _, row in t1.iterrows():
                vals = [str(x).strip() for x in row.values]
                if len(vals) >= 8 and vals[1] in (
                    "Index Futures",
                    "Index Options",
                    "Stock Futures",
                    "Stock Options",
                    "Commodity Futures",
                ):
                    buy_cr = _parse_float(vals[3]) or 0.0
                    sell_cr = _parse_float(vals[5]) or 0.0
                    deriv[vals[1]] = {
                        "buy_cr": round(buy_cr, 2),
                        "sell_cr": round(sell_cr, 2),
                        "net_cr": round(buy_cr - sell_cr, 2),
                        "oi_contracts": _parse_float(vals[6]),
                        "oi_cr": _parse_float(vals[7]),
                    }
            result["derivatives"] = deriv
        return result if result.get("date") else None
    except Exception as exc:
        logger.debug("NSDL FPI fetch failed: %s", exc)
        return None


def fetch_nse_fiidii_standard(timeout: int = 8) -> dict[str, Any] | None:
    """Attempt standard requests.Session on NSE fiidiiTradeReact without bot-bypass tricks."""
    try:
        sess = requests.Session()
        sess.headers.update(
            {
                **STD_HEADERS,
                "Referer": "https://www.nseindia.com/reports/fii-dii",
                "Accept": "application/json,text/plain,*/*",
            }
        )
        home = sess.get("https://www.nseindia.com", timeout=timeout)
        if home.status_code != 200:
            return None
        r = sess.get("https://www.nseindia.com/api/fiidiiTradeReact", timeout=timeout)
        if r.status_code != 200:
            return None
        payload = r.json()
        if not isinstance(payload, list) or not payload:
            return None
        rec: dict[str, Any] = {"source": "NSE Provisional"}
        for item in payload:
            cat = str(item.get("category", "")).upper()
            rec["date"] = item.get("date") or rec.get("date")
            buy_v = _parse_float(item.get("buyValue"))
            sell_v = _parse_float(item.get("sellValue"))
            net_v = _parse_float(item.get("netValue"))
            if "FII" in cat or "FPI" in cat:
                rec["fii_buy_cr"] = buy_v
                rec["fii_sell_cr"] = sell_v
                rec["fii_net_cr"] = net_v
            elif "DII" in cat:
                rec["dii_buy_cr"] = buy_v
                rec["dii_sell_cr"] = sell_v
                rec["dii_net_cr"] = net_v
        return rec if rec.get("date") and rec.get("fii_net_cr") is not None else None
    except Exception as exc:
        logger.debug("Standard NSE FII/DII fetch unavailable: %s", exc)
        return None


def _norm_date_str(d_str: str) -> str:
    """Normalize dates like '10-Dec-2026' or '2026-12-10' to ISO YYYY-MM-DD."""
    s = str(d_str).strip()
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d", "%d-%m-%Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return s


def _fetch_participant_oi_history(existing: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fetch trailing participant-wise F&O OI using nselib and merge into history."""
    by_date = {r["date"]: r for r in existing if r.get("date")}
    try:
        import nselib.derivatives as dv
    except Exception:
        return sorted(by_date.values(), key=lambda x: x["date"])[-30:]

    candidates = _recent_trading_dates(12)
    fetched = 0
    for dt in candidates:
        iso = dt.isoformat()
        if iso in by_date and len(by_date) >= 5:
            continue
        try:
            df = dv.participant_wise_open_interest(dt.strftime("%d-%m-%Y"))
            if df is None or df.empty:
                continue
            df.columns = [str(c).strip() for c in df.columns]
            parsed: dict[str, Any] = {"date": iso}
            for _, row in df.iterrows():
                ctype = str(row.get("Client Type", "")).strip().upper()
                if ctype not in ("CLIENT", "DII", "FII", "PRO"):
                    continue
                fil = float(row.get("Future Index Long", 0) or 0)
                fis = float(row.get("Future Index Short", 0) or 0)
                tot_fi = fil + fis
                long_pct = round(100.0 * fil / tot_fi, 2) if tot_fi > 0 else 50.0
                parsed[ctype.lower()] = {
                    "fut_idx_long": int(fil),
                    "fut_idx_short": int(fis),
                    "fut_idx_net": int(fil - fis),
                    "fut_idx_long_pct": long_pct,
                    "fut_stk_net": int(
                        float(row.get("Future Stock Long", 0) or 0)
                        - float(row.get("Future Stock Short", 0) or 0)
                    ),
                    "opt_idx_call_net": int(
                        float(row.get("Option Index Call Long", 0) or 0)
                        - float(row.get("Option Index Call Short", 0) or 0)
                    ),
                    "opt_idx_put_net": int(
                        float(row.get("Option Index Put Long", 0) or 0)
                        - float(row.get("Option Index Put Short", 0) or 0)
                    ),
                }
            if "fii" in parsed:
                by_date[iso] = parsed
                fetched += 1
                if fetched >= 6 and len(by_date) >= 6:
                    break
        except Exception:
            continue

    return sorted(by_date.values(), key=lambda x: x["date"])[-30:]


def _fetch_delivery_snapshot(existing_map: dict[str, Any], existing_date: str | None) -> tuple[dict[str, Any], str | None]:
    """Fetch latest & prior bhavcopy with delivery % via nselib."""
    try:
        import nselib.capital_market as cm
    except Exception:
        return existing_map, existing_date

    latest_df = None
    latest_iso = None
    prev_df = None

    for dt in _recent_trading_dates(8):
        try:
            df = cm.bhav_copy_with_delivery(dt.strftime("%d-%m-%Y"))
            if df is not None and not df.empty and "DELIV_PER" in df.columns:
                if latest_df is None:
                    latest_df = df
                    latest_iso = dt.isoformat()
                else:
                    prev_df = df
                    break
        except Exception:
            continue

    if latest_df is None:
        return existing_map, existing_date

    prev_deliv: dict[str, float] = {}
    if prev_df is not None:
        eq_prev = prev_df[prev_df["SERIES"].astype(str).str.strip().isin(["EQ", "BE", "BZ"])]
        for _, r in eq_prev.iterrows():
            sym = str(r["SYMBOL"]).strip().upper()
            dp = _parse_float(r.get("DELIV_PER"))
            if dp is not None:
                prev_deliv[sym] = dp

    out: dict[str, Any] = {}
    eq_cur = latest_df[latest_df["SERIES"].astype(str).str.strip().isin(["EQ", "BE", "BZ"])]
    for _, r in eq_cur.iterrows():
        sym = str(r["SYMBOL"]).strip().upper()
        dp = _parse_float(r.get("DELIV_PER"))
        turnover_lacs = _parse_float(r.get("TURNOVER_LACS"))
        qty = _parse_float(r.get("TTL_TRD_QNTY"))
        deliv_qty = _parse_float(r.get("DELIV_QTY"))
        prev_dp = prev_deliv.get(sym)
        if dp is not None:
            out[sym] = {
                "delivery_pct": round(dp, 2),
                "delivery_delta": round(dp - prev_dp, 2) if prev_dp is not None else 0.0,
                "delivery_qty": int(deliv_qty or 0),
                "traded_qty": int(qty or 0),
                "turnover_cr": round((turnover_lacs or 0.0) / 100.0, 2),
                "series": str(r.get("SERIES", "EQ")).strip(),
            }
    return out, latest_iso


def _fetch_deals_and_ban() -> tuple[list[dict[str, Any]], list[str]]:
    """Fetch recent bulk/block deals and F&O ban list via nselib."""
    deals: list[dict[str, Any]] = []
    ban_list: list[str] = []
    try:
        import nselib.capital_market as cm
        import nselib.derivatives as dv

        for kind, fn in (("BULK", cm.bulk_deal_data), ("BLOCK", cm.block_deals_data)):
            try:
                df = fn(period="1W")
                if df is not None and not df.empty:
                    for _, r in df.tail(150).iterrows():
                        sym = str(r.get("Symbol", "")).strip().upper()
                        qty = _parse_float(r.get("QuantityTraded")) or 0.0
                        px = _parse_float(r.get("TradePrice/Wght.Avg.Price")) or 0.0
                        side = str(r.get("Buy/Sell", "")).strip().upper()
                        val_cr = round((qty * px) / 1e7, 2)
                        if sym and val_cr >= 1.0:
                            deals.append(
                                {
                                    "kind": kind,
                                    "date": str(r.get("Date", "")).strip(),
                                    "symbol": sym,
                                    "client": str(r.get("ClientName", "")).strip(),
                                    "side": "BUY" if side.startswith("B") else "SELL",
                                    "qty": int(qty),
                                    "price": round(px, 2),
                                    "value_cr": val_cr,
                                }
                            )
            except Exception:
                pass

        for dt in _recent_trading_dates(5):
            try:
                bdf = dv.fno_security_in_ban_period(dt.strftime("%d-%m-%Y"))
                if bdf is not None and not bdf.empty:
                    col = [c for c in bdf.columns if "symbol" in c.lower() or "security" in c.lower()]
                    target_col = col[0] if col else bdf.columns[-1]
                    ban_list = [str(x).strip().upper() for x in bdf[target_col].dropna().tolist()]
                    break
            except Exception:
                continue
    except Exception as exc:
        logger.debug("Deals/ban fetch failed: %s", exc)

    return deals[-200:], ban_list


def _fetch_bse_corp_actions(timeout: int = 8) -> list[dict[str, Any]]:
    """Fetch upcoming BSE corporate actions (bonus/split/dividend) from api.bseindia.com."""
    try:
        url = "https://api.bseindia.com/BseIndiaAPI/api/DefaultData/w?Type=FII"
        r = requests.get(
            url,
            headers={**STD_HEADERS, "Referer": "https://www.bseindia.com/"},
            timeout=timeout,
        )
        if r.status_code != 200:
            return []
        data = r.json()
        if not isinstance(data, list):
            return []
        out = []
        for item in data[:40]:
            out.append(
                {
                    "symbol": str(item.get("short_name", "")).strip().upper(),
                    "ex_date": str(item.get("Ex_date", "")).strip(),
                    "purpose": str(item.get("Purpose", "")).strip(),
                }
            )
        return out
    except Exception:
        return []


def _fetch_india_vix() -> dict[str, Any] | None:
    """Fetch latest India VIX via nselib with yfinance fallback."""
    try:
        import nselib.capital_market as cm

        df = cm.india_vix_data(period="1M")
        if df is not None and not df.empty:
            last = df.iloc[-1]
            val = _parse_float(last.get("CLOSE_INDEX_VAL"))
            chg = _parse_float(last.get("VIX_PTS_CHG")) or 0.0
            if val is not None:
                return {
                    "value": round(val, 2),
                    "change": round(chg, 2),
                    "date": str(last.get("TIMESTAMP", "")).strip(),
                    "source": "NSE India VIX",
                }
    except Exception:
        pass

    try:
        import yfinance as yf

        df = yf.download("^INDIAVIX", period="1mo", interval="1d", progress=False, auto_adjust=True)
        if df is not None and not df.empty:
            closes = df["Close"].iloc[:, 0] if isinstance(df.columns, pd.MultiIndex) else df["Close"]
            closes = closes.dropna()
            if len(closes) >= 1:
                cur = float(closes.iloc[-1])
                prev = float(closes.iloc[-2]) if len(closes) >= 2 else cur
                return {
                    "value": round(cur, 2),
                    "change": round(cur - prev, 2),
                    "date": closes.index[-1].strftime("%Y-%m-%d"),
                    "source": "yfinance ^INDIAVIX",
                }
    except Exception:
        pass
    return None


def _compute_flow_summary(cache: dict[str, Any]) -> dict[str, Any]:
    """Compute institutional streaks, DII absorption %, and F&O positioning flags."""
    hist = sorted(cache.get("fii_dii_history", []), key=lambda x: x["date"])
    nsdl = cache.get("nsdl_fpi_latest") or {}
    oi_hist = sorted(cache.get("participant_oi_history", []), key=lambda x: x["date"])

    latest_cash = hist[-1] if hist else {}
    fii_net = latest_cash.get("fii_net_cr")
    if fii_net is None:
        fii_net = nsdl.get("eq_exchange_net_cr") or nsdl.get("eq_total_net_cr")
    dii_net = latest_cash.get("dii_net_cr")

    # Streaks & multi-session absorption over available rolling history
    fii_streak = 0
    fii_streak_dir = "NEUTRAL"
    if hist:
        last_sign = 1 if (hist[-1].get("fii_net_cr") or 0) >= 0 else -1
        fii_streak_dir = "BUYING" if last_sign > 0 else "SELLING"
        for r in reversed(hist):
            val = r.get("fii_net_cr")
            if val is None:
                break
            if (1 if val >= 0 else -1) == last_sign:
                fii_streak += 1
            else:
                break

    win20 = hist[-20:]
    fii_20d = sum((r.get("fii_net_cr") or 0.0) for r in win20)
    dii_20d = sum((r.get("dii_net_cr") or 0.0) for r in win20)
    if fii_net is not None and dii_net is not None and fii_net < 0:
        same_day_abs = round(min(200.0, max(0.0, 100.0 * dii_net / abs(fii_net))), 1)
    elif fii_20d < 0 and dii_20d > 0:
        same_day_abs = round(min(200.0, 100.0 * dii_20d / abs(fii_20d)), 1)
    elif fii_net is not None and fii_net >= 0 and (dii_net or 0) >= 0:
        same_day_abs = 100.0
    else:
        same_day_abs = None

    # Participant OI summary
    latest_oi = oi_hist[-1] if oi_hist else {}
    prev_oi = oi_hist[-2] if len(oi_hist) >= 2 else {}
    fii_oi = latest_oi.get("fii", {})
    prev_fii_oi = prev_oi.get("fii", {})
    client_oi = latest_oi.get("client", {})

    fii_long_pct = fii_oi.get("fut_idx_long_pct")
    prev_long_pct = prev_fii_oi.get("fut_idx_long_pct")
    long_pct_dod = (
        round(fii_long_pct - prev_long_pct, 2)
        if fii_long_pct is not None and prev_long_pct is not None
        else None
    )

    oi_flag = "NEUTRAL"
    if fii_long_pct is not None:
        if fii_long_pct <= 20.0:
            oi_flag = "EXTREME SHORT"
        elif fii_long_pct >= 70.0:
            oi_flag = "CROWDED LONG"
        elif fii_long_pct < 40.0:
            oi_flag = "NET SHORT"
        else:
            oi_flag = "NET LONG"

    # Aggregate symbol deals
    deals_by_sym: dict[str, dict[str, Any]] = {}
    for d in cache.get("bulk_block_deals", []):
        sym = d["symbol"]
        entry = deals_by_sym.setdefault(
            sym, {"buy_cr": 0.0, "sell_cr": 0.0, "net_cr": 0.0, "count": 0, "top_clients": []}
        )
        if d["side"] == "BUY":
            entry["buy_cr"] = round(entry["buy_cr"] + d["value_cr"], 2)
        else:
            entry["sell_cr"] = round(entry["sell_cr"] + d["value_cr"], 2)
        entry["net_cr"] = round(entry["buy_cr"] - entry["sell_cr"], 2)
        entry["count"] += 1
        if len(entry["top_clients"]) < 3 and d["client"] not in entry["top_clients"]:
            entry["top_clients"].append(f"{d['side']}: {d['client'][:28]}")

    return {
        "cash_date": latest_cash.get("date") or _norm_date_str(nsdl.get("date", "")),
        "fii_net_cr": round(fii_net, 2) if fii_net is not None else None,
        "dii_net_cr": round(dii_net, 2) if dii_net is not None else None,
        "dii_absorption_pct": same_day_abs,
        "fii_streak_days": fii_streak,
        "fii_streak_dir": fii_streak_dir,
        "fii_20d_net_cr": round(fii_20d, 2) if win20 else None,
        "dii_20d_net_cr": round(dii_20d, 2) if win20 else None,
        "usdinr": nsdl.get("usdinr"),
        "nsdl_fpi": nsdl,
        "oi_date": latest_oi.get("date"),
        "fii_idx_fut_long_pct": fii_long_pct,
        "fii_idx_fut_dod_pp": long_pct_dod,
        "fii_idx_fut_net": fii_oi.get("fut_idx_net"),
        "fii_idx_call_net": fii_oi.get("opt_idx_call_net"),
        "fii_idx_put_net": fii_oi.get("opt_idx_put_net"),
        "fii_stk_fut_net": fii_oi.get("fut_stk_net"),
        "client_idx_fut_long_pct": client_oi.get("fut_idx_long_pct"),
        "oi_flag": oi_flag,
        "oi_history": oi_hist[-10:],
        "deals_by_symbol": deals_by_sym,
        "recent_deals": cache.get("bulk_block_deals", [])[-15:][::-1],
        "fno_ban_list": cache.get("fno_ban_list", []),
        "corporate_actions": cache.get("corporate_actions", []),
        "delivery_by_symbol": cache.get("delivery_by_symbol", {}),
        "delivery_date": cache.get("delivery_date"),
        "india_vix": cache.get("india_vix"),
        "updated_at": cache.get("updated_at"),
    }


def _is_cache_fresh(cache: dict[str, Any], ttl_sec: float = 900.0) -> bool:
    if not cache.get("updated_at"):
        return False
    try:
        age_sec = (datetime.now(IST) - datetime.fromisoformat(cache["updated_at"])).total_seconds()
        return age_sec < ttl_sec
    except Exception:
        return False


def _safe_future_result(fut: Any, label: str, default: Any, timeout: float = 22.0) -> Any:
    try:
        return fut.result(timeout=timeout)
    except Exception as exc:
        logger.debug("Institutional source '%s' fallback (%s)", label, exc)
        return default


def get_institutional_context(refresh: bool = True, force: bool = False) -> dict[str, Any]:
    """Fetch live institutional feeds concurrently with rolling atomic cache and single-flight guard."""
    cache = _load_cache()
    if cache.get("updated_at") and (not refresh or (not force and _is_cache_fresh(cache))):
        return _compute_flow_summary(cache)

    with _INST_REFRESH_LOCK:
        cache = _load_cache()
        if cache.get("updated_at") and (not refresh or (not force and _is_cache_fresh(cache))):
            return _compute_flow_summary(cache)

        oi_hist_seed = list(cache.get("participant_oi_history", []))
        deliv_seed = dict(cache.get("delivery_by_symbol", {}))
        deliv_date_seed = cache.get("delivery_date")

        with ThreadPoolExecutor(max_workers=6, thread_name_prefix="inst-feed") as pool:
            f_nsdl = pool.submit(fetch_nsdl_fpi)
            f_nse_cash = pool.submit(fetch_nse_fiidii_standard)
            f_oi = pool.submit(_fetch_participant_oi_history, oi_hist_seed)
            f_deliv = pool.submit(_fetch_delivery_snapshot, deliv_seed, deliv_date_seed)
            f_deals = pool.submit(_fetch_deals_and_ban)
            f_corp = pool.submit(_fetch_bse_corp_actions)
            f_vix = pool.submit(_fetch_india_vix)

            nsdl = _safe_future_result(f_nsdl, "nsdl_fpi", None)
            nse_cash = _safe_future_result(f_nse_cash, "nse_fiidii", None)
            oi_hist = _safe_future_result(f_oi, "participant_oi", oi_hist_seed)
            deliv_map, deliv_date = _safe_future_result(
                f_deliv, "delivery_snapshot", (deliv_seed, deliv_date_seed)
            )
            deals, ban_list = _safe_future_result(f_deals, "deals_and_ban", ([], None))
            corp = _safe_future_result(f_corp, "bse_corp", [])
            vix = _safe_future_result(f_vix, "india_vix", None)

        if nsdl:
            cache["nsdl_fpi_latest"] = nsdl

        hist_by_date = {r["date"]: r for r in cache.get("fii_dii_history", []) if r.get("date")}
        if nse_cash and nse_cash.get("date"):
            iso = _norm_date_str(nse_cash["date"])
            hist_by_date[iso] = {
                "date": iso,
                "fii_buy_cr": nse_cash.get("fii_buy_cr"),
                "fii_sell_cr": nse_cash.get("fii_sell_cr"),
                "fii_net_cr": nse_cash.get("fii_net_cr"),
                "dii_buy_cr": nse_cash.get("dii_buy_cr"),
                "dii_sell_cr": nse_cash.get("dii_sell_cr"),
                "dii_net_cr": nse_cash.get("dii_net_cr"),
                "source": "NSE Provisional",
            }
        elif nsdl and nsdl.get("date"):
            iso = _norm_date_str(nsdl["date"])
            if iso not in hist_by_date:
                hist_by_date[iso] = {
                    "date": iso,
                    "fii_buy_cr": nsdl.get("eq_exchange_buy_cr"),
                    "fii_sell_cr": nsdl.get("eq_exchange_sell_cr"),
                    "fii_net_cr": nsdl.get("eq_exchange_net_cr"),
                    "dii_buy_cr": None,
                    "dii_sell_cr": None,
                    "dii_net_cr": None,
                    "source": "NSDL FPI",
                }
        cache["fii_dii_history"] = sorted(hist_by_date.values(), key=lambda x: x["date"])[-60:]
        cache["participant_oi_history"] = oi_hist
        if deliv_map:
            cache["delivery_by_symbol"] = deliv_map
            cache["delivery_date"] = deliv_date
        if deals:
            cache["bulk_block_deals"] = deals
        if ban_list is not None:
            cache["fno_ban_list"] = ban_list
        if corp:
            cache["corporate_actions"] = corp
        if vix:
            cache["india_vix"] = vix

        cache["updated_at"] = datetime.now(IST).isoformat(timespec="seconds")
        try:
            _save_cache(cache)
        except Exception as exc:
            logger.debug("Could not write institutional cache: %s", exc)

        return _compute_flow_summary(cache)
