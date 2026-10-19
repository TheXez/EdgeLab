"""Free, always-on watchers for market-moving announcements.

Two sources, both free and without keys:
  * Truth Social posts of @realDonaldTrump, via the public trumpstruth.org RSS mirror (polled every minute).
    Alerts only on posts that mention crypto, a coin, or a $TICKER.
  * New pump.fun launches, streamed live from PumpPortal. Alerts only when a coin's name or symbol contains a
    watched keyword (for example a new "Trump" or "Elon" coin).

Not covered for free: X/Twitter posts (no free continuous API exists), and anything not on those feeds.
Alerts are prompts to look, not trade signals. Rate-limited so a wave of copycat launches cannot flood you.
"""
import asyncio
import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from html import unescape

import requests

from . import config
from .db import connect, journal, now_ms

log = logging.getLogger("edgelab.watch")

TRUTH_RSS = "https://www.trumpstruth.org/feed"
PUMP_WS = "wss://pumpportal.fun/api/data"
TICKER = re.compile(r"\$[A-Za-z]{2,10}\b")
EVM_ADDRESS = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
SOL_ADDRESS = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")   # base58; pump.fun mints end in "pump"

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS watch_posts(guid TEXT PRIMARY KEY, ts INTEGER, source TEXT, url TEXT, text TEXT, matched TEXT)",
    "CREATE TABLE IF NOT EXISTS watch_launches(mint TEXT PRIMARY KEY, ts INTEGER, name TEXT, symbol TEXT, creator TEXT, matched TEXT)",
]

_alerts_sent = []   # timestamps of recent pump.fun alerts, for the hourly cap


def _ensure(con):
    for stmt in SCHEMA:
        con.execute(stmt)


def _text_of(html):
    return unescape(re.sub(r"<[^>]+>", " ", html or "")).strip()


def truth_matches(text, terms):
    """Crypto words or a $TICKER in the post. Returns the matched terms, empty if none."""
    low = text.lower()
    hits = [t for t in terms if re.search(r"\b" + re.escape(t.lower()) + r"\b", low)]
    hits += TICKER.findall(text)
    hits += EVM_ADDRESS.findall(text)
    hits += [a for a in SOL_ADDRESS.findall(text) if any(c.isdigit() for c in a) and any(c.isupper() for c in a)]   # not a long word
    return hits


def launch_matches(name, symbol, keywords):
    """Watched keywords found in a launch's name or symbol."""
    blob = f"{name} {symbol}".lower()
    return [k for k in keywords if k.lower() in blob]


def parse_truth_feed(xml_text):
    """[(guid, url, text)] from the RSS mirror."""
    root = ET.fromstring(xml_text)
    out = []
    for it in root.findall("./channel/item"):
        guid = (it.findtext("guid") or "").strip()
        if not guid:
            continue
        out.append((guid, (it.findtext("link") or "").strip(), _text_of(it.findtext("description"))))
    return out


def _alert(title, body, url=None):
    from . import notify
    try:
        return notify.send(title, body, url)
    except Exception as e:
        log.warning("watch alert not delivered: %s", e)
        return []


def _rate_ok(cap):
    now = time.time()
    _alerts_sent[:] = [t for t in _alerts_sent if now - t < 3600]
    if len(_alerts_sent) >= cap:
        return False
    _alerts_sent.append(now)
    return True


FEEDS = {   # source name -> (label, RSS url). All official, free, no key.
    "truth": ("Trump post", TRUTH_RSS),
    "fed": ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
    "sec": ("SEC", "https://www.sec.gov/news/pressreleases.rss"),
}
HEADERS = {"User-Agent": "EdgeLab/0.3.4 (personal market research)"}


def truth_loop(stop_flag):
    """Own thread, not the scheduler: a long rebuild must never delay an announcement alert."""
    while not stop_flag.is_set():
        for source in FEEDS:
            try:
                job_feed(source)
            except Exception as e:
                log.warning("%s feed check failed: %s", source, e)
        stop_flag.wait(config.load()["schedule"].get("truth_poll", 60))


def job_feed(source):
    """Check one feed on its own connection."""
    if not config.load()["watch"].get("enabled", True):
        return "disabled"
    con = connect()
    try:
        return check_feed(con, source)
    finally:
        con.close()


def check_feed(con, source, cfg=None, send=True):
    """Fetch one RSS feed, store new items, alert on crypto-related ones. First run per feed is silent."""
    cfg = cfg or config.load()
    w = cfg["watch"]
    label, url = FEEDS[source]
    _ensure(con)
    try:
        r = requests.get(url, timeout=30, headers=HEADERS)
        r.raise_for_status()
        posts = parse_truth_feed(r.content)
    except Exception as e:
        log.warning("%s feed skipped: %s", label, e)
        return {"error": str(e)}
    seen = {g for (g,) in con.execute("SELECT guid FROM watch_posts WHERE source=?", (source,))}
    first_run = not seen
    new = [p for p in posts if p[0] not in seen]
    alerted = 0
    ts = now_ms()
    for guid, link, text in reversed(new):   # oldest first
        hits = truth_matches(text, w["crypto_terms"])
        con.execute("INSERT OR IGNORE INTO watch_posts VALUES(?,?,?,?,?,?)",
                    (guid, ts, source, link, text[:2000], ",".join(hits)))
        if hits and not first_run and send and w.get("alerts", True) and _rate_ok(w.get("alerts_per_hour", 10)):
            alerted += 1
            journal(con, "watch", f"{label} mentions crypto", f"{text[:400]}\n{link}", "watch")
            _alert(f"{label}: crypto mention", text[:280], link)
    con.commit()
    return {"feed_items": len(posts), "new": len(new), "alerted": alerted, "seeded": first_run}


def check_truth(con, cfg=None, send=True):
    """Backwards-compatible name for the Truth Social feed."""
    return check_feed(con, "truth", cfg, send)


async def pump_stream(cfg, stop):
    """Live pump.fun launches; reconnects on failure. Runs inside the daemon's event loop."""
    import websockets
    w = cfg["watch"]
    if not w.get("enabled", True) or not w.get("pump_stream", False):
        return   # off by default: name matches on new coins were noise, not real sources
    keywords = w["keywords"]
    cap = w.get("alerts_per_hour", 10)
    await asyncio.to_thread(_init_tables)
    while not stop.is_set():
        try:
            async with websockets.connect(PUMP_WS, open_timeout=15, ping_interval=20) as ws:
                await ws.send(json.dumps({"method": "subscribeNewToken"}))
                log.info("pump.fun launch stream connected (keywords: %s)", ", ".join(keywords))
                while not stop.is_set():
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    except asyncio.TimeoutError:
                        continue
                    data = json.loads(msg)
                    if data.get("txType") != "create":
                        continue
                    hits = launch_matches(data.get("name", ""), data.get("symbol", ""), keywords)
                    if hits:
                        await asyncio.to_thread(_store_launch, data, hits, cap, w.get("alerts", True))
        except Exception as e:
            log.warning("pump.fun stream dropped (%s); reconnecting in 10s", e)
            try:
                await asyncio.wait_for(stop.wait(), timeout=10)
            except asyncio.TimeoutError:
                pass


def _init_tables():
    con = connect()
    try:
        _ensure(con)
        con.commit()
    finally:
        con.close()


def _store_launch(data, hits, cap, alerts_on):
    con = connect()
    try:
        _ensure(con)
        cur = con.execute("INSERT OR IGNORE INTO watch_launches VALUES(?,?,?,?,?,?)",
                          (data["mint"], now_ms(), data.get("name", ""), data.get("symbol", ""),
                           data.get("traderPublicKey", ""), ",".join(hits)))
        con.commit()
        if cur.rowcount == 0:
            return
        title_line = f"{data.get('name', '')} ({data.get('symbol', '')})"
        journal(con, "watch", f"New pump.fun coin matches {', '.join(hits)}", title_line, "watch")
        if alerts_on and _rate_ok(cap):
            _alert("New pump.fun coin: " + title_line,
                   f"Matches '{', '.join(hits)}'. Creator {data.get('traderPublicKey', '')[:8]}..., "
                   f"mint {data['mint'][:8]}... Brand-new memecoins are very risky; check before anything.")
    finally:
        con.close()
