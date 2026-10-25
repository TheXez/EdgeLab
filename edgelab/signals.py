"""One signal feed. Every source (backtested volume setups, copies of top traders) lands in the opportunities
table; this module adds the live evidence around each one, ranks them, and grades the evidence itself.

Evidence ("confluence") is live-only data that has no long history to backtest: open interest, money rotating
between coins, top traders' positions, funding, the order book, Hyperliquid vs Binance price, and taker flow.
Each item says +1 (agrees with the trade), -1 (against) or 0 (neutral or unknown). It is stored with every
signal when it fires, so grades() can show, on real outcomes, whether agreeing evidence actually helped.
"""
import json
import logging
import time

import numpy as np

from . import config
from .db import cached, kv_get, now_ms

log = logging.getLogger("edgelab.signals")
NAMES = {"oi": "Open interest", "rotation": "Money rotation", "traders": "Top traders", "funding": "Funding",
         "book": "Order book", "binance": "Hyperliquid vs Binance", "flow": "Taker flow"}


def _market(con, coin):
    m = kv_get(con, "markets") or {}
    if not m.get("at") or time.time() - m["at"] > 120:
        return None
    return next((c for c in m.get("coins", []) if c["coin"] == coin), None)


def _book(coin):
    """Bid and ask USD resting within 1% of the mid on Hyperliquid."""
    from .hl_client import HLClient
    b = HLClient(config.load(), high_priority=True).post({"type": "l2Book", "coin": coin}, retries=1)
    bids, asks = b["levels"]
    mid = (float(bids[0]["px"]) + float(asks[0]["px"])) / 2
    bid = sum(float(x["px"]) * float(x["sz"]) for x in bids if float(x["px"]) >= mid * 0.99)
    ask = sum(float(x["px"]) * float(x["sz"]) for x in asks if float(x["px"]) <= mid * 1.01)
    return bid, ask


def _binance_mark(con, coin):
    from . import binance
    sym = binance.to_binance(coin, binance.symbol_map(con))
    if not sym:
        return None
    r = binance._get("/fapi/v1/premiumIndex", symbol=sym)
    return float(r["markPrice"]) / (1000 if sym.startswith("1000000") else 1)


def confluence(con, coin, side, skip=()):
    """Live evidence for or against `side` on `coin` right now."""
    s = 1 if side == "LONG" else -1
    F = []

    def add(k, v, text):
        if k not in skip:
            F.append({"k": k, "v": int(v), "text": text})
    x = _market(con, coin)
    if x:
        oi, ch = x.get("oi_ch1h"), x.get("ch1h")
        if oi is not None and ch is not None and oi >= 0.5:
            add("oi", s if ch > 0 else -s, f"Open interest {oi:+.1f}% in 1h with price {ch:+.2f}%: new {'longs' if ch > 0 else 'shorts'} opening")
        elif oi is not None and oi <= -0.5:
            add("oi", 0, f"Open interest {oi:+.1f}% in 1h: positions closing")
        else:
            add("oi", 0, "Open interest about flat in the last hour" if oi is not None else "Open interest: not enough live history yet")
        f = x.get("funding_apr")
        if f is not None:
            crowd = 1 if f > 30 else -1 if f < -10 else 0          # +1: longs crowded, -1: shorts crowded
            add("funding", -crowd * s, f"Funding {f:+.0f}% a year: " + ("longs crowded" if crowd > 0 else "shorts crowded" if crowd < 0 else "nobody crowded"))
        bs = x.get("buy_share_5m")
        if bs is not None:
            add("flow", s if bs > 60 else -s if bs < 40 else 0, f"Taker buys {bs:.0f}% of the last 5 minutes' volume")
    try:
        from . import daemon
        if daemon.MARKET is not None:
            r = daemon.MARKET.rotation.view("1h")["coins"].get(coin)
            if r and r["in"] + r["out"] >= 10_000:
                share = (r["in"] - r["out"]) / (r["in"] + r["out"])
                add("rotation", s if share > 0.2 else -s if share < -0.2 else 0,
                    f"Wallets rotated ${r['in']:,.0f} in and ${r['out']:,.0f} out of {coin} in the last hour")
            else:
                add("rotation", 0, f"Little wallet rotation in or out of {coin} in the last hour")
    except Exception as e:
        log.debug("rotation %s: %s", coin, e)
    rows = con.execute("""SELECT p.szi FROM positions p JOIN trader_scores t USING(address)
                          WHERE p.coin=? AND t.tier IN ('verified','promising')""", (coin,)).fetchall()
    lo, sh = sum(1 for r in rows if r[0] > 0), sum(1 for r in rows if r[0] < 0)
    if x:
        lo, sh = lo + (x.get("smart_buys_1h") or 0), sh + (x.get("smart_sells_1h") or 0)
    if lo or sh:
        add("traders", s if lo > sh else -s if sh > lo else 0, f"Top traders: {lo} long or buying, {sh} short or selling")
    if x:   # network checks only for coins on the live stream (keeps tests and dead coins off the network)
        try:
            bid, ask = _book(coin)
            ratio = bid / ask if ask else 9
            add("book", s if ratio > 1.5 else -s if ratio < 1 / 1.5 else 0, f"Order book within 1%: ${bid:,.0f} bids vs ${ask:,.0f} asks")
        except Exception as e:
            log.debug("book %s: %s", coin, e)
        try:
            bn = _binance_mark(con, coin)
            if bn and x.get("px"):
                gap = (x["px"] / bn - 1) * 100
                if abs(gap) < 20:
                    add("binance", s if gap > 0.15 else -s if gap < -0.15 else 0, f"Hyperliquid {gap:+.2f}% vs Binance")
        except Exception as e:
            log.debug("binance mark %s: %s", coin, e)
    return {"net": sum(f["v"] for f in F), "agree": sum(1 for f in F if f["v"] > 0),
            "against": sum(1 for f in F if f["v"] < 0), "factors": F}


def _st(r):
    r = np.array(r, float)
    return {"n": len(r), "avg_pct": round(float(r.mean()), 3) if len(r) else None,
            "won": round(float((r > 0).mean()), 3) if len(r) else None}


def grades(con):
    """Does each kind of evidence help? Closed signals (every live setup match, and closed trader copies) split by
    what each item said when they fired; plus results by how many items agreed overall."""
    from .opportunities import copy_pct
    out = []
    for r in con.execute("SELECT ret_pct, factors FROM volume_signals WHERE status='closed' AND factors IS NOT NULL"):
        out.append((r[0], json.loads(r[1])))
    for r in con.execute("SELECT * FROM opportunities WHERE status='closed' AND exit_px IS NOT NULL AND address NOT LIKE 'pattern:%'"):
        f = json.loads(r["details"] or "{}").get("factors")
        if f:
            out.append((copy_pct(r), f))
    by, net = {}, {"against or none": [], "1 more agrees": [], "2+ more agree": []}
    for ret, fx in out:
        if ret is None:
            continue
        for f in fx.get("factors", []):
            by.setdefault((f["k"], f["v"]), []).append(ret)
        n = fx.get("net", 0)
        net["against or none" if n <= 0 else "1 more agrees" if n == 1 else "2+ more agree"].append(ret)
    kr = {True: [], False: []}   # Kronos: recorded on copy alerts only, not part of any score
    for r in con.execute("SELECT * FROM opportunities WHERE status='closed' AND exit_px IS NOT NULL AND address NOT LIKE 'pattern:%' "
                         "AND details LIKE '%\"kronos\"%'"):
        k = json.loads(r["details"] or "{}").get("kronos")
        if k and copy_pct(r) is not None:
            kr[bool(k["agree"])].append(copy_pct(r))
    return {"closed": len(out),
            "factors": [{"k": k, "name": NAMES[k], "agree": _st(by.get((k, 1), [])), "against": _st(by.get((k, -1), [])),
                         "neutral": _st(by.get((k, 0), []))} for k in NAMES]
                       + [{"k": "kronos", "name": "Kronos 4h forecast (copies, recorded only)", "agree": _st(kr[True]),
                           "against": _st(kr[False]), "neutral": _st([])}],
            "by_net": [{"bucket": k, **_st(v)} for k, v in net.items()]}


def feed(con, cfg=None):
    """Every open signal, best first, with the plan (entry, stop, target, leverage, expiry), its record and evidence."""
    from . import volume
    from .opportunities import plan_leverage, track_record
    cfg = cfg or config.load()
    top = cfg.get("signals", {}).get("top_score", 80)
    kb = {r["name"]: (r["status"], json.loads(r["stats_json"])) for r in con.execute("SELECT name, status, stats_json FROM volume_patterns")}
    items, marks, seen = [], {}, set()
    taken = {r[0] for r in con.execute("SELECT opp_id FROM paper_trades WHERE status='open'")}
    for r in con.execute("""SELECT * FROM (SELECT * FROM opportunities WHERE status='open' AND address LIKE 'pattern:%' ORDER BY score DESC, ts DESC LIMIT 60)
                            UNION ALL SELECT * FROM (SELECT * FROM opportunities WHERE status='open' AND address NOT LIKE 'pattern:%' ORDER BY score DESC, ts DESC LIMIT 60)
                            ORDER BY score DESC, ts DESC"""):
        if (r["address"], r["coin"], r["side"]) in seen:
            continue   # older duplicates of one position (before 0.4.6 a second fill batch made a second card)
        seen.add((r["address"], r["coin"], r["side"]))
        d = json.loads(r["details"] or "{}")
        plan = d.get("plan") or {}
        setup = r["address"].startswith("pattern:")
        entry = d.get("alert_px") or plan.get("entry_now") or r["entry_px"]
        stop_pct = plan.get("stop_pct_from_now")
        if setup and d.get("el"):   # EdgeLab's forward-tested signals (el_signals.py): live record, else the research one
            from .el_signals import RESEARCH
            lv = volume.live_record(con, d["pattern"])
            rec = ({"won": lv.get("win_rate"), "avg_pct": lv.get("mean_pct"), "n": lv["n"], "basis": "live signals"} if lv.get("n", 0) >= 10
                   else RESEARCH.get(d["pattern"], {}))
            name, expires = d["pattern"].replace("_", " ") + (" (testing)" if d.get("setup_status") == "testing" else ""), d.get("exit_ts")
        elif setup:
            st, S = kb.get(d.get("pattern"), (None, {}))
            lv, h = S.get("live", {}), S.get("history", {}).get("all", {})
            rec = ({"won": lv.get("win_rate"), "avg_pct": lv.get("mean_pct"), "n": lv["n"], "basis": "live signals"} if lv.get("n", 0) >= 10
                   else {"won": h.get("win_rate"), "avg_pct": h.get("mean_pct"), "n": h.get("n"), "basis": "backtest"})
            name, expires = d.get("pattern", "").replace("_", " "), d.get("exit_ts")
        else:
            rec = {"won": plan.get("win_rate"), "avg_pct": plan.get("avg_pct"), "n": plan.get("sample"), "basis": "the trader's own history"}
            from .names import label
            name = "copy " + label(con, r["address"])
            hh = d.get("median_hold_h") or plan.get("hold_h")
            expires = r["ts"] + int(hh * 3_600_000) if hh else None
        if r["coin"] not in marks:
            marks[r["coin"]] = volume.last_price(con, r["coin"])
        mk, sgn = marks[r["coin"]], (1 if r["side"] == "LONG" else -1)
        items.append({"id": r["id"], "ts": r["ts"], "coin": r["coin"], "side": r["side"], "kind": "setup" if setup else "copy",
                      "name": name, "score": r["score"], "top": r["score"] >= top, "pushed": bool(r["pushed"]),
                      "entry": entry, "stop": plan.get("stop_px"), "target": plan.get("target_px"), "stop_pct": stop_pct,
                      "target_pct": plan.get("target_pct_from_now"), "lev": plan_leverage(stop_pct / 100) if stop_pct else None,
                      "expires": expires, "record": rec, "factors": d.get("factors"), "regime": d.get("regime"),
                      "late": d.get("late"), "binance": d.get("binance_symbol"), "mark": mk, "taken": r["id"] in taken, "kronos": d.get("kronos"),
                      "now_pct": round((mk / entry - 1) * 100 * sgn, 2) if mk and entry else None})
    sources = [{"name": k.replace("_", " "), "side": volume.BY_NAME[k]["side"] if k in volume.BY_NAME else None, "status": st,
                "live_n": S.get("live", {}).get("n", 0), "live_avg_pct": S.get("live", {}).get("mean_pct"),
                "last30_avg_pct": S.get("live", {}).get("last30_mean_pct"), "why": S.get("why"),
                "blocked": [k2 for k2, v in (S.get("regimes") or {}).items() if v.get("blocked")]}
               for k, (st, S) in sorted(kb.items(), key=lambda kv: ({"active": 0, "candidate": 1}.get(kv[1][0], 2), kv[0]))]
    from .el_signals import DESC, proven
    for name in DESC:   # EdgeLab's forward-tested signals first in the sources table
        ok, lv = proven(con, name)
        sources.insert(0, {"name": name.replace("_", " "), "side": "SHORT" if name == "consensus_short" else None,
                           "status": "proven" if ok else "testing", "live_n": lv.get("n", 0), "live_avg_pct": lv.get("mean_pct"),
                           "last30_avg_pct": lv.get("last30_mean_pct"), "blocked": [],
                           "why": DESC[name] + ("" if ok else ". Alerts once 30+ live results average above +0.3% and stay steady")})
    legs = [x for x in items if x["name"].startswith("funding fade")]
    items = [x for x in items if not x["name"].startswith("funding fade")]   # the basket is one panel, not 40 cards
    ok, lv = proven(con, "funding_fade")
    basket = {"legs": legs, "proven": ok, "live": lv, "now_avg_pct": round(float(np.mean([x["now_pct"] for x in legs if x["now_pct"] is not None])), 3)
              if any(x["now_pct"] is not None for x in legs) else None, "closes": min((x["expires"] for x in legs if x["expires"]), default=None)}
    return {"at": now_ms(), "top_score": top, "regime": volume.regime_now(con), "items": items, "sources": sources, "basket": basket,
            "copies": cached("track_record", 60, lambda: track_record(con)), "grades": cached("grades", 60, lambda: grades(con))}


def research(con):
    """Every closed signal with the conditions when it fired, for studying what winners have in common.
    Volume setups get their candle's features (same code as the backtest); trader copies get their checks and plan."""
    import numpy as np
    from . import volume
    from .opportunities import copy_pct
    rows = [dict(r) for r in con.execute("""SELECT id, pattern, coin, side, signal_t, entry_px, stop_px, target_px, exit_px,
                                            ret_pct, closed_ts, factors, params_json FROM volume_signals WHERE status='closed'""")]
    feats = ("ratio", "bar_z", "z4h", "rsi", "funding", "oi_ch", "gap", "wick_low", "wick_up", "regime", "brk", "quiet")
    by_coin = {}
    for r in rows:
        by_coin.setdefault(r["coin"], []).append(r)
    for coin, rs in by_coin.items():
        b = volume.bars(con, coin)
        idx = {} if b is None else {int(t): i for i, t in enumerate(b["t"].values)}
        for r in rs:
            i = idx.get(int(r["signal_t"] or 0))
            for k in feats:
                v = None if i is None else b[k].iloc[i]
                r[k] = v if isinstance(v, str) or v is None else (bool(v) if isinstance(v, (bool, np.bool_)) else
                                                               (float(v) if np.isfinite(float(v)) else None))
            r["factors"] = json.loads(r["factors"]) if r["factors"] else None
            r["params"] = json.loads(r.pop("params_json") or "{}")
            r["exit_why"] = None if r["exit_px"] is None else ("target" if r["target_px"] and abs(r["exit_px"] - r["target_px"]) < 1e-12 else
                             "stop" if r["stop_px"] and abs(r["exit_px"] - r["stop_px"]) < 1e-12 else "time")
    copies = []
    for r in con.execute("SELECT * FROM opportunities WHERE status='closed' AND exit_px IS NOT NULL AND address NOT LIKE 'pattern:%'"):
        d = json.loads(r["details"] or "{}")
        copies.append({"id": r["id"], "ts": r["ts"], "closed_ts": r["closed_ts"], "coin": r["coin"], "side": r["side"],
                       "address": r["address"], "score": r["score"], "tier": r["tier"], "pushed": r["pushed"],
                       "copy_pct": copy_pct(r), "trader_pct": r["result_pct"], "notional": r["notional"],
                       "checks": d.get("checks"), "plan": d.get("plan"), "factors": d.get("factors"), "late": d.get("late"),
                       "move_pct": d.get("move_pct"), "median_hold_h": d.get("median_hold_h"), "verdict": d.get("verdict"),
                       "kronos": d.get("kronos")})
    return {"setups": rows, "copies": copies}


def research_trades(con, sample=30000):
    """Reconstructed trader trades for copy replays: every trade of verified/promising traders plus a random sample of
    the rest. Tiers are today's scores, computed from these same trades, so tier comparisons carry look-ahead."""
    q = """SELECT t.address, t.coin, t.direction, t.entry_time, t.exit_time, t.entry_px, t.exit_px, t.entry_notional,
                  t.ret, t.n_adds, t.liquidated, s.tier FROM trades t LEFT JOIN trader_scores s USING(address)
           WHERE t.exit_time > t.entry_time AND t.entry_px > 0 AND t.exit_px > 0"""
    top = [dict(r) for r in con.execute(q + " AND s.tier IN ('verified','promising')")]
    rest = [dict(r) for r in con.execute(q + " AND (s.tier IS NULL OR s.tier NOT IN ('verified','promising')) ORDER BY random() LIMIT ?", (sample,))]
    return {"trades": top + rest, "top": len(top), "sampled": len(rest)}
