"""Data ingestion into the local database."""
import json
import logging

from .db import kv_set, now_ms

log = logging.getLogger("edgelab.ingest")
HOUR = 3_600_000
DAY = 24 * HOUR
INTERVAL_MS = {"1m": 60_000, "15m": 15 * 60_000, "1h": HOUR}


def _f(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- traders
def refresh_leaderboard(con, client, cfg):
    d = cfg["discovery"]
    rows = client.leaderboard()
    window = d["leaderboard_window"]
    cands = []
    for r in rows:
        perf = dict(r.get("windowPerformances") or [])
        w = perf.get(window) or {}
        av = _f(r.get("accountValue"))
        vlm = _f(w.get("vlm"))
        if av < d["min_account_value"] or vlm < d["min_window_volume"]:
            continue
        cands.append((r["ethAddress"].lower(), r.get("displayName"), av, _f(w.get("pnl")),
                      _f(w.get("roi")), perf))
    n = d["leaderboard_top_n"]

    def consistent(c):
        """Profitable in every window and still active this week: far better odds than
        whoever had the luckiest month."""
        perf = c[5]
        ok = all(_f((perf.get(w) or {}).get("pnl")) > 0 for w in ("week", "month", "allTime"))
        return ok and _f((perf.get("week") or {}).get("vlm")) > 0
    steady = sorted([c for c in cands if consistent(c)], key=lambda c: c[4], reverse=True)[: n * 2]
    by_pnl = sorted(cands, key=lambda c: c[3], reverse=True)[: n // 2]
    by_roi = sorted(cands, key=lambda c: c[4], reverse=True)[: n // 2]
    chosen = {c[0]: c for c in by_pnl + by_roi}
    steady_set = {c[0] for c in steady}
    chosen.update({c[0]: c for c in steady})
    ts = now_ms()
    skipped = 0
    for addr, name, av, pnl, roi, perf in chosen.values():
        vlm = _f((perf.get(window) or {}).get("vlm"))
        turnover = vlm / av if av else 0
        prio = max(roi, 0) + (10 if addr in steady_set else 0)   # consistent traders download first
        if turnover > d.get("max_turnover", 300):   # trades its account 300x a month: market maker, skip
            prio = -1
            skipped += 1
        con.execute("""INSERT INTO traders(address,display_name,source,first_seen,account_value,lb_json,priority)
                       VALUES(?,?,?,?,?,?,?)
                       ON CONFLICT(address) DO UPDATE SET display_name=excluded.display_name,
                       account_value=excluded.account_value, lb_json=excluded.lb_json,
                       priority=MAX(traders.priority, excluded.priority)""",
                    (addr, name, "leaderboard", ts, av, json.dumps(perf), prio))
        if prio < 0:
            con.execute("UPDATE traders SET priority=-1 WHERE address=?", (addr,))
    con.commit()
    return {"leaderboard_rows": len(rows), "eligible": len(cands), "tracked_from_leaderboard": len(chosen),
            "consistent": len(steady_set), "skipped_market_makers": skipped}


def promote_live_wallets(con, cfg):
    thr = cfg["discovery"]["live_wallet_notional_threshold"]
    ts = now_ms()
    cur = con.execute("""INSERT OR IGNORE INTO traders(address,source,first_seen,priority)
                         SELECT address,'live',?,0.5 FROM seen_wallets WHERE notional>=?""", (ts, thr))
    con.commit()
    return {"promoted": cur.rowcount}


def add_trader(con, address, note="manual"):
    con.execute("INSERT OR IGNORE INTO traders(address,source,first_seen,priority) VALUES(?,?,?,1)",
                (address.lower(), note, now_ms()))
    con.commit()


def _insert_fills(con, addr, fills):
    rows = []
    for f in fills:
        if f.get("coin", "").startswith("@") or "/" in f.get("coin", ""):
            continue  # spot, not perps
        rows.append((addr, int(f["tid"]), int(f.get("oid", 0)), f["coin"], _f(f["px"]), _f(f["sz"]),
                     f["side"], int(f["time"]), _f(f.get("startPosition")), f.get("dir", ""),
                     _f(f.get("closedPnl")), _f(f.get("fee")), 1 if f.get("liquidation") else 0,
                     f.get("hash")))
    con.executemany("INSERT OR IGNORE INTO fills VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def backfill_trader(con, client, cfg, addr):
    """Pull fills since the last stored fill (or backfill_days ago). Hyperliquid only
    serves each wallet's most recent 10,000 fills, so very active wallets are capped."""
    addr = addr.lower()
    lb = con.execute("SELECT last_backfill FROM traders WHERE address=?", (addr,)).fetchone()
    last = con.execute("SELECT MAX(time) m FROM fills WHERE address=?", (addr,)).fetchone()["m"]
    full = not lb or not lb[0]          # never downloaded, or queued for a full re-download
    start = now_ms() - cfg["discovery"]["backfill_days"] * DAY if (full or not last) else last
    total = 0
    for _ in range(10):  # 10 pages x 2000 = the API's 10k cap
        batch = client.user_fills_by_time(addr, start)
        if not batch:
            break
        total += _insert_fills(con, addr, batch)
        con.commit()   # release the write lock before the next page's (slow, rate-limited) request
        newest = max(int(f["time"]) for f in batch)
        oldest = min(int(f["time"]) for f in batch)
        if full and len(batch) >= 2000 and newest - oldest < 3 * DAY:
            # 2,000 fills in under 3 days: high-frequency / market maker. Their edge isn't copyable
            # and the rest of their history would cost most of the download budget. Stop here.
            con.execute("UPDATE traders SET priority=-1 WHERE address=?", (addr,))
            break
        if len(batch) < 2000 or newest <= start:
            break
        start = newest
    con.execute("UPDATE traders SET last_backfill=? WHERE address=?", (now_ms(), addr))
    con.commit()
    return total


def backfill(con, client, cfg, limit=None, addresses=None):
    if addresses:
        targets = [a.lower() for a in addresses]
        for a in targets:
            add_trader(con, a)
    else:
        limit = limit or cfg["discovery"]["backfill_per_cycle"]
        targets = [r["address"] for r in con.execute(
            "SELECT address FROM traders ORDER BY last_backfill ASC, priority DESC LIMIT ?", (limit,))]
    done, fills, errors = 0, 0, []
    for i, a in enumerate(targets):
        kv_set(con, "progress", f"{i + 1} of {len(targets)}")
        try:
            fills += backfill_trader(con, client, cfg, a)
            done += 1
        except Exception as e:  # keep going; one bad wallet shouldn't stop the cycle
            errors.append(f"{a}: {e}")
            log.warning("backfill %s failed: %s", a, e)
    return {"traders": done, "new_fills": fills, "errors": errors[:5], "touched": targets}


# ---------------------------------------------------------------- market data
def tracked_coins(con, cfg):
    coins = list(cfg["watch_coins"])
    hip3 = cfg.get("markets", {}).get("include_hip3", False)
    from .binance import allowed_coins
    allowed = allowed_coins(con, cfg)
    for r in con.execute("SELECT coin, COUNT(*) n FROM fills GROUP BY coin ORDER BY n DESC"):
        if len(coins) >= len(cfg["watch_coins"]) + cfg["max_tracked_coins"]:
            break
        if r["coin"] not in coins and (hip3 or ":" not in r["coin"]) and (allowed is None or r["coin"] in allowed):
            coins.append(r["coin"])
    return coins


def refresh_candles(con, client, coin, interval, backfill_days):
    step = INTERVAL_MS[interval]
    last = con.execute("SELECT MAX(t) m FROM candles WHERE coin=? AND interval=?", (coin, interval)).fetchone()["m"]
    end = now_ms()
    # re-fetch the last 30 candles too: the trade stream writes provisional candles ahead of the exchange's, and a
    # websocket hiccup leaves holes there that only an overlapping official fetch fills (cheap: 30 candles ~ 1 weight)
    start = (last - 30 * step) if last else end - min(backfill_days * DAY, 4999 * step)  # API serves ~5000 candles
    n = 0
    while start < end:
        chunk_end = min(end, start + 4999 * step)
        rows = client.candles(coin, interval, start, chunk_end) or []
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)",
                        [(coin, interval, int(c["t"]), _f(c["o"]), _f(c["h"]), _f(c["l"]), _f(c["c"]),
                          _f(c["v"])) for c in rows])
        n += len(rows)
        start = chunk_end + 1
    con.commit()
    return n


def refresh_funding(con, client, coin, backfill_days):
    last = con.execute("SELECT MAX(t) m FROM funding WHERE coin=?", (coin,)).fetchone()["m"]
    start = (last + 1) if last else now_ms() - backfill_days * DAY
    n = 0
    for _ in range(50):
        rows = client.funding_history(coin, start) or []
        if not rows:
            break
        con.executemany("INSERT OR REPLACE INTO funding VALUES(?,?,?,?)",
                        [(coin, int(r["time"]), _f(r["fundingRate"]), _f(r.get("premium"))) for r in rows])
        n += len(rows)
        newest = max(int(r["time"]) for r in rows)
        if len(rows) < 500 or newest < start:
            break
        start = newest + 1
    con.commit()
    return n


def refresh_market(con, client, cfg, coins=None):
    coins = coins or tracked_coins(con, cfg)
    days = cfg["discovery"]["backfill_days"]
    out = {}
    for c in coins:
        try:
            # 1m: the API serves only the latest 5000 (~3.5 days), so history accumulates from here on.
            # It prices copy_ret (what a copier earns N minutes late); ~100 weight per coin on first fetch.
            out[c] = {"1h": refresh_candles(con, client, c, "1h", days),
                      "15m": refresh_candles(con, client, c, "15m", days),
                      "1m": refresh_candles(con, client, c, "1m", days),
                      "funding": refresh_funding(con, client, c, days)}
        except Exception as e:
            out[c] = {"error": str(e)}
            log.warning("market refresh %s failed: %s", c, e)
    # keep 1m as long as trade history (backfill_days), so rebuilt trades can be relabeled
    cut = now_ms() - days * DAY
    for c in coins:
        con.execute("DELETE FROM candles WHERE coin=? AND interval='1m' AND t < ?", (c, cut))
        con.commit()
    return out


def snapshot_ctx(con, client, cfg):
    """Open interest has no historical endpoint, so we record it ourselves. OI features
    become available for trades entered after the daemon has been running a while."""
    meta, ctxs = client.meta_and_ctxs()
    keep = set(tracked_coins(con, cfg))
    ts = now_ms()
    rows = []
    for asset, ctx in zip(meta["universe"], ctxs):
        if asset["name"] in keep:
            rows.append((asset["name"], ts, _f(ctx.get("markPx")), _f(ctx.get("oraclePx")),
                         _f(ctx.get("funding")), _f(ctx.get("openInterest")), _f(ctx.get("dayNtlVlm")),
                         _f(ctx.get("premium"))))
    con.executemany("INSERT OR REPLACE INTO asset_ctx VALUES(?,?,?,?,?,?,?,?)", rows)
    con.commit()
    return {"coins": len(rows)}


# ---------------------------------------------------------------- data integrity
def continuity_breaks(fills):
    """Count fills whose startPosition doesn't follow from the previous fill in the same coin.
    fills: dicts with coin, time, tid, side, sz, start_position (floats)."""
    by_coin, breaks = {}, 0
    for f in sorted(fills, key=lambda f: (f["coin"], f["time"], f["tid"])):
        prev = by_coin.get(f["coin"])
        if prev is not None and abs(f["start_position"] - prev) > 1e-6 * max(abs(f["start_position"]), 1):
            breaks += 1
        by_coin[f["coin"]] = f["start_position"] + (f["sz"] if f["side"] == "B" else -f["sz"])
    return breaks


def _norm(f):
    return {"coin": f["coin"], "time": int(f["time"]), "tid": int(f["tid"]), "oid": int(f.get("oid", 0)),
            "side": f["side"], "sz": _f(f["sz"]), "start_position": _f(f.get("startPosition")),
            "hash": f.get("hash"), "dir": f.get("dir")}


def verify_fills(con, client, cfg, address, days=None):
    """Re-download one wallet from scratch (with and without aggregation) and compare with
    what's stored, to locate the source of position-history gaps."""
    addr = address.lower()
    start = now_ms() - (days or cfg["discovery"]["backfill_days"]) * DAY
    out = {"address": addr}
    fetched = {}
    for agg in (True, False):
        pages, seen, dup_keys = [], {}, 0
        cur = start
        for _ in range(15):
            batch = client.user_fills_by_time(addr, cur, aggregate=agg) or []
            if not batch:
                break
            times = [int(f["time"]) for f in batch]
            pages.append({"n": len(batch), "first": min(times), "last": max(times),
                          "ascending": times == sorted(times)})
            for f in batch:
                k = (int(f["tid"]), int(f.get("oid", 0)))
                if k in seen and seen[k]["time"] != int(f["time"]):
                    dup_keys += 1  # different fills sharing our primary key -> would be dropped
                seen[k] = _norm(f)
            if len(batch) < 2000 or max(times) <= cur:
                break
            cur = max(times)
        perps = [f for f in seen.values() if not (f["coin"].startswith("@") or "/" in f["coin"])]
        fetched[agg] = perps
        out[f"api_aggregate_{str(agg).lower()}"] = {
            "fills": len(perps), "continuity_breaks": continuity_breaks(perps),
            "key_collisions": dup_keys, "pages": pages[:6],
            "earliest": min((f["time"] for f in perps), default=None)}
    db = [dict(r) for r in con.execute(
        "SELECT coin,time,tid,oid,side,sz,start_position FROM fills WHERE address=? AND time>=?", (addr, start))]
    out["database"] = {"fills": len(db), "continuity_breaks": continuity_breaks(db)}
    db_tids = {(r["tid"], r["oid"]) for r in db}
    missing = [f for f in fetched[True] if (f["tid"], f["oid"]) not in db_tids]
    out["in_api_but_not_in_db"] = len(missing)
    out["sample_missing"] = missing[:5]
    a, d = out["api_aggregate_true"], out["database"]
    if a["continuity_breaks"] and a["continuity_breaks"] >= 0.8 * d["continuity_breaks"]:
        out["diagnosis"] = "Gaps are present in Hyperliquid's own response: not an EdgeLab storage bug."
    elif missing:
        out["diagnosis"] = "Fresh download has fills the database lacks: EdgeLab dropped or never fetched them."
    elif d["continuity_breaks"] == 0:
        out["diagnosis"] = "No gaps for this wallet."
    else:
        out["diagnosis"] = "Inconclusive; see the raw counts."
    return out
