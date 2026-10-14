"""Real-time tracking of followed traders: turns their fills into plain-language trade
alerts, and keeps a current snapshot of their open positions."""
import json
import logging
import sqlite3
import threading
import time
from collections import defaultdict, deque

from . import binance
from .db import event, now_ms

log = logging.getLogger("edgelab.tracker")


def short(addr, label=None):
    return label or f"{addr[:6]}…{addr[-4:]}"


def _px(p):
    return f"{p:,.2f}" if p >= 100 else (f"{p:,.4f}" if p >= 1 else f"{p:.6g}")


def describe_fills(fills):
    """fills: one trader, one coin, in order. Returns (action, side, size, vwap, pnl, start, end)."""
    start = float(fills[0]["startPosition"])
    end = start
    notional = qty = pnl = 0.0
    for f in fills:
        sz = float(f["sz"])
        end += sz if f["side"] == "B" else -sz
        notional += sz * float(f["px"])
        qty += sz
        pnl += float(f.get("closedPnl") or 0)
    vwap = notional / qty if qty else 0.0
    tol = 1e-9 + 1e-6 * max(abs(start), abs(end))
    if abs(start) < tol:
        action, side = "opened", "LONG" if end > 0 else "SHORT"
    elif abs(end) < tol:
        action, side = "closed", "LONG" if start > 0 else "SHORT"
    elif (start > 0) != (end > 0):
        action, side = "flipped to", "LONG" if end > 0 else "SHORT"
    elif abs(end) > abs(start):
        action, side = "added to", "LONG" if end > 0 else "SHORT"
    else:
        action, side = "reduced", "LONG" if end > 0 else "SHORT"
    return action, side, qty, vwap, pnl, start, end


class TradeTracker:
    """Buffers live userFills and emits one alert per trader+coin per burst (so an order that
    fills in 40 pieces shows up as one line, not 40)."""
    def __init__(self):
        self.buf = defaultdict(list)     # (user, coin) -> fills
        self.first_seen = {}
        self.lock = threading.Lock()
        self.seen = set()                # fill ids already handled (live stream and fetch can overlap)
        self.seen_order = deque()

    def add(self, user, fills):
        with self.lock:
            for f in fills:
                if f.get("coin", "").startswith("@") or ":" in f.get("coin", ""):
                    continue
                fid = (user.lower(), f.get("tid"), f.get("oid"))
                if fid in self.seen:
                    continue
                self.seen.add(fid)
                self.seen_order.append(fid)
                if len(self.seen_order) > 100_000:
                    self.seen.discard(self.seen_order.popleft())
                k = (user.lower(), f["coin"])
                self.buf[k].append(f)
                self.first_seen.setdefault(k, time.time())

    def flush(self, con, min_age=8.0):
        with self.lock:
            ready = [k for k, t0 in self.first_seen.items() if time.time() - t0 >= min_age]
            batches = [(k, self.buf.pop(k)) for k in ready]
            for k in ready:
                self.first_seen.pop(k, None)
        if not batches:
            return 0
        followed = set(watched(con))
        from .names import label as _name
        labels = {}
        smap = binance.symbol_map(con)
        n = 0
        for k, fills in batches:
            fills = sorted(fills, key=lambda f: (f["time"], f.get("tid", 0)))
            user, coin = k
            action, side, qty, vwap, pnl, start, end = describe_fills(fills)
            sym = binance.to_binance(coin, smap)
            ntl = qty * vwap
            text = f"{labels.setdefault(user, _name(con, user))} {action} {side} {coin}: ${ntl:,.0f} at {_px(vwap)}"
            if action in ("closed", "reduced") and abs(pnl) > 0:
                text += f", realized {'+' if pnl >= 0 else '−'}${abs(pnl):,.0f}"
            if user not in followed:   # spotted by the market-wide scan: score it, no feed line
                _opportunity(con, user, coin, action, side, vwap, ntl)
                n += 1
                continue
            event(con, "trade", text, user, coin, {
                "action": action, "side": side, "size": qty, "price": vwap, "notional": ntl,
                "realized_pnl": pnl, "position_before": start, "position_after": end,
                "binance_symbol": sym, "fill_time": fills[-1]["time"]})
            _opportunity(con, user, coin, action, side, vwap, ntl)
            n += 1
        return n


def poll_positions(con, client, addresses):
    """Snapshot open positions for followed traders (clearinghouseState). All API calls happen
    before the first write: a rate-limited request must never hold the database write lock."""
    ts = now_ms()
    states = {}
    for a in addresses:
        try:
            states[a] = client.clearinghouse_state(a)
        except Exception as e:
            log.warning("positions %s: %s", a, e)
    for attempt in range(3):
        try:
            _write_positions(con, states, ts)
            return {"polled": len(addresses)}
        except sqlite3.OperationalError as e:
            con.rollback()
            if "locked" not in str(e) or attempt == 2:
                raise
            log.warning("positions write waited on the database (%s), retrying", e)
            time.sleep(5)


def _write_positions(con, states, ts):
    from .names import label as _name
    for a, st in states.items():
        prev = {r[0]: (r[1], r[2]) for r in con.execute("SELECT coin, szi, mark_px FROM positions WHERE address=?", (a,))}
        before = {c: v[0] for c, v in prev.items()}
        first_poll = con.execute("SELECT 1 FROM account_state WHERE address=?", (a,)).fetchone() is None
        after = {}
        for ap in st.get("assetPositions", []):
            p = ap.get("position", {})
            if float(p.get("szi") or 0) != 0:
                after[p["coin"]] = (float(p["szi"]), float(p.get("entryPx") or 0))
        if not first_poll:  # fallback alerts, for wallets beyond the live-stream limit or missed fills
            recent = {r[0] for r in con.execute(
                "SELECT coin FROM events WHERE kind='trade' AND address=? AND ts>?", (a, ts - 180_000))}
            for coin in set(before) | set(after):
                if coin in recent or ":" in coin:
                    continue
                b, (n, epx) = before.get(coin, 0.0), after.get(coin, (0.0, 0.0))
                if abs(n - b) <= 0.01 * max(abs(b), abs(n)):
                    continue
                fake = [{"side": "B" if n > b else "A", "sz": abs(n - b), "startPosition": b,
                         "px": epx or 0, "closedPnl": 0, "time": ts}]
                action, side, *_ = describe_fills(fake)
                event(con, "trade", f"{_name(con, a)} {action} {side} {coin} "
                      f"(seen in position check, now {abs(n):,.4g} {coin})", a, coin,
                      {"action": action, "side": side, "position_before": b, "position_after": n,
                       "source": "poll"})
                price = epx if action in ("opened", "flipped to") else (prev.get(coin, (0, None))[1] or epx)
                _opportunity(con, a, coin, action, side, price, abs(n - b) * (price or 0))
        con.execute("DELETE FROM positions WHERE address=?", (a,))
        for ap in st.get("assetPositions", []):
            p = ap.get("position", {})
            szi = float(p.get("szi") or 0)
            if szi == 0:
                continue
            val = float(p.get("positionValue") or 0)
            lev = (p.get("leverage") or {}).get("value")
            con.execute("INSERT OR REPLACE INTO positions VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (a, p["coin"], szi, float(p.get("entryPx") or 0), val / abs(szi) if szi else None,
                         val, float(p.get("unrealizedPnl") or 0), float(lev) if lev else None,
                         float(p["liquidationPx"]) if p.get("liquidationPx") else None, ts))
        av = float((st.get("marginSummary") or {}).get("accountValue") or 0)
        con.execute("INSERT OR REPLACE INTO account_state VALUES(?,?,?)", (a, av, ts))
    con.commit()


def watch(con, address, label=None):
    a = address.lower().strip()
    if not (a.startswith("0x") and len(a) == 42):
        raise ValueError("Enter a full Hyperliquid wallet address (0x followed by 40 characters).")
    con.execute("INSERT OR REPLACE INTO watchlist VALUES(?,?,?)", (a, label, now_ms()))
    if label:
        con.execute("INSERT OR REPLACE INTO nicknames VALUES(?,?,?)", (a, label, now_ms()))
    con.execute("INSERT OR IGNORE INTO traders(address,source,first_seen,priority) VALUES(?,?,?,2)",
                (a, "watchlist", now_ms()))
    con.commit()
    event(con, "system", f"Started following {short(a, label)}. Trade alerts will appear here.", a)
    return {"following": a}


def unwatch(con, address):
    a = address.lower().strip()
    con.execute("DELETE FROM watchlist WHERE address=?", (a,))
    con.execute("DELETE FROM positions WHERE address=?", (a,))
    con.commit()
    event(con, "system", f"Stopped following {short(a)}.", a)
    return {"unfollowed": a}


def watched(con):
    """Hand-followed traders first (they get the instant live-stream slots), then the traders
    EdgeLab picked automatically, best-ranked first."""
    manual = [r[0] for r in con.execute("SELECT address FROM watchlist ORDER BY added")]
    auto = [r[0] for r in con.execute("SELECT address FROM autowatch ORDER BY rank")]
    return manual + [a for a in auto if a not in set(manual)]


def _opportunity(con, user, coin, action, side, price, notional):
    try:
        from . import opportunities
        opportunities.on_trade(con, user, coin, action, side, price, notional)
    except Exception:
        log.exception("opportunity evaluation failed")
