"""EdgeLab's own signals beyond the volume setups, forward-tested live (research Oct 2026, exports/research_*_2026-10-25):

consensus_short: the moment 3+ traders with a proven recent copy record (copy_record: 20+ trades in 60 days, 60%+ won,
  average > 0 after fees) are net short the same coin, short it for 24h. Test (traders picked on Jul-Aug, Sep-Oct 2026):
  103 signals, +2.6% average, 70% won, while random 24h shorts on the same coins lost 0.6% and BTC rose 8.6%. Only 7 weeks.
funding_fade: every 3 days, among the 100 most liquid coins, long the 20 with the most negative 7-day funding and short
  the 20 with the most positive. 2-year test: similar settings picked on year 1 kept a Sharpe of 1.5-2.0 on the unseen
  year (+0.07-0.09% a day after fees and funding), but the exact pick did not pass. Funding received is not in the grade.

Both are shown at score 70 and never alert, until their own live record proves out (PROVEN): then they score 85.
"""
import json
import logging
import time

import numpy as np

from .db import kv_get, kv_set, now_ms

log = logging.getLogger("edgelab.el_signals")
HOUR, DAY = 3_600_000, 86_400_000
RESEARCH = {   # shown as the signal's record until it has 10+ live results
    "consensus_short": {"won": 0.70, "avg_pct": 2.6, "n": 103, "basis": "7-week research test"},
    "funding_fade": {"won": 0.50, "avg_pct": None, "n": 365, "basis": "2-year research test (days)"},
}
DESC = {"consensus_short": "3+ traders with a proven copy record turned short this coin: short for 24h",
        "funding_fade": "Funding-fade basket: long the most negative funding, short the most positive, for 3 days"}


def proven(con, name):
    """Live record good enough to alert: 30+ closed, average > +0.3% after fees, and steady (day t > 1.5)."""
    from .volume import live_record
    lv = live_record(con, name)
    return lv.get("n", 0) >= 30 and (lv.get("mean_pct") or 0) > 0.3 and (lv.get("t_day") or 0) > 1.5, lv


def _open_signal(con, cfg, name, coin, side, px, hold_ms, why, extra=None):
    """Record a forward-test signal (graded in volume_signals) and its card (opportunities)."""
    from .opportunities import _push_allowed
    from . import notify
    if con.execute("SELECT 1 FROM volume_signals WHERE pattern=? AND coin=? AND status='open'", (name, coin)).fetchone():
        return None
    now, sgn = now_ms(), (1 if side == "LONG" else -1)
    stop = px * (1 - sgn * 0.30)   # a wide safety stop; the tests held to the end
    ok, lv = proven(con, name)
    score = 85 if ok else 70
    cur = con.execute("""INSERT INTO volume_signals(ts,pattern,params_json,coin,side,signal_t,entry_px,stop_px,exit_ts,status,factors)
                         VALUES(?,?,?,?,?,?,?,?,?,'open',?)""",
                      (now, name, "{}", coin, side, now // 900_000 * 900_000, px, stop, now + hold_ms, json.dumps(extra or {})))
    sid = cur.lastrowid
    reasons = [DESC[name], why, f"Live so far: {lv.get('n', 0)} closed" + (f", {lv['mean_pct']:+.2f}% average" if lv.get("mean_pct") is not None else "")
               + ("" if ok else ". Test mode: shown, not alerted, until 30+ live results average above +0.3%")]
    details = {"pattern": name, "signal_id": sid, "alert_px": px, "stop_px": stop, "exit_ts": now + hold_ms, "el": True,
               "setup_status": "proven" if ok else "testing", "plan": {"entry_now": px, "stop_px": stop, "target_px": None,
               "hold_h": hold_ms / HOUR, "stop_pct_from_now": 30.0, "target_pct_from_now": None, "rr_now": None}}
    push = ok and score >= cfg.get("signals", {}).get("top_score", 80) and _push_allowed(con, cfg)
    cur = con.execute("""INSERT INTO opportunities(ts,address,coin,side,entry_px,notional,score,tier,reasons,details,status,pushed)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (now, "pattern:" + name, coin, side, px, None, score, "pattern", json.dumps(reasons), json.dumps(details), "open", int(push)))
    con.execute("UPDATE volume_signals SET opp_id=? WHERE id=?", (cur.lastrowid, sid))
    con.commit()
    if push:
        notify.send(f"{side} {coin} EdgeLab signal (score {score})", f"{reasons[0]}. {why}. Entry {px:.6g}, out in {hold_ms / HOUR:g}h.")
    return sid


def consensus(con, cfg, M=3):
    """Fire when the number of proven traders net short a coin crosses M (positions checked every 30 s by the engine)."""
    from .opportunities import copy_record
    from .volume import _price
    fresh = now_ms() - 10 * 60_000
    rows = con.execute("SELECT address, coin, szi FROM positions WHERE updated>? AND szi!=0", (fresh,)).fetchall()
    good = {}
    for a in {r[0] for r in rows}:
        rec = copy_record(con, a)
        good[a] = rec["n"] >= 20 and rec["won"] >= 0.6 and rec["avg_pct"] > 0
    net = {}
    for a, coin, szi in rows:
        if good.get(a):
            net[coin] = net.get(coin, 0) + (-1 if szi < 0 else 1)
    prev = kv_get(con, "consensus_prev") or {}
    fired = []
    for coin, n_short in ((c, -v) for c, v in net.items()):
        if n_short >= M and prev.get(coin, 0) < M:
            px = _price(con, coin, None, max_age_ms=5 * 60_000)
            if px and _open_signal(con, cfg, "consensus_short", coin, "SHORT", px, 24 * HOUR,
                                   f"{n_short} proven traders are net short {coin}", {"traders_short": n_short}):
                fired.append(coin)
    kv_set(con, "consensus_prev", {c: -v for c, v in net.items()})
    return fired


def funding_fade(con, cfg, K=20, N=100, every_days=3):
    """At the first scan of every 3rd UTC day: rank the 100 most liquid listed coins by 7-day average Binance funding."""
    from . import binance
    from .volume import _price
    day = now_ms() // DAY
    if day % every_days or kv_get(con, "funding_fade_day") == day:
        return []
    kv_set(con, "funding_fade_day", day)
    smap = binance.symbol_map(con)
    coins = [r[0] for r in con.execute("SELECT DISTINCT coin FROM candles WHERE interval='15m'")]
    sym = {binance.to_binance(c, smap): c for c in coins if binance.to_binance(c, smap)}
    vol = {sym[t["symbol"]]: float(t["quoteVolume"]) for t in binance._get("/fapi/v1/ticker/24hr") if t["symbol"] in sym}
    liquid = sorted(vol, key=vol.get, reverse=True)[:N]
    avg = {}
    for c in liquid:
        try:
            rs = binance._get("/fapi/v1/fundingRate", symbol=binance.to_binance(c, smap), startTime=now_ms() - 7 * DAY, limit=100)
            if rs:
                avg[c] = float(np.mean([float(x["fundingRate"]) for x in rs]))
        except Exception as e:
            log.debug("funding %s: %s", c, e)
        time.sleep(0.05)
    if len(avg) < 2 * K:
        return []
    order = sorted(avg, key=avg.get)
    out = []
    for coin, side in [(c, "LONG") for c in order[:K]] + [(c, "SHORT") for c in order[-K:]]:
        px = _price(con, coin, None, max_age_ms=5 * 60_000)
        apr = avg[coin] * 3 * 365 * 100
        if px and _open_signal(con, cfg, "funding_fade", coin, side, px, every_days * DAY,
                               f"7-day funding {apr:+.0f}% a year: {'shorts' if side == 'LONG' else 'longs'} crowded", {"funding_apr": round(apr, 1)}):
            out.append((coin, side))
    return out


def job(con, cfg):
    out = {}
    for name, fn in (("consensus", consensus), ("funding_fade", funding_fade)):
        try:
            out[name] = fn(con, cfg)
        except Exception as e:
            log.warning("%s failed: %s", name, e)
            try:
                con.rollback()
            except Exception:
                pass
    return out
