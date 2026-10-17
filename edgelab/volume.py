"""Volume-spike setups: a knowledge base of what happens after a sudden volume change on 15m candles.

A fixed library of named, readable hypotheses (not a blind search over thousands of combinations) is
re-measured on every mining run the way you would trade it: enter at the next 15m open after the signal
candle closes, exit at a fixed hold or a stop, one trade per coin at a time, net of fees. Significance
is measured on whole-day blocks because every coin moves together on a shock day. Every result, winners
and losers, is stored in volume_patterns: that table is the knowledge base, and the journal keeps its history.

Live: after each market refresh the last closed candle of every coin is checked against the patterns.
A match becomes an opportunity by 'pattern:<name>' that closes itself at the hold or the stop, so the
same scoreboard that grades trader alerts grades these.
"""
import json
import logging

import numpy as np
import pandas as pd

from . import config, notify
from .db import event, journal, kv_get, kv_set, now_ms
from .stats import cluster_bootstrap_ci, cluster_p

log = logging.getLogger("edgelab.volume")
BAR = 15 * 60_000
DAY = 86_400_000
FEE = 0.001   # round trip, Binance USDT-M taker

# Measured on 42 coins, Aug-Oct 2026 (see journal "volume patterns"): the capitulation bounce was the only
# repeated spike pattern with a positive copyable return; fading pumps and chasing breakouts lost money.
PATTERNS = [
    dict(name="capitulation_bounce", side="LONG", hold=16,
         rule=lambda b: (b["bar_z"] < -1) & (b["z4h"] < -1.5),
         desc="High-volume down candle ending a 4h drop of 1.5+ sigma: long 4h (forced sellers exhausted)"),
    dict(name="deep_capitulation_bounce", side="LONG", hold=16,
         rule=lambda b: (b["bar_z"] < -1) & (b["z4h"] < -2.5),
         desc="Same after a 2.5+ sigma drop: rarer, bigger bounce"),
    dict(name="blowoff_fade", side="SHORT", hold=16,
         rule=lambda b: (b["bar_z"] > 1) & (b["z4h"] > 1.5),
         desc="High-volume up candle after a 4h pump of 1.5+ sigma: short 4h"),
    dict(name="breakout_up", side="LONG", hold=16,
         rule=lambda b: (b["brk"] == "up") & (b["bar_z"] > 1),
         desc="High-volume close above the prior 24h high: long 4h"),
    dict(name="breakdown_short", side="SHORT", hold=16,
         rule=lambda b: (b["brk"] == "down") & (b["bar_z"] < -1),
         desc="High-volume close below the prior 24h low: short 4h"),
    dict(name="quiet_then_spike_up", side="LONG", hold=4,
         rule=lambda b: b["quiet"] & (b["bar_z"] > 1),
         desc="Volume spike after 2 quiet hours, candle up: long 1h"),
    dict(name="quiet_then_spike_down", side="SHORT", hold=4,
         rule=lambda b: b["quiet"] & (b["bar_z"] < -1),
         desc="Volume spike after 2 quiet hours, candle down: short 1h"),
    dict(name="spike_up_fade_1h", side="SHORT", hold=4,
         rule=lambda b: b["bar_z"] > 1,
         desc="Any high-volume up candle: short the next hour"),
]


def bars(con, coin, limit=None):
    """15m candles with the spike features, computed from prior bars only (same code for mining and live)."""
    q = "SELECT t,o,h,l,c,v FROM candles WHERE coin=? AND interval='15m' ORDER BY t" + (" DESC LIMIT ?" if limit else "")
    g = pd.read_sql_query(q, con, params=(coin, limit) if limit else (coin,))
    if limit:
        g = g.iloc[::-1].reset_index(drop=True)
    if len(g) < 120:
        return None
    ntl = g["v"] * g["c"]
    g["ratio"] = ntl / ntl.shift(1).rolling(96, min_periods=48).median()     # vs the prior day's typical candle
    sig = np.log(g["c"]).diff().shift(1).rolling(96, min_periods=48).std()
    g["bar_z"] = (g["c"] / g["o"] - 1) / sig                                  # candle move in 15m sigmas
    g["z4h"] = np.log(g["c"].shift(1) / g["c"].shift(17)) / (sig * 4)         # the 4h before the candle
    g["brk"] = np.select([g["c"] > g["h"].shift(1).rolling(96).max(), g["c"] < g["l"].shift(1).rolling(96).min()],
                         ["up", "down"], "none")
    g["quiet"] = g["ratio"].shift(1).rolling(8).mean() < 0.7
    g["coin"] = coin
    return g


def _trades(b, pat, stop, min_ratio):
    """Trade every signal the way you would: next open in, out at the hold's close or the stop (intrabar),
    one trade per coin at a time. Returns (net return, day block, signal time) per trade."""
    sgn, hz = (1 if pat["side"] == "LONG" else -1), pat["hold"]
    m = (b["ratio"] >= min_ratio) & pat["rule"](b)
    o, h, l, c, t = (b[k].values for k in "ohlct")
    out, busy = [], -1
    for i in np.flatnonzero(m.fillna(False).values):
        if i < busy or i + hz >= len(b):
            continue
        e = o[i + 1]
        path = l[i + 1:i + 1 + hz] if sgn == 1 else h[i + 1:i + 1 + hz]
        hit = (path <= e * (1 - stop)).any() if sgn == 1 else (path >= e * (1 + stop)).any()
        r = -stop if hit else sgn * (c[i + hz] / e - 1)
        out.append((r - FEE, t[i] // DAY, t[i]))
        busy = i + hz
    return out


def _stats(tr):
    if len(tr) < 5:
        return {"n": len(tr)}
    r, d, t = (np.array([x[k] for x in tr]) for k in range(3))
    lo, hi = cluster_bootstrap_ci(r, d)
    return {"n": int(len(r)), "days": int(len(set(d))), "per_day": round(len(r) / ((t.max() - t.min()) / DAY + 1), 2),
            "mean_pct": round(float(r.mean() * 100), 3), "ci95_pct": [round(lo * 100, 2), round(hi * 100, 2)],
            "p_day": round(float(cluster_p(r, d)), 4), "win_rate": round(float((r > 0).mean()), 3),
            "sum_pct": round(float(r.sum() * 100), 1), "worst_pct": round(float(r.min() * 100), 2)}


def _status(s_all, s_disc, s_hold, V):
    if s_all.get("n", 0) < V["min_trades"] or s_all.get("days", 0) < V["min_days"]:
        return "insufficient"
    both = s_disc.get("mean_pct", 0) > 0 and s_hold.get("mean_pct", 0) > 0
    if both and s_all["p_day"] <= 0.05:
        return "active"
    return "candidate" if both and s_all["mean_pct"] > 0 else "rejected"


def mine(con, cfg=None):
    """Re-measure every hypothesis on all 15m history: discovery = oldest 70% of days, holdout = newest 30%."""
    cfg = cfg or config.load()
    V = cfg["volume"]
    coins = [r[0] for r in con.execute("SELECT DISTINCT coin FROM candles WHERE interval='15m'")]
    B = [b for b in (bars(con, c) for c in coins) if b is not None]
    if not B:
        return {"status": "no 15m candles"}
    tmin, tmax = min(b["t"].min() for b in B), max(b["t"].max() for b in B)
    cutoff = tmin + (tmax - tmin) * 0.7
    ts, out = now_ms(), []
    for pat in PATTERNS:
        tr = [x for b in B for x in _trades(b, pat, V["stop_pct"] / 100, V["min_ratio"])]
        s_all, s_disc, s_hold = _stats(tr), _stats([x for x in tr if x[2] < cutoff]), _stats([x for x in tr if x[2] >= cutoff])
        status = _status(s_all, s_disc, s_hold, V)
        stats = {"all": s_all, "discovery": s_disc, "holdout": s_hold, "coins": len(B),
                 "stop_pct": V["stop_pct"], "min_ratio": V["min_ratio"], "hold_hours": pat["hold"] / 4}
        con.execute("INSERT OR REPLACE INTO volume_patterns VALUES(?,?,?,?,?,?,?)",
                    (pat["name"], pat["side"], pat["hold"], pat["desc"], status, ts, json.dumps(stats)))
        out.append({"pattern": pat["name"], "status": status, "trades": s_all.get("n", 0),
                    "mean_pct": s_all.get("mean_pct"), "holdout_mean_pct": s_hold.get("mean_pct")})
    con.commit()
    journal(con, "run", "volume patterns", out, "volume")
    return {"patterns": out, "coins": len(B), "days": round((tmax - tmin) / DAY)}


def knowledge_base(con):
    rows = con.execute("SELECT * FROM volume_patterns ORDER BY status, name").fetchall()
    return [{**{k: r[k] for k in ("name", "side", "hold_bars", "description", "status", "updated")},
             **json.loads(r["stats_json"])} for r in rows]


def scan(con, cfg=None, now=None):
    """Check the last closed candle of every coin against the active (and, if enabled, candidate) patterns."""
    from .opportunities import _push_allowed
    cfg = cfg or config.load()
    V, now = cfg["volume"], now or now_ms()
    want = {"active": V["active_score"]} | ({"candidate": V["candidate_score"]} if V["push_candidates"] or V["show_candidates"] else {})
    live = {r["name"]: r["status"] for r in con.execute("SELECT name, status FROM volume_patterns") if r["status"] in want}
    if not live:
        return {"patterns": 0}
    seen = kv_get(con, "volume_scan", {})
    found = []
    for coin in [r[0] for r in con.execute("SELECT DISTINCT coin FROM candles WHERE interval='15m'")]:
        b = bars(con, coin, limit=200)
        if b is None:
            continue
        b = b[b["t"] + BAR <= now]           # closed candles only
        if b.empty or seen.get(coin) == int(b["t"].iloc[-1]):
            continue
        seen[coin] = int(b["t"].iloc[-1])
        last = b.iloc[-1:]
        if last["ratio"].iloc[0] < V["min_ratio"] or not np.isfinite(last["z4h"].iloc[0]):
            continue
        if con.execute("SELECT 1 FROM opportunities WHERE coin=? AND status='open' AND address LIKE 'pattern:%'", (coin,)).fetchone():
            continue
        for pat in PATTERNS:
            if pat["name"] not in live or not bool(pat["rule"](last).iloc[0]):
                continue
            status, score = live[pat["name"]], want[live[pat["name"]]]
            mark = con.execute("SELECT mark FROM asset_ctx WHERE coin=? ORDER BY t DESC LIMIT 1", (coin,)).fetchone()
            px = float(mark[0]) if mark and mark[0] else float(last["c"].iloc[0])
            sgn = 1 if pat["side"] == "LONG" else -1
            stop_px = px * (1 - sgn * V["stop_pct"] / 100)
            kb = json.loads(con.execute("SELECT stats_json FROM volume_patterns WHERE name=?", (pat["name"],)).fetchone()[0])["all"]
            reasons = [pat["desc"], f"Volume {last['ratio'].iloc[0]:.1f}x the prior day's typical candle, "
                                    f"prior 4h move {last['z4h'].iloc[0]:+.1f} sigma",
                       f"Record: {kb.get('n', 0)} trades, {kb.get('win_rate', 0):.0%} won, {kb.get('mean_pct', 0):+.2f}% average "
                       f"after fees, status {status}"]
            push = status == "active" and V["push"] or status == "candidate" and V["push_candidates"]
            push = push and _push_allowed(con, cfg)
            details = {"pattern": pat["name"], "alert_px": px, "stop_px": stop_px, "exit_ts": now + pat["hold"] * BAR,
                       "plan": {"entry_now": px, "stop_px": stop_px, "hold_h": pat["hold"] / 4,
                                "stop_pct_from_now": V["stop_pct"], "size_for_1pct_risk": 1 / V["stop_pct"]},
                       "signal_t": int(last["t"].iloc[0])}
            con.execute("""INSERT INTO opportunities(ts,address,coin,side,entry_px,notional,score,tier,reasons,details,status,pushed)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (now, "pattern:" + pat["name"], coin, pat["side"], px, None, score, "pattern",
                         json.dumps(reasons), json.dumps(details), "open", int(push)))
            con.commit()
            found.append((coin, pat["name"]))
            event(con, "system", f"Volume setup: {pat['side']} {coin} ({pat['name']}, {status})", coin=coin)
            if push:
                notify.send(f"{pat['side']} {coin} volume setup (score {score})",
                            f"{reasons[0]} Entry {px:.6g}, stop {stop_px:.6g}, hold {pat['hold'] / 4:.0f}h. {reasons[2]}")
            break
    kv_set(con, "volume_scan", seen)
    return {"patterns": len(live), "new": found}


def close_due(con, cfg=None, now=None):
    """Close pattern setups at their stop (intrabar) or at the end of the hold, at the latest price."""
    from .opportunities import close
    cfg, now = cfg or config.load(), now or now_ms()
    n = 0
    for r in con.execute("SELECT * FROM opportunities WHERE status='open' AND address LIKE 'pattern:%'").fetchall():
        d = json.loads(r["details"])
        sgn = 1 if r["side"] == "LONG" else -1
        ext = con.execute("SELECT MIN(l) lo, MAX(h) hi, MAX(t) t FROM candles WHERE coin=? AND interval='15m' AND t>? AND t+?<=?",
                          (r["coin"], d["signal_t"], BAR, now)).fetchone()
        stopped = ext and ext["lo"] is not None and ((sgn == 1 and ext["lo"] <= d["stop_px"]) or (sgn == -1 and ext["hi"] >= d["stop_px"]))
        if stopped:
            px = d["stop_px"]
        elif now >= d["exit_ts"]:
            mark = con.execute("SELECT mark FROM asset_ctx WHERE coin=? ORDER BY t DESC LIMIT 1", (r["coin"],)).fetchone()
            last = con.execute("SELECT c FROM candles WHERE coin=? AND interval='15m' ORDER BY t DESC LIMIT 1", (r["coin"],)).fetchone()
            px = float(mark[0]) if mark and mark[0] else (float(last[0]) if last else None)
        else:
            continue
        close(con, cfg, r["address"], r["coin"], px)
        n += 1
    return n
