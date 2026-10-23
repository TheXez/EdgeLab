"""Always-on process. Streams live trades for watched coins (recording taker flow and
discovering active wallets) and runs the scheduled jobs: context snapshots, market
refresh, discovery, backfill, rebuild/score, and pattern mining + decay checks."""
import asyncio
import json
import logging
import os
import signal
import sys
import threading
import time
from collections import defaultdict, deque
import queue

import websockets

from . import config, listings, pipeline, tracker as trk, watch
from .db import DATA_DIR, checkpoint, connect, journal, kv_set, now_ms

log = logging.getLogger("edgelab.daemon")
PID_FILE = DATA_DIR / "daemon.pid"
STOP_FILE = DATA_DIR / "stop.request"   # written by stop_background on Windows (no SIGTERM there)


class FlowBuffer:
    def __init__(self):
        self.flow = defaultdict(lambda: [0.0, 0.0, 0])   # (coin, minute) -> buy, sell, n
        self.wallets = defaultdict(lambda: [0.0, 0])      # address -> notional, n
        self.candles = {}                                 # (coin, minute) -> [o, h, l, c, v]: 1m candles built live

    def add(self, t, keep_flow=True):
        px, sz = float(t["px"]), float(t["sz"])
        ntl = px * sz
        for u in t.get("users") or []:
            self.wallets[u.lower()][0] += ntl
            self.wallets[u.lower()][1] += 1
        k = (t["coin"], int(t["time"]) // 60_000 * 60_000)
        c = self.candles.get(k)
        if c is None:
            self.candles[k] = [px, px, px, px, sz]
        else:
            c[1], c[2], c[3], c[4] = max(c[1], px), min(c[2], px), px, c[4] + sz
        if not keep_flow:
            return
        if t["side"] == "B":
            self.flow[k][0] += ntl
        else:
            self.flow[k][1] += ntl
        self.flow[k][2] += 1

    def flush(self, con):
        ts = now_ms()
        con.executemany("""INSERT INTO flow_1m VALUES(?,?,?,?,?) ON CONFLICT(coin,t) DO UPDATE SET
                           buy_ntl=buy_ntl+excluded.buy_ntl, sell_ntl=sell_ntl+excluded.sell_ntl, n=n+excluded.n""",
                        [(c, m, b, s, n) for (c, m), (b, s, n) in self.flow.items()])
        con.executemany("""INSERT INTO seen_wallets VALUES(?,?,?,?,?) ON CONFLICT(address) DO UPDATE SET
                           last_seen=excluded.last_seen, notional=notional+excluded.notional, n=n+excluded.n""",
                        [(a, ts, ts, v, n) for a, (v, n) in self.wallets.items()])
        # every streamed coin gets live 1m candles (charts move between exchange refreshes, which later replace them)
        con.executemany("""INSERT INTO candles VALUES(?,'1m',?,?,?,?,?,?) ON CONFLICT(coin,interval,t) DO UPDATE SET
                           h=MAX(h,excluded.h), l=MIN(l,excluded.l), c=excluded.c, v=v+excluded.v""",
                        [(c, m, o, h, l, cl, v) for (c, m), (o, h, l, cl, v) in self.candles.items()])
        con.commit()
        self.flow.clear()
        self.wallets.clear()
        self.candles.clear()


class MarketState:
    """Live view of every streamed coin: last price and per-minute buckets from the trade
    stream (5m/1h change, buy pressure), plus 24h change, volume, open interest and funding
    from a market snapshot every 30 s, plus known-trader activity per coin."""
    def __init__(self):
        self.lock = threading.Lock()
        self.started = time.time()
        self.px = {}                       # coin -> last trade price
        self.minutes = defaultdict(dict)   # coin -> {minute: [open, close, buy_usd, sell_usd, n]}
        self.rotation = Rotation()
        self.spikes = {}                   # coin -> [ms the volume spike began, its peak ratio so far]
        self.spike_log = deque(maxlen=200) # (ms, coin, ratio) each time a coin starts spiking
        self.ctx = {}                      # coin -> snapshot fields
        self.oi_hist = defaultdict(deque)  # coin -> (ts, oi)
        self.smart = defaultdict(deque)    # coin -> (ts_ms, address, action, usd)
        self.coins = []

    def on_trade(self, t):
        px, sz = float(t["px"]), float(t["sz"])
        m = int(t["time"]) // 60_000
        with self.lock:
            self.px[t["coin"]] = px
            b = self.minutes[t["coin"]].get(m)
            if b is None:
                b = self.minutes[t["coin"]][m] = [px, px, 0.0, 0.0, 0]
                old = [k for k in self.minutes[t["coin"]] if k < m - 65]
                for k in old:
                    del self.minutes[t["coin"]][k]
            b[1] = px
            b[2 if t["side"] == "B" else 3] += px * sz
            b[4] += 1
        self.rotation.on_trade(t, px * sz, m)

    def on_known(self, coin, ts, address, action, usd):
        with self.lock:
            d = self.smart[coin]
            d.append((ts, address, action, usd))
            while d and d[0][0] < ts - 3_600_000:
                d.popleft()

    def set_ctx(self, meta, ctxs):
        now = time.time()
        with self.lock:
            for a, c in zip(meta["universe"], ctxs):
                n = a["name"]
                mark = float(c.get("markPx") or 0)
                oi = float(c.get("openInterest") or 0) * mark
                self.ctx[n] = {"mark": mark, "prev": float(c.get("prevDayPx") or 0),
                               "funding": float(c.get("funding") or 0), "oi": oi,
                               "vol24": float(c.get("dayNtlVlm") or 0)}
                h = self.oi_hist[n]
                h.append((now, oi))
                while h and h[0][0] < now - 3900:
                    h.popleft()

    SPIKE_RATIO = 3.0       # a coin is spiking when its last minute traded this many times its usual minute
    SPIKE_MIN_USD = 20_000  # ...and at least this much, so dust coins don't flash
    SPIKE_END = 1.5         # the spike is over once both the 1m and 5m pace fall below this
    SPIKE_HISTORY = 10      # minutes of history before a coin's own median is trusted over its 24h average
    SPIKE_MAX_MIN = 15      # a spike is over after this long whatever the pace, so the map never pulses for an hour

    def flow(self, w, now_ms=None):
        """Per-coin taker flow over the last w minutes (up to 60) and the equal window before it, plus the
        volume-spike ratio: the last minute's (and last 5 minutes') traded value against the coin's own
        usual minute, the median of the previous hour (its 24h average while there is little history)."""
        now = (now_ms or time.time() * 1000) / 1000
        now_m = int(now * 1000) // 60_000
        out = []
        with self.lock:
            for c in self.coins:
                x = self.ctx.get(c, {})
                px = self.px.get(c) or x.get("mark")
                if not px:
                    continue
                buy = sell = pvol = vol1 = vol5 = 0.0
                first = opn = px5 = None
                past = []
                for k, b in self.minutes.get(c, {}).items():
                    v = b[2] + b[3]
                    if k > now_m - w:
                        buy += b[2]
                        sell += b[3]
                        if first is None or k < first:
                            first, opn = k, b[0]
                    elif k > now_m - 2 * w:
                        pvol += v
                    if k == now_m:
                        vol1 = v
                    if k > now_m - 5:
                        vol5 += v
                    elif k > now_m - 61:
                        past.append(v)
                    if k == now_m - 5:
                        px5 = b[1]
                vol = buy + sell
                base = sorted(past)[len(past) // 2] if len(past) >= self.SPIKE_HISTORY else (x.get("vol24") or 0) / 1440
                spike = round(vol1 / base, 1) if base else None
                spike5 = round(vol5 / base / 5, 1) if base else None
                sp = self.spikes.get(c)   # [since_ms, peak ratio] while the coin is spiking
                if sp is None and spike and spike >= self.SPIKE_RATIO and vol1 >= self.SPIKE_MIN_USD:
                    sp = self.spikes[c] = [int(now * 1000), spike]
                    self.spike_log.append((sp[0], c, spike))
                elif sp is not None:
                    sp[1] = max(sp[1], spike or 0)
                    if ((spike or 0) < self.SPIKE_END and (spike5 or 0) < self.SPIKE_END) or now * 1000 - sp[0] > self.SPIKE_MAX_MIN * 60_000:
                        sp = self.spikes.pop(c, None) and None
                h = self.oi_hist.get(c)
                old = next((o for ts, o in h if ts >= now - w * 60 - 20), None) if h else None
                out.append({
                    "coin": c, "px": px, "ch": round((px / opn - 1) * 100, 3) if opn else None,
                    "ch5m": round((px / px5 - 1) * 100, 2) if px5 else None,
                    "vol": vol, "buy": buy, "sell": sell, "pvol": pvol, "vol1": vol1,
                    "net_pct": round((buy - sell) / vol * 100, 1) if vol > 0 else None,
                    "spike": spike, "spike5": spike5, "spiking_since": sp and sp[0], "spike_peak": sp and sp[1],
                    "oi": x.get("oi"),
                    "oi_ch": round((h[-1][1] / old - 1) * 100, 2) if old and len(h) > 1 else None,
                    "funding_apr": round(x["funding"] * 24 * 365 * 100, 1) if "funding" in x else None})
        return out

    def snapshot(self):
        now_m = int(time.time() * 1000) // 60_000
        cut = int(time.time() * 1000) - 3_600_000
        out = []
        with self.lock:
            for c in self.coins:
                x = self.ctx.get(c, {})
                px = self.px.get(c) or x.get("mark")
                if not px:
                    continue
                mins = self.minutes.get(c, {})

                def change(back):
                    keys = [k for k in mins if k <= now_m - back]
                    if not keys or now_m - min(mins) < back:   # not enough live history yet
                        return None
                    return round((px / mins[max(keys)][1] - 1) * 100, 3)
                recent = [mins[k] for k in mins if k > now_m - 5]
                buy, sell = sum(b[2] for b in recent), sum(b[3] for b in recent)
                h = self.oi_hist.get(c)
                oi_ch = None
                if h and len(h) > 1 and h[-1][0] - h[0][0] >= 3000:
                    oi_ch = round((h[-1][1] / h[0][1] - 1) * 100, 2) if h[0][1] else None
                sm = [e for e in self.smart.get(c, ()) if e[0] >= cut]
                out.append({
                    "coin": c, "px": px,
                    "ch5m": change(5), "ch1h": change(60),
                    "ch24h": round((x["mark"] / x["prev"] - 1) * 100, 2) if x.get("prev") else None,
                    "vol24": x.get("vol24"), "oi": x.get("oi"), "oi_ch1h": oi_ch,
                    "funding_apr": round(x["funding"] * 24 * 365 * 100, 1) if "funding" in x else None,
                    "buy_share_5m": round(buy / (buy + sell) * 100, 1) if buy + sell > 0 else None,
                    "flow_5m": buy + sell, "trades_5m": sum(b[4] for b in recent),
                    "smart_buys_1h": sum(1 for e in sm if e[2] == "bought"),
                    "smart_sells_1h": sum(1 for e in sm if e[2] == "sold"),
                    "smart_recent": [{"ts": e[0], "address": e[1], "action": e[2], "usd": e[3]} for e in sm[-8:]][::-1]})
        return out


class Rotation:
    """Observed rotation between coins. Every trade on the stream names its two wallets, so a wallet seen
    selling coin A and buying coin B inside the window is trading activity moving from A to B. A sell can
    be a new short and a buy can close one, so this is rotation of activity, not only of long money.
    Per wallet, per coin, minute buckets of bought/sold notional are kept for an hour; a background thread
    recomputes the windows the dashboard is asking for, so a request only reads a ready result."""
    DUST_USD = 100            # a coin a wallet net-traded less than this in the window is ignored
    MAX_TRADES_PER_MIN = 20   # busier wallets are market makers / HFT, not rotation
    MAX_CHURN = 1.0           # skip wallets whose two-sided volume inside single coins exceeds their net moves
    KEEP_MIN = 60             # minute buckets kept per wallet; a wallet idle longer than this is dropped
    MAX_WALLETS = 200_000     # memory cap: the least recently seen wallets beyond this are dropped
    WINDOWS = {"1m": 1, "5m": 5, "15m": 15, "1h": 60}
    CADENCE = {"1m": 2, "5m": 2, "15m": 5, "1h": 10}   # seconds between recomputes of each window
    TOP_EDGES = 60
    HIST_MIN = 120

    def __init__(self):
        self.lock = threading.Lock()
        self.w = {}        # wallet -> {coin: {minute: [bought_usd, sold_usd, trades]}}; dict order = last seen
        self.results = {}  # window -> last computed view
        self.hist = {k: {} for k in self.WINDOWS}   # window -> {minute: rotated usd}
        self.wanted = {}   # window -> when the dashboard last asked for it
        self.pruned = 0.0

    def on_trade(self, t, usd, m):
        us = t.get("users") or ()
        if len(us) != 2:
            return
        with self.lock:
            for u, side in zip(us, (0, 1)):   # Hyperliquid's trade feed lists users as [buyer, seller]
                u = u.lower()
                w = self.w.pop(u, None) or {}
                self.w[u] = w
                b = w.setdefault(t["coin"], {}).setdefault(m, [0.0, 0.0, 0])
                b[side] += usd
                b[2] += 1
            while len(self.w) > self.MAX_WALLETS:
                del self.w[next(iter(self.w))]

    def prune(self, now_m=None):
        cut = (now_m or int(time.time() * 1000) // 60_000) - self.KEEP_MIN
        with self.lock:
            for u in list(self.w):
                w = self.w[u]
                for c, mins in list(w.items()):
                    for k in [k for k in mins if k <= cut]:
                        del mins[k]
                    if not mins:
                        del w[c]
                if not w:
                    del self.w[u]
        self.pruned = time.time()

    def compute(self, window, now_m=None):
        W = self.WINDOWS[window]
        now_m = now_m or int(time.time() * 1000) // 60_000
        lo = now_m - W
        edges, coins = {}, {}
        total, n_wallets, n_mm = 0.0, 0, 0
        with self.lock:   # ponytail: one walk under the lock; shard the wallet dict if on_trade ever stalls
            for w in self.w.values():
                if len(w) < 2:
                    continue
                sold, bought, churn, n = {}, {}, 0.0, 0
                for c, mins in w.items():
                    bu = se = 0.0
                    for k, b in mins.items():
                        if k > lo:
                            bu += b[0]
                            se += b[1]
                            n += b[2]
                    churn += min(bu, se)
                    if bu - se >= self.DUST_USD:
                        bought[c] = bu - se
                    elif se - bu >= self.DUST_USD:
                        sold[c] = se - bu
                if not sold or not bought:
                    continue
                ts, tb = sum(sold.values()), sum(bought.values())
                if n > self.MAX_TRADES_PER_MIN * W or churn > self.MAX_CHURN * (ts + tb):
                    n_mm += 1
                    continue
                moved = min(ts, tb)   # what left the sold coins can't exceed what went into the bought ones
                n_wallets += 1
                total += moved
                for a, sa in sold.items():
                    oa = moved * sa / ts
                    coins.setdefault(a, [0.0, 0.0])[1] += oa
                    for b, sb in bought.items():
                        e = edges.setdefault((a, b), [0.0, 0])
                        e[0] += oa * sb / tb
                        e[1] += 1
                for b, sb in bought.items():
                    coins.setdefault(b, [0.0, 0.0])[0] += moved * sb / tb
        with self.lock:
            h = self.hist[window]
            h[now_m] = total
            for k in [k for k in h if k < now_m - self.HIST_MIN]:
                del h[k]
            history = [[k * 60_000, v] for k, v in sorted(h.items())]
        top = sorted(edges.items(), key=lambda kv: -kv[1][0])[:self.TOP_EDGES]
        return {"at": time.time(), "window": window, "minutes": W, "total": total, "wallets": n_wallets, "excluded": n_mm,
                "routes": len(edges),
                "edges": [{"from": a, "to": b, "usd": v[0], "wallets": v[1]} for (a, b), v in top],
                "coins": {c: {"in": v[0], "out": v[1]} for c, v in coins.items()},
                "history": history}

    def view(self, window):
        """What the dashboard reads: the ready result, computed once on the first request for a window."""
        window = window if window in self.WINDOWS else "5m"
        self.wanted[window] = time.time()
        r = self.results.get(window)
        if r is None:
            r = self.results[window] = self.compute(window)
        return r

    def loop(self, stop, market=None):
        last = {}
        while not stop.is_set():
            try:
                now = time.time()
                for k in list(self.wanted):
                    if now - self.wanted[k] > 30:   # nobody is looking at this window any more
                        self.wanted.pop(k, None)
                    elif now - last.get(k, 0) >= self.CADENCE[k]:
                        self.results[k] = self.compute(k)
                        last[k] = time.time()
                if "5m" not in self.wanted and now - last.get("5m", 0) >= 60:   # the strip keeps a bar a minute unwatched
                    self.results["5m"] = self.compute("5m")
                    last["5m"] = time.time()
                if market is not None:
                    market.flow(5)   # spike start/end tracking runs whether or not anyone has the Graph open
                if now - self.pruned > 60:
                    self.prune()
            except Exception:
                log.exception("rotation update failed")
            stop.wait(2)


def market_loop(cfg, market, stop_flag):
    """Market snapshot every 30 s (one light request covers every coin)."""
    from .hl_client import HLClient
    client = HLClient(cfg, high_priority=True)
    while not stop_flag.is_set():
        try:
            meta, ctxs = client.post({"type": "metaAndAssetCtxs"}, retries=2)
            market.set_ctx(meta, ctxs)
        except Exception as e:
            log.warning("market snapshot failed: %s", e)
        stop_flag.wait(30)


class LiveScan:
    """Market-wide real-time scan: every trade on every streamed coin is checked against the
    traders EdgeLab knows are good. A hit queues a quick lookup of that trader's latest fills,
    which then flow through the normal alert and opportunity pipeline."""
    def __init__(self, cfg, market=None):
        self.market = market
        self.cfg = cfg["live_scan"]
        self.known = set()
        self.known_at = 0.0
        self.q = queue.Queue()
        self.last_lookup = {}
        self.minute = deque()            # timestamps of trades in the last 60s
        self.hits = deque(maxlen=200)    # recent known-trader activity
        self.coins = 0

    def refresh_known(self, con):
        if time.time() - self.known_at < 60:
            return
        k = {r[0] for r in con.execute("SELECT address FROM autowatch")}
        k |= {r[0] for r in con.execute("SELECT address FROM watchlist")}
        k |= {r[0] for r in con.execute("SELECT address FROM trader_scores WHERE tier IN ('verified','promising','candidate')")}
        self.known, self.known_at = k, time.time()

    def on_trade(self, t):
        now = time.time()
        self.minute.append(now)
        while self.minute and now - self.minute[0] > 60:
            self.minute.popleft()
        users = [u.lower() for u in (t.get("users") or [])]
        for i, u in enumerate(users):
            if u in self.known:
                hit = {"ts": int(t["time"]), "address": u, "coin": t["coin"],
                       "action": "bought" if i == 0 else "sold", "notional": float(t["px"]) * float(t["sz"])}
                self.hits.append(hit)
                if self.market:
                    self.market.on_known(hit["coin"], hit["ts"], u, hit["action"], hit["notional"])
                if now - self.last_lookup.get(u, 0) >= self.cfg["per_trader_cooldown_s"]:
                    self.last_lookup[u] = now
                    self.q.put((now, u))

    def stats(self):
        cutoff = (time.time() - 600) * 1000
        recent = [h for h in self.hits if h["ts"] >= cutoff]
        # collapse to one line per trader+coin+direction, most recent first
        seen, lines = set(), []
        for h in reversed(recent):
            key = (h["address"], h["coin"], h["action"])
            if key not in seen:
                seen.add(key)
                lines.append(h)
        return {"coins": self.coins, "trades_per_min": len(self.minute), "known_traders": len(self.known),
                "active_known_10m": len({h["address"] for h in recent}), "recent": lines[:12]}


def lookup_loop(cfg, live, tracker, stop_flag):
    """Fetch a known trader's last couple of minutes of fills right after the scan spots them."""
    from .hl_client import HLClient
    client = HLClient(cfg, high_priority=True)
    delay = cfg["live_scan"]["lookup_delay_s"]
    while not stop_flag.is_set():
        try:
            t0, u = live.q.get(timeout=1)
        except queue.Empty:
            continue
        wait = t0 + delay - time.time()   # give the exchange a moment to publish the fill
        if wait > 0:
            stop_flag.wait(wait)
        try:
            fills = client.user_fills_by_time(u, int((time.time() - 150) * 1000))
            tracker.add(u, [f for f in fills or [] if int(f["time"]) >= (t0 - 120) * 1000])
        except Exception as e:
            log.warning("lookup %s failed: %s", u, e)


_CLAIMED = set()
_CLAIM_LOCK = threading.Lock()
_FRESH = {"addrs": [], "fills": 0, "last": time.time()}   # shared by all history workers


def _take_fresh(force=False):
    """Hand the accumulated batch to exactly one worker for scoring."""
    with _CLAIM_LOCK:
        f = _FRESH
        if f["addrs"] and (force or len(f["addrs"]) >= 25 or time.time() - f["last"] > 900):
            batch, fills = f["addrs"], f["fills"]
            f["addrs"], f["fills"], f["last"] = [], 0, time.time()
            return batch, fills
    return None, 0


def history_loop(cfg, stop_flag):
    """Download trader histories continuously with whatever budget live work leaves free.
    Every 25 newly downloaded traders are scored right away (no waiting for the hourly pass)."""
    from . import ingest
    from .db import event as _ev
    from .hl_client import HLClient
    client = HLClient(cfg)
    con = connect()
    while not stop_flag.is_set():
        total = con.execute("SELECT COUNT(*) FROM traders WHERE priority>=0").fetchone()[0]
        done = con.execute("SELECT COUNT(*) FROM traders WHERE last_backfill>0 AND priority>=0").fetchone()[0]
        try:
            kv_set(con, "history", {"done": done, "total": total})
        except Exception:
            pass
        # next: never-downloaded first (best leaderboard ROI first), then refresh anything >3h old
        rows = con.execute("""SELECT address FROM traders WHERE (last_backfill=0 OR last_backfill<?) AND priority>=0
                              ORDER BY last_backfill ASC, priority DESC LIMIT 20""",
                           (now_ms() - 3 * 3_600_000,)).fetchall()
        r = None
        with _CLAIM_LOCK:   # several workers may run (GoldRush): never take the same trader
            for row in rows:
                if row[0] not in _CLAIMED:
                    _CLAIMED.add(row[0])
                    r = row
                    break
        if r is None:
            with _CLAIM_LOCK:
                busy = bool(_CLAIMED)
            if not busy:   # queue empty and no download in flight: score the stragglers now
                batch, _ = _take_fresh(force=True)
                if batch:
                    pipeline.job_rebuild_incremental(batch)
                    _ev(con, "system", f"All {total} trader histories downloaded and scored.")
            stop_flag.wait(5 if busy else 60)
            continue
        try:
            n = ingest.backfill_trader(con, client, cfg, r[0])
            if n or not done:
                with _CLAIM_LOCK:
                    _FRESH["addrs"].append(r[0])
                    _FRESH["fills"] += n
        except Exception as e:
            log.warning("history %s failed: %s", r[0], e)
            try:
                con.execute("UPDATE traders SET last_backfill=? WHERE address=?", (now_ms(), r[0]))
                con.commit()
            except Exception:
                pass
        finally:
            with _CLAIM_LOCK:
                _CLAIMED.discard(r[0])
        batch, bfills = _take_fresh()
        if batch:
            res = pipeline.job_rebuild_incremental(batch)
            v = (res.get("scores") or {}).get("tiers", {}).get("verified", 0) if isinstance(res, dict) else 0
            _ev(con, "system", f"Downloaded {len(batch)} more traders ({bfills:,} fills) and re-scored: "
                               f"{v} verified so far. History: {done} of {total} traders.")
    con.close()


def stream_coins(cfg):
    """Every Hyperliquid perp that is also a Binance USDT-M perpetual (else the watch list).
    Runs on a worker thread, so it opens its own database connection (SQLite connections
    can't cross threads)."""
    from . import binance
    from .hl_client import HLClient
    if not cfg["live_scan"]["enabled"]:
        return list(cfg["watch_coins"])
    try:
        meta, _ = HLClient(cfg).post({"type": "metaAndAssetCtxs"}, retries=2)
        names = [a["name"] for a in meta["universe"] if not a.get("isDelisted")]
    except Exception as e:
        log.warning("couldn't load market list: %s", e)
        return list(cfg["watch_coins"])
    c2 = connect()
    try:
        smap = binance.symbol_map(c2)
    finally:
        c2.close()
    coins = [c for c in names if binance.to_binance(c, smap)] if smap else names
    ordered = [c for c in cfg["watch_coins"] if c in coins] + [c for c in coins if c not in cfg["watch_coins"]]
    return ordered[: cfg["live_scan"]["max_coins"]]


MAX_LIVE_USERS = 10  # Hyperliquid caps distinct users on user-specific websocket subscriptions


async def stream(cfg, buf, tracker, live, stop):
    backoff = 2
    con = connect()
    try:
        await _stream(cfg, buf, tracker, live, stop, con, backoff)
    finally:
        con.close()


async def _stream(cfg, buf, tracker, live, stop, con, backoff):
    while not stop.is_set():
        try:
            coins = await run_blocking(lambda: stream_coins(cfg), stop)  # never blocks shutdown
            if stop.is_set() or not isinstance(coins, list):
                break
            from .ingest import tracked_coins
            flow_coins = set(tracked_coins(con, cfg))
            async with websockets.connect(cfg["ws_url"], ping_interval=None, max_size=2**24) as ws:
                for coin in coins:
                    await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}))
                live.coins = len(coins)
                if live.market:
                    live.market.coins = coins
                live_users = set()
                log.info("live stream connected: %d coins", len(coins))
                if not getattr(live, "announced", False):
                    from .db import event as _ev
                    _ev(con, "system", f"Scanning every trade on {len(coins)} Binance-listed coins in real time.")
                    live.announced = True
                backoff = 2
                last_ping = last_sync = 0.0
                while not stop.is_set():
                    if time.time() - last_ping > 30:
                        await ws.send(json.dumps({"method": "ping"}))
                        last_ping = time.time()
                    live.refresh_known(con)
                    if time.time() - last_sync > 10:   # follow/unfollow takes effect within 10s
                        cap = 1000 if cfg.get("goldrush") else MAX_LIVE_USERS   # GoldRush: no per-IP cap
                        want = set(trk.watched(con)[:cap])
                        for u in want - live_users:
                            await ws.send(json.dumps({"method": "subscribe",
                                                      "subscription": {"type": "userFills", "user": u}}))
                        for u in live_users - want:
                            await ws.send(json.dumps({"method": "unsubscribe",
                                                      "subscription": {"type": "userFills", "user": u}}))
                        live_users = want
                        last_sync = time.time()
                    try:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                    except asyncio.TimeoutError:
                        continue
                    ch = msg.get("channel")
                    if ch == "trades":
                        for t in msg.get("data", []):
                            buf.add(t, keep_flow=t["coin"] in flow_coins)
                            live.on_trade(t)
                            if live.market:
                                live.market.on_trade(t)
                    elif ch == "userFills":
                        d = msg.get("data") or {}
                        if not d.get("isSnapshot"):   # the snapshot is history, not a new trade
                            tracker.add(d.get("user", ""), d.get("fills") or [])
        except Exception as e:
            log.warning("stream error: %s (reconnect in %ss)", str(e).split("?")[0][:200], backoff)   # no URL query (keys)
            try:   # wait for the backoff, but wake immediately if asked to stop
                await asyncio.wait_for(stop.wait(), timeout=backoff)
            except asyncio.TimeoutError:
                pass
            backoff = min(backoff * 2, 120)


async def run_blocking(fn, stop, tick=None):
    """Run a job in a daemon thread so a slow network call can never block shutdown.
    tick() runs every ~20s meanwhile (flushes live data, heartbeat)."""
    box = {}
    th = threading.Thread(target=lambda: box.setdefault("r", fn()), daemon=True)
    th.start()
    last = time.time()
    while th.is_alive() and not stop.is_set():
        await asyncio.sleep(0.5)
        if tick and time.time() - last >= 5:
            tick()
            last = time.time()
    return box.get("r", "interrupted by shutdown")


async def scheduler(cfg, buf, tracker, live, stop):
    sched = cfg["schedule"]
    jobs = {
        "ctx_snapshot": pipeline.job_snapshot,
        "market_refresh": pipeline.job_market,
        "discovery": pipeline.job_discover,
        "rebuild": pipeline.job_rebuild,
        "mine": pipeline.job_mine,
        "wal_checkpoint": checkpoint,
        "listings": listings.job,
    }
    last = {k: 0.0 for k in jobs}
    con = connect()
    journal(con, "run", "daemon started", {"pid": os.getpid(), "watch": cfg["watch_coins"]}, "daemon")
    try:
        from .opportunities import rescore_open
        log.info("rescored %s open signals", rescore_open(con, cfg))
    except Exception:
        log.exception("rescore failed")
    def tick():
        # each step on its own: a busy database ("database is locked") skips one beat, never kills EdgeLab
        for step in (lambda: buf.flush(con),
                     lambda: kv_set(con, "live", live.stats()),
                     lambda: live.market and kv_set(con, "markets", {"at": time.time(), "coins": live.market.snapshot()}),
                     lambda: kv_set(con, "daemon_heartbeat", {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": os.getpid()})):
            try:
                step()
            except Exception as e:
                log.warning("housekeeping step skipped: %s", e)
                try:
                    con.rollback()
                except Exception:
                    pass

    while not stop.is_set():
        tick()
        for name, fn in jobs.items():
            if stop.is_set():
                break
            if time.time() - last[name] >= sched[name]:
                last[name] = time.time()
                log.info("running %s", name)
                res = await run_blocking(fn, stop, tick)
                log.info("%s -> %s", name, str(res)[:300])
        try:
            await asyncio.wait_for(stop.wait(), timeout=5)   # alerts go out within ~15s of a fill
        except asyncio.TimeoutError:
            pass
    buf.flush(con)
    journal(con, "run", "daemon stopped", "", "daemon")
    con.close()


def positions_loop(cfg, stop_flag):
    """Watch followed + auto-selected traders' positions on its own thread and request budget,
    so long jobs (backfill, scoring) never delay an opportunity alert."""
    from .hl_client import HLClient
    client = HLClient(cfg, high_priority=True)
    con = connect()
    while not stop_flag.is_set():
        t0 = time.time()
        try:
            trk.poll_positions(con, client, trk.watched(con))
        except Exception:
            log.exception("position check failed")
        stop_flag.wait(max(1.0, cfg["schedule"].get("positions", 30) - (time.time() - t0)))
    con.close()


def alerts_loop(tracker, stop_flag):
    """Turn followed and spotted traders' fills into alerts every 5 s, on its own thread: scoring makes network
    calls (order book, Binance) that must never stall the live trade stream."""
    con = connect()
    while not stop_flag.is_set():
        try:
            tracker.flush(con)
        except Exception:
            log.exception("alert flush failed")
            try:
                con.rollback()
            except Exception:
                pass
        stop_flag.wait(5)
    con.close()


def volume_loop(stop_flag):
    """Volume-setup scan on its own thread, checked every 30 s (the job itself acts once per closed 15m candle),
    so long scheduler jobs (market refresh, rebuild, the daily search) never hold signals back."""
    stop_flag.wait(20)
    while not stop_flag.is_set():
        try:
            pipeline.job_volume_scan()
        except Exception:
            log.exception("volume scan failed")
        stop_flag.wait(30)


CONTROL = {}   # loop + stop event of the running engine, for the tray to reach
MARKET = None  # the live MarketState, for the dashboard's Graph view (same process; it has its own lock)


async def main():
    cfg = config.load()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    CONTROL.update(loop=loop, stop=stop)
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:  # Windows
                signal.signal(sig, lambda *_: stop.set())
    async def watch_stop_file():
        while not stop.is_set():
            if STOP_FILE.exists():
                STOP_FILE.unlink(missing_ok=True)
                log.info("stop requested by stop_background")
                stop.set()
            await asyncio.sleep(2)

    buf = FlowBuffer()
    tracker = trk.TradeTracker()
    try:
        from .dashboard import serve_in_thread
        serve_in_thread(cfg.get("dashboard_port", 8765))
    except OSError as e:
        log.warning("dashboard not started: %s", e)
    stop_flag = threading.Event()
    global MARKET
    market = MARKET = MarketState()
    live = LiveScan(cfg, market)
    threading.Thread(target=market_loop, args=(cfg, market, stop_flag), daemon=True).start()
    threading.Thread(target=market.rotation.loop, args=(stop_flag, market), daemon=True).start()
    threading.Thread(target=positions_loop, args=(cfg, stop_flag), daemon=True).start()
    threading.Thread(target=volume_loop, args=(stop_flag,), daemon=True).start()
    threading.Thread(target=alerts_loop, args=(tracker, stop_flag), daemon=True).start()
    from . import binance
    threading.Thread(target=binance.loop, args=(stop_flag,), daemon=True).start()
    threading.Thread(target=watch.truth_loop, args=(stop_flag,), daemon=True).start()
    threading.Thread(target=lookup_loop, args=(cfg, live, tracker, stop_flag), daemon=True).start()
    workers = cfg["data_provider"]["history_workers_with_goldrush"] if cfg["goldrush"] else 1
    for _ in range(workers):
        threading.Thread(target=history_loop, args=(cfg, stop_flag), daemon=True).start()
    try:
        await asyncio.gather(stream(cfg, buf, tracker, live, stop), scheduler(cfg, buf, tracker, live, stop),
                             watch_stop_file(), watch.pump_stream(cfg, stop))
    finally:
        stop_flag.set()


def run():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(sys.stderr),
                                  logging.FileHandler(DATA_DIR / "daemon.log")], force=True)
    stopping = {"flag": False, "restart": False}

    def engine():
        """The engine, with crash recovery. Restart requests rerun it in place."""
        while True:
            try:
                asyncio.run(main())
                if stopping["restart"] and not stopping["flag"]:
                    stopping["restart"] = False
                    log.info("restarting on request")
                    continue
                break                                  # clean stop
            except KeyboardInterrupt:
                break
            except Exception:
                log.exception("EdgeLab crashed; restarting in 10 seconds")   # traceback lands in daemon.log
                try:
                    from .db import event as _ev
                    c = connect()
                    _ev(c, "system", "EdgeLab hit an error and restarted itself. Details are in data/daemon.log.")
                    c.close()
                except Exception:
                    pass
                if stopping["flag"]:
                    break
                time.sleep(10)

    def request_stop(restart=False):
        stopping["flag"] = not restart
        stopping["restart"] = restart
        loop, stop = CONTROL.get("loop"), CONTROL.get("stop")
        if loop and stop:
            loop.call_soon_threadsafe(stop.set)

    use_tray = config.load().get("tray", True)
    from . import tray
    try:
        if use_tray and tray.available():
            # tray owns the main thread (Windows needs it); the engine runs beside it
            t = threading.Thread(target=engine, name="engine", daemon=True)
            t.start()
            tray.run(lambda: request_stop(), lambda: request_stop(restart=True), engine_alive=t.is_alive)
            t.join(timeout=20)
        else:
            def _term(*_):
                stopping["flag"] = True
                raise KeyboardInterrupt
            try:
                signal.signal(signal.SIGTERM, _term)
            except Exception:
                pass
            engine()
    finally:
        try:
            # fold the WAL into edgelab.db on the way out (a long wait is fine here: nothing else is writing)
            log.info("final checkpoint: %s", checkpoint(timeout=600))
        except Exception as e:
            log.warning("final checkpoint failed: %s", e)
        PID_FILE.unlink(missing_ok=True)


def is_running():
    if not PID_FILE.exists():
        return None
    pid = int(PID_FILE.read_text())
    try:
        if sys.platform == "win32":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return None
            ctypes.windll.kernel32.CloseHandle(h)
        else:
            os.kill(pid, 0)
        return pid
    except OSError:
        return None


if __name__ == "__main__":
    run()


def start_background():
    """Start the daemon as a detached background process. Returns its pid."""
    import subprocess
    from . import config as _cfg
    pid = is_running()
    if pid:
        return pid
    kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL,
          "cwd": str(_cfg.ROOT)}
    if sys.platform == "win32":
        kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000  # detached, new group, no window
    else:
        kw["start_new_session"] = True
    cmd = [sys.executable, "daemon"] if _cfg.FROZEN else [sys.executable, "-m", "edgelab.daemon"]
    return subprocess.Popen(cmd, **kw).pid


def stop_background(timeout=15):
    import signal as _s
    pid = is_running()
    if not pid:
        return None
    if sys.platform == "win32":
        # os.kill(SIGTERM) on Windows is a hard kill: no clean shutdown, no final checkpoint
        STOP_FILE.write_text("stop")
    else:
        os.kill(pid, _s.SIGTERM)
    for _ in range(int(timeout * 2)):
        time.sleep(0.5)
        if not is_running():
            PID_FILE.unlink(missing_ok=True)
            return pid
    return -pid
