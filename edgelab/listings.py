"""New-listing alerts: a coin appears on Binance USDT-M perpetuals or on Hyperliquid that was not there before.

Public endpoints, no keys. The first run only records what is listed now, so it never alerts on the existing
list. Binance's PENDING_TRADING status is included on purpose: a coin shows up there before it can be traded.
An alert is a prompt to look, not a trade signal.
"""
import logging

import requests

from . import config
from .db import journal, now_ms

log = logging.getLogger("edgelab.listings")
BINANCE_URL = "https://fapi.binance.com/fapi/v1/exchangeInfo"

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS listing_seen(venue TEXT, coin TEXT, first_seen INTEGER, PRIMARY KEY(venue, coin))",
    "CREATE TABLE IF NOT EXISTS listing_events(id INTEGER PRIMARY KEY, ts INTEGER, venue TEXT, coin TEXT, detail TEXT)",
]


def _binance():
    """{base asset: detail} for every USDT-M perpetual, including ones still PENDING_TRADING."""
    r = requests.get(BINANCE_URL, timeout=30)
    r.raise_for_status()
    out = {}
    for s in r.json()["symbols"]:
        if s.get("contractType") == "PERPETUAL" and s.get("quoteAsset") == "USDT":
            out[s["baseAsset"]] = f"{s['symbol']} ({s.get('status', '?')})"
    return out


def _hyperliquid(api_url):
    """{coin: detail} for every Hyperliquid perpetual (HIP-3 'dex:asset' markets excluded, as elsewhere)."""
    r = requests.post(api_url, json={"type": "meta"}, timeout=30)
    r.raise_for_status()
    return {u["name"]: "perp" for u in r.json()["universe"]
            if ":" not in u["name"] and not u.get("isDelisted")}


VENUES = {
    "binance": lambda cfg: _binance(),
    "hyperliquid": lambda cfg: _hyperliquid(cfg["api_url"]),
}


def _alert(venue, coin, detail):
    from . import notify
    title = f"New listing: {coin} on {venue.capitalize()}"
    body = f"{detail}. A new listing can move fast and thinly; check the book and your plan before anything else."
    try:
        return notify.send(title, body)
    except Exception as e:
        log.warning("listing alert not delivered: %s", e)
        return []


def job():
    """Scheduler entry point: opens its own connection so it never shares one across threads."""
    from .db import connect
    con = connect()
    try:
        return check(con)
    finally:
        con.close()


def check(con, cfg=None, send=True):
    """Compare each venue with what was seen before. Returns {venue: {'listed': n, 'new': [coins]}}."""
    cfg = cfg or config.load()
    for stmt in SCHEMA:
        con.execute(stmt)
    result = {}
    for venue, fetch in VENUES.items():
        try:
            current = fetch(cfg)
        except Exception as e:  # geo-blocks (HTTP 451) or outages: skip this venue this round
            log.warning("%s listing check skipped: %s", venue, e)
            result[venue] = {"error": str(e)}
            continue
        seen = {r[0] for r in con.execute("SELECT coin FROM listing_seen WHERE venue=?", (venue,))}
        ts = now_ms()
        if not seen:   # first run: record the current list silently
            con.executemany("INSERT OR IGNORE INTO listing_seen VALUES(?,?,?)", [(venue, c, ts) for c in current])
            con.commit()
            result[venue] = {"listed": len(current), "new": [], "seeded": True}
            continue
        new = sorted(set(current) - seen)
        for coin in new:
            detail = f"{coin}: {current[coin]} on {venue}"
            con.execute("INSERT OR IGNORE INTO listing_seen VALUES(?,?,?)", (venue, coin, ts))
            con.execute("INSERT INTO listing_events(ts, venue, coin, detail) VALUES(?,?,?,?)", (ts, venue, coin, detail))
            journal(con, "listing", f"New listing {coin} on {venue}", detail, "listing")
            log.info("new listing: %s", detail)
            if send and cfg.get("listings", {}).get("alerts", True):
                _alert(venue, coin, detail)
        con.commit()
        result[venue] = {"listed": len(current), "new": new}
    return result
