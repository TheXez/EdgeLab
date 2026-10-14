"""Binance USDT-M perpetuals available to trade, so analysis only covers coins you can
copy on Binance. Public endpoint, no key. Hyperliquid 'kPEPE' = Binance '1000PEPEUSDT'."""
import logging

import requests

from .db import now_ms

log = logging.getLogger("edgelab.binance")
URL = "https://fapi.binance.com/fapi/v1/exchangeInfo"

SCHEMA = "CREATE TABLE IF NOT EXISTS binance_symbols(base TEXT PRIMARY KEY, symbol TEXT, updated INTEGER)"


def refresh(con):
    con.execute(SCHEMA)
    try:
        r = requests.get(URL, timeout=30)
        r.raise_for_status()
        syms = [s for s in r.json()["symbols"] if s.get("contractType") == "PERPETUAL"
                and s.get("quoteAsset") == "USDT" and s.get("status") == "TRADING"]
    except Exception as e:  # e.g. HTTP 451 where Binance futures is geo-restricted
        log.warning("Binance symbol list unavailable: %s", e)
        return {"error": f"Binance unreachable ({e}); keeping previous list"}
    ts = now_ms()
    con.execute("DELETE FROM binance_symbols")
    con.executemany("INSERT OR REPLACE INTO binance_symbols VALUES(?,?,?)",
                    [(s["baseAsset"], s["symbol"], ts) for s in syms])
    con.commit()
    return {"binance_perps": len(syms)}


def symbol_map(con):
    con.execute(SCHEMA)
    return {r[0]: r[1] for r in con.execute("SELECT base, symbol FROM binance_symbols")}


def to_binance(coin, smap):
    """Hyperliquid coin name -> Binance symbol, or None if not listed there."""
    if not smap or ":" in coin:
        return None
    for base in (coin, "1000" + coin[1:] if coin.startswith("k") and coin[1:2].isupper() else None,
                 "1000000" + coin[1:] if coin.startswith("k") else None):
        if base and base in smap:
            return smap[base]
    return None


def allowed_coins(con, cfg):
    """Set of Hyperliquid coins to analyze, or None meaning 'no filter' (list unavailable)."""
    if not cfg["markets"].get("binance_only", True):
        return None
    smap = symbol_map(con)
    if not smap:
        return None
    coins = {r[0] for r in con.execute("SELECT DISTINCT coin FROM fills")}
    return {c for c in coins if to_binance(c, smap)}
