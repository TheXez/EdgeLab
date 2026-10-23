"""Autonomous opportunity engine.

1. refresh_autowatch: after each scoring, watch the top-ranked traders automatically.
2. on_trade: when a watched trader opens a position, score it as an opportunity:
     trader quality, other top traders in the same trade, this trader's record on this
     coin/direction, market context, how far price already moved (late?), size conviction.
   The score is a transparent ranking with reasons, not a probability.
3. Alerts go out (desktop/Telegram) when the score clears the bar; exits are alerted too.
4. Every opportunity is tracked to its outcome so EdgeLab's alerts grade themselves.
"""
import json
import logging
import re
import time

import numpy as np

from . import binance, config, notify
from .db import event, now_ms

log = logging.getLogger("edgelab.opportunities")
HOUR = 3_600_000
FEE_PCT = 0.10       # round trip, Binance USDT-M taker 0.05% each way
GATE_N = 15          # recent closed copies per side the alert gate looks at


def copy_pct(r):
    """What a copier actually got: price when EdgeLab saw the trade -> trader's exit, minus fees.
    Live data (Oct 2026): trader entry->exit averaged +0.37%, the same trades copied at alert time -0.14%
    before fees. Grading alerts by the trader's own entry hid that the edge was gone by the time you could act."""
    if r["status"] != "closed" or not r["exit_px"]:
        return None
    d = json.loads(r["details"] or "{}")
    px = d.get("alert_px") or (d.get("plan") or {}).get("entry_now") or r["entry_px"]
    return (r["exit_px"] / px - 1) * 100 * (1 if r["side"] == "LONG" else -1) - FEE_PCT


def copy_gate(con, side):
    """(n, avg copy %) over the last GATE_N closed opportunities on this side, or None below 5.
    Walk-forward on live data this cut copy losses ~90% (longs kept firing into a falling market)."""
    rows = con.execute("SELECT * FROM opportunities WHERE side=? AND status='closed' AND exit_px IS NOT NULL "
                       "ORDER BY closed_ts DESC LIMIT ?", (side, GATE_N)).fetchall()
    r = [copy_pct(x) for x in rows]
    return (len(r), float(np.mean(r))) if len(r) >= 5 else None


def _nm(con, a):
    from .names import label
    return label(con, a)


from .names import fmt_px as _px


# ---------------------------------------------------------------- who to watch
def refresh_autowatch(con, cfg=None):
    cfg = cfg or config.load()
    o = cfg["opportunities"]
    from .dashboard import traders as ranked
    pool = [dict(t, tier="verified") for t in ranked(con, "verified", 1000)][: o["autowatch_count"]]
    n_ver = len(pool)
    if len(pool) < o["autowatch_count"]:
        pool += ranked(con, "promising", 1000)[: o["autowatch_count"] - len(pool)]
    if len(pool) < o["autowatch_count"] and o["fill_with_candidates"]:
        pool += ranked(con, "candidate", 1000)[: o["autowatch_count"] - len(pool)]
    if len(pool) < o["autowatch_count"] and o["fill_with_candidates"]:
        # profitable so far but too little history to judge: watch, never alert (push needs verified)
        young = [t for t in ranked(con, "insufficient", 1000)
                 if (t.get("pnl") or 0) > 0 and (t.get("trades") or 0) >= 10 and not any("gaps" in r or "reconstruction" in r for r in t.get("reasons", []))]
        pool += young[: o["autowatch_count"] - len(pool)]
    old = {r[0] for r in con.execute("SELECT address FROM autowatch")}
    ts = now_ms()
    con.execute("DELETE FROM autowatch")
    con.executemany("INSERT INTO autowatch VALUES(?,?,?,?)",
                    [(t["address"], i + 1, t["tier"], ts) for i, t in enumerate(pool)])
    con.commit()
    new = {t["address"] for t in pool}
    if new != old:
        added = len(new - old)
        event(con, "system", f"Now watching the top {len(pool)} traders automatically "
                             f"({n_ver} verified, {len(pool) - n_ver} promising but unverified); {added} new to the list.")
    return {"autowatch": len(pool), "verified": n_ver}


# ---------------------------------------------------------------- scoring
def copy_record(con, address, days=60, now=None):
    """What copying this trader earned lately: their closed trades of the last `days`, net of a 0.1% round trip.
    A 2-minute copy delay kept about all of a trader's return in the replay, so their own trades stand in for copies."""
    now = now or now_ms()
    rows = con.execute("SELECT ret, exit_time-entry_time FROM trades WHERE address=? AND exit_time<? AND entry_time>?",
                       (address, now, now - days * 86_400_000)).fetchall()
    r = np.array([x[0] * 100 - 0.1 for x in rows if x[0] is not None])
    holds = [x[1] / HOUR for x in rows if x[1]]
    return {"n": int(len(r)), "won": float((r > 0).mean()) if len(r) else 0.0, "avg_pct": float(r.mean()) if len(r) else 0.0,
            "median_hold_h": float(np.median(holds)) if holds else None}


def _trader_context(con, address, coin, side):
    s = con.execute("SELECT tier, metrics_json FROM trader_scores WHERE address=?", (address,)).fetchone()
    m = json.loads(s["metrics_json"]) if s else {}
    rows = con.execute("SELECT ret, entry_notional, exit_time-entry_time hold FROM trades WHERE address=? AND coin=? "
                       "AND direction=?", (address, coin, side.lower())).fetchall()
    allrows = con.execute("SELECT entry_notional, exit_time-entry_time hold FROM trades WHERE address=?",
                          (address,)).fetchall()
    r = np.array([x["ret"] for x in rows]) if rows else np.array([])
    return {
        "tier": s["tier"] if s else None,
        "win_rate": m.get("win_rate"), "payoff": m.get("payoff"),
        "coin_n": len(r), "coin_win_rate": float((r > 0).mean()) if len(r) else None,
        "coin_avg_pct": float(r.mean() * 100) if len(r) else None,
        "median_notional": float(np.median([x["entry_notional"] for x in allrows])) if allrows else None,
        "median_hold_h": float(np.median([x["hold"] for x in allrows]) / HOUR) if allrows else None,
    }


def _consensus(con, cfg, address, coin, side):
    """Other top traders (auto-watched verified, or hand-followed) in the same trade now."""
    want = 1 if side == "LONG" else -1
    peers = {r[0] for r in con.execute("SELECT address FROM autowatch WHERE tier='verified'")} | \
            {r[0] for r in con.execute("SELECT address FROM watchlist")}
    peers.discard(address)
    holding = {r[0] for r in con.execute("SELECT address, szi FROM positions WHERE coin=?", (coin,))
               if r[0] in peers and (r[1] > 0) == (want > 0)}
    since = now_ms() - cfg["opportunities"]["consensus_hours"] * HOUR
    recent = {r[0] for r in con.execute("SELECT address FROM opportunities WHERE coin=? AND side=? AND ts>? "
                                        "AND address!=?", (coin, side, since, address)) if r[0] in peers}
    return sorted(holding | recent)


def score_opportunity(con, cfg, address, coin, side, entry_px, notional, mark_px=None):
    o = cfg["opportunities"]
    tc = _trader_context(con, address, coin, side)
    # Points only for what predicted copy results walk-forward (research Oct 2026: traders picked on their past copy
    # record kept winning; hold time mattered; late entries and shorts in an uptrend lost). Everything else is shown, 0 points.
    checks, score = [], 50   # every check: (name, passed, points, what was seen); the dashboard shows "n of m passed"
    followed = con.execute("SELECT 1 FROM watchlist WHERE address=?", (address,)).fetchone() is not None
    rec = copy_record(con, address)
    if rec["n"] < 20:
        score -= 15
        checks.append(("Copy record", False, -15, f"Only {rec['n']} closed trades in the last 60 days: too few to judge"))
    elif rec["avg_pct"] <= 0:
        score -= 30
        checks.append(("Copy record", False, -30, f"Their last 60 days lost on average ({rec['avg_pct']:+.2f}% a trade after fees, {rec['won']:.0%} won)"))
    elif rec["won"] >= 0.6:
        pts = 30 if rec["avg_pct"] >= 1 else 20
        score += pts
        checks.append(("Copy record", True, pts, f"Last 60 days: {rec['n']} trades, {rec['won']:.0%} won, {rec['avg_pct']:+.2f}% a trade after fees"))
    else:
        score += 5
        checks.append(("Copy record", False, 5, f"Last 60 days profitable ({rec['avg_pct']:+.2f}% a trade) but only {rec['won']:.0%} won"))
    h = rec["median_hold_h"]
    if h is None:
        checks.append(("Hold time", False, 0, "No hold-time record"))
    elif h >= 4:
        score += 10
        checks.append(("Hold time", True, 10, f"They usually hold {h:.1f}h: copies keep most of the move"))
    elif h >= 1:
        score += 5
        checks.append(("Hold time", True, 5, f"They usually hold {h:.1f}h"))
    elif h < 0.25:
        score -= 25
        checks.append(("Hold time", False, -25, f"They usually hold only {h * 60:.0f} min: too fast to copy profitably"))
    else:
        checks.append(("Hold time", False, 0, f"They usually hold {h * 60:.0f} min"))

    move = None
    if mark_px and entry_px:
        move = (mark_px / entry_px - 1) * 100 * (1 if side == "LONG" else -1)
    late = move is not None and move > o["fresh_max_move_pct"]
    if late:
        score -= 20
        checks.append(("Fresh entry", False, -20, f"Late: price already moved {move:.2f}% their way since entry"))
    elif move is not None:
        checks.append(("Fresh entry", True, 0, f"Fresh: price is {move:+.2f}% from their entry"))
    else:
        checks.append(("Fresh entry", False, 0, "No current price to compare with their entry"))

    try:
        from .volume import regime_now
        reg = regime_now(con).get("regime")
    except Exception:
        reg = None
    if side == "SHORT" and reg == "up":
        score -= 15
        checks.append(("Market trend", False, -15, "Short while BTC is trending up: copied shorts barely made money in that regime"))

    # shown for context, no points (none of these predicted copy results)
    checks.append(("Trader tier", tc["tier"] == "verified", 0, {"verified": "Verified trader", "promising": "Promising trader"}.get(tc["tier"], "Not verified yet")))
    peers = _consensus(con, cfg, address, coin, side)
    checks.append(("Other top traders", bool(peers), 0, f"{len(peers)} other top traders in the same {side.lower()}" if peers else "No other top trader in it"))
    verdict = None
    cf = None
    try:   # live evidence: recorded and graded, not scored
        from .signals import confluence
        cf = confluence(con, coin, side, skip=("traders",))
        if cf["factors"]:
            checks.append(("Live evidence", cf["net"] > 0, 0, f"{cf['agree']} live signs agree, {cf['against']} against (recorded, not scored)"))
    except Exception as e:
        log.debug("confluence failed: %s", e)

    reasons = [c[3] for c in checks if c[1] or c[2] < 0]   # what the alert texts say: passes and penalties
    return {"score": int(max(0, min(100, score))), "reasons": reasons, "late": late, "move_pct": move,
            "checks": [{"name": c[0], "ok": c[1], "pts": c[2], "text": c[3]} for c in checks],
            "tier": tc["tier"] or "unscored", "followed": followed, "peers": peers, "verdict": verdict,
            "median_hold_h": tc["median_hold_h"], "confluence": cf}


# ---------------------------------------------------------------- trade plan + risks
def trade_plan(con, address, coin, side, entry_px, mark):
    """Stop, target, risk/reward and sizing derived from this trader's OWN history:
    stop just beyond how far their winning trades usually went against them first (MAE),
    target at their typical winning move. Measured from today's price, where you'd enter."""
    d = side.lower()
    q = """SELECT t.ret, t.exit_time-t.entry_time hold, f.mae FROM trades t
           LEFT JOIN trade_features f ON f.trade_id=t.id WHERE t.address=? AND t.direction=?"""
    same = con.execute(q + " AND t.coin=?", (address, d, coin)).fetchall()
    rows, scope = (same, coin) if len(same) >= 15 else (con.execute(q, (address, d)).fetchall(), "all coins")
    if not rows:
        return None
    r = np.array([x["ret"] for x in rows])
    wins = r[r > 0]
    if len(wins) < 8:
        return None
    maes = np.array([x["mae"] for x in rows if x["ret"] > 0 and x["mae"] is not None])
    if len(maes) >= 8:
        stop = float(np.clip(np.percentile(maes, 80) * 1.1, 0.003, 0.15))
        stop_basis = f"80% of their winning {d}s ({scope}) never went more than {np.percentile(maes, 80) * 100:.2f}% against them"
    else:
        losses = -r[r <= 0]
        stop = float(np.clip(np.median(losses) if len(losses) else 0.02, 0.003, 0.15))
        stop_basis = f"their typical losing {d} ({scope}) lost {stop * 100:.2f}%"
    target = float(np.clip(np.median(wins), 0.002, 0.5))
    sgn = 1 if side == "LONG" else -1
    stop_px = entry_px * (1 - sgn * stop)
    target_px = entry_px * (1 + sgn * target)
    ref = mark or entry_px
    risk_now = (ref - stop_px) / ref * sgn
    reward_now = (target_px - ref) / ref * sgn
    rr = reward_now / risk_now if risk_now > 0 else None
    holds = [x["hold"] / HOUR for x in rows if x["hold"]]
    return {"sample": len(rows), "scope": scope, "win_rate": float((r > 0).mean()), "avg_pct": float(r.mean() * 100),
            "entry_trader": entry_px, "entry_now": ref, "stop_px": stop_px, "target_px": target_px,
            "stop_pct_from_now": risk_now * 100 if risk_now > 0 else None, "target_pct_from_now": reward_now * 100,
            "rr_now": rr, "stop_basis": stop_basis,
            "target_basis": f"their median winning {d} ({scope}) made {target * 100:.2f}%",
            "hold_h": float(np.median(holds)) if holds else None,
            "size_for_1pct_risk": (0.01 / risk_now) if risk_now and risk_now > 0 else None}


def trade_risks(con, address, coin, side, plan, sc):
    risks = []
    if sc["tier"] != "verified":
        risks.append("Trader isn't verified yet: their record is too short or fails a check")
    if sc["late"]:
        risks.append(f"Late: price already moved {sc['move_pct']:.2f}% in their favor")
    p = con.execute("SELECT leverage, liq_px, mark_px FROM positions WHERE address=? AND coin=?", (address, coin)).fetchone()
    if p and p["leverage"] and p["leverage"] >= 10:
        risks.append(f"They're using {p['leverage']:.0f}x leverage on this position")
    if p and p["liq_px"] and p["mark_px"]:
        dist = abs(p["mark_px"] - p["liq_px"]) / p["mark_px"] * 100
        if dist < 10:
            risks.append(f"Their liquidation price is only {dist:.1f}% away")
    f = con.execute("SELECT funding FROM asset_ctx WHERE coin=? ORDER BY t DESC LIMIT 1", (coin,)).fetchone()
    if f and f[0] is not None:
        apr = f[0] * 24 * 365 * 100
        if side == "LONG" and apr > 20:
            risks.append(f"Funding is high: longs pay about {apr:.0f}% a year to hold")
        if side == "SHORT" and apr < -20:
            risks.append(f"Funding is negative: shorts pay about {-apr:.0f}% a year to hold")
    if plan is None:
        risks.append("Not enough of their past trades to derive a stop and target")
    else:
        if plan["rr_now"] is not None and plan["rr_now"] < 1:
            risks.append(f"Poor risk/reward from today's price ({plan['rr_now']:.2f} : 1)")
        if plan["stop_pct_from_now"] is None:
            risks.append("Price is already beyond their usual stop level")
        if plan["sample"] < 20:
            risks.append(f"Plan is based on only {plan['sample']} of their past trades")
    return risks


# ---------------------------------------------------------------- lifecycle
def _push_allowed(con, cfg):
    o = cfg["opportunities"]
    n = con.execute("SELECT COUNT(*) FROM opportunities WHERE pushed=1 AND ts>?", (now_ms() - HOUR,)).fetchone()[0]
    return n < o["max_pushes_per_hour"]


def on_trade(con, address, coin, action, side, price, notional, cfg=None):
    """Called by the tracker for every trade alert from a watched trader."""
    cfg = cfg or config.load()
    if action in ("closed", "flipped to"):
        close(con, cfg, address, coin, price)
    if action not in ("opened", "flipped to"):
        return None
    smap = binance.symbol_map(con)
    sym = binance.to_binance(coin, smap)
    if smap and not sym:
        return None  # not copyable on Binance
    dup = con.execute("SELECT id FROM opportunities WHERE address=? AND coin=? AND side=? AND status='open'", (address, coin, side)).fetchone()
    if dup:
        return dup[0]   # already listed: adding to the same position isn't a new signal
    from .volume import _price
    mark = _price(con, coin, None, max_age_ms=5 * 60_000)   # live stream first; the stored snapshot only if minutes old (it could be hours stale)
    sc = score_opportunity(con, cfg, address, coin, side, price, notional, mark)
    o = cfg["opportunities"]
    bar = o["push_min_score"]
    eligible = True   # the score now carries the trader's record; tier alone no longer gates alerts
    if not eligible and sc["tier"] == "promising" and o.get("push_promising", True):
        eligible, bar = True, o.get("push_promising_min_score", 75)
    gate = copy_gate(con, side)
    paused = gate is not None and gate[1] <= 0
    if paused:
        eligible = False
    bar = max(bar, cfg.get("signals", {}).get("top_score", 80))   # phone/desktop alerts: the top tier only
    push = eligible and not sc["late"] and sc["score"] >= bar and _push_allowed(con, cfg)
    plan = trade_plan(con, address, coin, side, price, mark)
    risks = trade_risks(con, address, coin, side, plan, sc)
    if paused:
        risks.insert(0, f"Alerts for {side.lower()}s paused: EdgeLab's last {gate[0]} copied {side.lower()}s "
                        f"averaged {gate[1]:+.2f}% after fees")
    details = {"binance_symbol": sym, "alert_px": mark, "checks": sc["checks"], "peers": sc["peers"], "verdict": sc["verdict"],
               "median_hold_h": sc["median_hold_h"], "move_pct": sc["move_pct"], "late": sc["late"],
               "plan": plan, "risks": risks, "factors": sc["confluence"]}
    cur = con.execute("""INSERT INTO opportunities(ts,address,coin,side,entry_px,notional,score,tier,reasons,details,
                         status,pushed) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (now_ms(), address, coin, side, price, notional, sc["score"], sc["tier"],
                       json.dumps(sc["reasons"]), json.dumps(details, default=str), "open", int(push)))
    con.commit()
    oid = cur.lastrowid
    try:   # recorded only: Kronos's 4h forecast, graded later, never part of the score
        from .kronos_sign import record_async
        record_async(oid, coin, side, cfg)
    except Exception as e:
        log.debug("kronos hand-off failed: %s", e)
    try:
        from . import claude_ai
        cl = cfg.get("claude", {})
        if claude_ai.enabled() and (push or sc["score"] >= cl.get("assess_min_score", 65)):
            claude_ai.assess_in_background(oid, package(con, oid))
    except Exception:
        log.exception("Claude hand-off failed")
    if push:
        hold = f" They usually hold about {sc['median_hold_h']:.0f}h." if sc["median_hold_h"] else ""
        title = f"{side} {coin} (score {sc['score']}{', unproven trader' if sc['tier'] == 'promising' else ''})"
        body = (f"{_nm(con, address)} opened {side} {coin} at {_px(price)}, ${notional:,.0f}. "
                f"{sym or coin} on Binance.{hold} " + "; ".join(sc["reasons"][:3]) + ".")
        if plan and plan.get("stop_pct_from_now"):
            body += (f" Plan: stop {_px(plan['stop_px'])}, target {_px(plan['target_px'])}"
                     + (f", {plan['rr_now']:.1f}:1." if plan["rr_now"] else "."))
        notify.send(title, body)
    # WhatsApp: only the strongest opportunities, same eligibility and freshness rules
    wa = cfg.get("whatsapp", {})
    if wa.get("mode") and eligible and not sc["late"] and sc["score"] >= wa.get("min_score", 85):
        text = (f"EdgeLab: {side} {coin}, score {sc['score']}\n"
                f"{_nm(con, address)} ({sc['tier']}) opened at {_px(price)}, ${notional:,.0f}. {sym or coin} on Binance.\n"
                + "\n".join("- " + r for r in sc["reasons"][:4]))
        if plan and plan.get("stop_pct_from_now"):
            text += (f"\nPlan: stop {_px(plan['stop_px'])}, target {_px(plan['target_px'])}"
                     + (f", {plan['rr_now']:.1f}:1" if plan["rr_now"] else "")
                     + (f", usual hold ~{plan['hold_h']:.0f}h" if plan.get("hold_h") else ""))
        if risks:
            text += "\nRisks: " + "; ".join(risks[:3])
        ok, _ = notify.whatsapp(text)
        if ok:
            details["whatsapp"] = True
            con.execute("UPDATE opportunities SET details=? WHERE id=?", (json.dumps(details, default=str), oid))
            con.commit()
    return oid


def package(con, opp_id):
    """Everything known about one opportunity, for Claude (API or MCP) to reason over."""
    o = con.execute("SELECT * FROM opportunities WHERE id=?", (opp_id,)).fetchone()
    if not o:
        return None
    s = con.execute("SELECT tier, metrics_json FROM trader_scores WHERE address=?", (o["address"],)).fetchone()
    m = json.loads(s["metrics_json"]) if s else {}
    d = json.loads(o["details"] or "{}")
    keep = ("n", "span_days", "win_rate", "breakeven_win_rate", "payoff", "expectancy", "profit_factor",
            "total_pnl_usd", "max_drawdown_usd", "max_drawdown_pct", "roi_month_pct", "roi_allTime_pct",
            "trades_per_day", "median_hold_min", "liquidations", "months_positive_frac")
    return {"opportunity": {"coin": o["coin"], "side": o["side"], "trader_entry": o["entry_px"],
                            "notional_usd": o["notional"], "score_0_100": o["score"], "status": o["status"],
                            "binance_symbol": d.get("binance_symbol"), "minutes_ago": round((now_ms() - o["ts"]) / 60000, 1)},
            "trader": {"address": o["address"], "nickname": re.sub(r"[^A-Za-z0-9 _.-]", "", _nm(con, o["address"]))[:40],
                       "tier": o["tier"], **{k: m.get(k) for k in keep}},
            "why_edgelab_flagged_it": json.loads(o["reasons"]), "risks": d.get("risks"),
            "trade_plan_from_their_history": d.get("plan"),
            "market_context_verdict": d.get("verdict"), "other_top_traders_in_same_trade": len(d.get("peers") or []),
            "notes": "Returns are % of position notional (unlevered). Plan prices are absolute."}


def take(con, opp_id, note=""):
    """Take an open opportunity on paper: a copy of the position entered at the price right now. It closes
    itself when the trader (or the setup) closes. The checks and the volume-setup check at the moment you
    clicked are stored with it, so later you can ask what the trades you took by hand had in common."""
    o = con.execute("SELECT * FROM opportunities WHERE id=?", (opp_id,)).fetchone()
    if not o:
        raise ValueError("No such opportunity")
    if o["status"] != "open":
        raise ValueError("That position is already closed")
    if con.execute("SELECT 1 FROM paper_trades WHERE opp_id=? AND status='open'", (opp_id,)).fetchone():
        raise ValueError("You already hold this one on paper")
    from .volume import _price
    d = json.loads(o["details"] or "{}")
    px = _price(con, o["coin"], o["entry_px"])
    plan = d.get("plan") or {}
    ctx = {"score": o["score"], "tier": o["tier"], "checks": d.get("checks"), "verdict": d.get("verdict"),
           "peers": len(d.get("peers") or []), "pattern": d.get("pattern"), "move_pct_at_take": None,
           "kind": "setup" if o["address"].startswith("pattern:") else "copy", "plan": plan,
           "minutes_after_signal": round((now_ms() - o["ts"]) / 60000, 1),
           "factors_at_signal": d.get("factors"), "regime_at_signal": d.get("regime")}
    try:
        from .volume import regime_now, setup_check
        ctx["setup"] = setup_check(con, o["coin"])
        ctx["regime"] = regime_now(con).get("regime")
    except Exception:
        pass
    try:   # the live evidence as it stands when you click (it can differ from when the signal fired)
        from .signals import confluence
        ctx["factors"] = confluence(con, o["coin"], o["side"])
    except Exception as e:
        log.debug("confluence at take failed: %s", e)
    from .db import kv_get
    m = next((c for c in (kv_get(con, "markets") or {}).get("coins", []) if c.get("coin") == o["coin"]), None)
    if m:   # the market around the coin at that moment
        ctx["market"] = {k: m.get(k) for k in ("ch5m", "ch1h", "ch24h", "vol24", "oi_ch1h", "funding_apr", "buy_share_5m",
                                               "smart_buys_1h", "smart_sells_1h")}
    if o["entry_px"]:
        ctx["move_pct_at_take"] = round((px / o["entry_px"] - 1) * 100 * (1 if o["side"] == "LONG" else -1), 3)
    cur = con.execute("""INSERT INTO paper_trades(ts,opp_id,address,coin,side,entry_px,stop_px,target_px,context,note,status)
                         VALUES(?,?,?,?,?,?,?,?,?,?,'open')""",
                      (now_ms(), opp_id, o["address"], o["coin"], o["side"], px, plan.get("stop_px"), plan.get("target_px"),
                       json.dumps(ctx, default=str), note or "", ))
    con.commit()
    event(con, "system", f"You took {o['side']} {o['coin']} on paper at {_px(px)}.", coin=o["coin"])
    return {"id": cur.lastrowid, "entry_px": px}


def _close_paper(con, opp_id, exit_px):
    for p in con.execute("SELECT * FROM paper_trades WHERE opp_id=? AND status='open'", (opp_id,)).fetchall():
        res = ((exit_px / p["entry_px"] - 1) * 100 * (1 if p["side"] == "LONG" else -1) - FEE_PCT) if exit_px and p["entry_px"] else None
        con.execute("UPDATE paper_trades SET status='closed', closed_ts=?, exit_px=?, result_pct=? WHERE id=?",
                    (now_ms(), exit_px, res, p["id"]))
        con.commit()
        event(con, "system", f"Your paper {p['side']} {p['coin']} closed with the trader at {_px(exit_px)}"
                             + (f": {res:+.2f}% after fees." if res is not None else "."), coin=p["coin"])


def plan_leverage(stop_frac):
    """The leverage the trade plan suggests: the stop costs about half the margin (2x..20x). The same rule the
    one-line plan shows, so ROI and the plan always agree."""
    return max(2, min(20, round(0.5 / stop_frac))) if stop_frac and stop_frac > 0 else None


def paper_record(con, limit=40):
    """The trades you took by hand: the scoreboard and the list, with what each one looked like when taken."""
    rows = con.execute("SELECT * FROM paper_trades ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    closed = con.execute("SELECT result_pct FROM paper_trades WHERE status='closed' AND result_pct IS NOT NULL").fetchall()
    r = np.array([x[0] for x in closed])
    marks = {}
    out = []
    for p in rows:
        if p["coin"] not in marks:
            from .volume import last_price
            marks[p["coin"]] = last_price(con, p["coin"])
        mk, sgn = marks[p["coin"]], (1 if p["side"] == "LONG" else -1)
        out.append({**{k: p[k] for k in ("id", "ts", "opp_id", "address", "coin", "side", "entry_px", "stop_px", "target_px",
                                         "note", "status", "closed_ts", "exit_px", "result_pct")},
                    "context": json.loads(p["context"] or "{}"),
                    "lev": plan_leverage(abs(p["entry_px"] - p["stop_px"]) / p["entry_px"]) if p["stop_px"] and p["entry_px"] else None,
                    "now_pct": round((mk / p["entry_px"] - 1) * 100 * sgn, 2) if p["status"] == "open" and mk and p["entry_px"] else None})
    return {"closed": len(r), "open": int(sum(1 for p in rows if p["status"] == "open")),
            "profitable": float((r > 0).mean()) if len(r) else None, "avg_pct": float(r.mean()) if len(r) else None,
            "sum_pct": float(r.sum()) if len(r) else None, "items": out, "insights": paper_insights(con)}


def paper_insights(con, min_closed=4):
    """What your winning paper trades had that the losers didn't: the same measures, averaged over each group.
    ponytail: plain averages, no significance test; meaningful once there are a few dozen closed trades."""
    rows = [(r[0], json.loads(r[1] or "{}")) for r in con.execute(
        "SELECT result_pct, context FROM paper_trades WHERE status='closed' AND result_pct IS NOT NULL")]
    if len(rows) < min_closed:
        return None
    measures = {
        "Score when taken": lambda c: c.get("score"),
        "Live signs agreeing (net)": lambda c: ((c.get("factors") if (c.get("factors") or {}).get("factors") else c.get("factors_at_signal")) or {}).get("net"),
        "Minutes after the signal": lambda c: c.get("minutes_after_signal"),
        "Price already moved their way (%)": lambda c: c.get("move_pct_at_take"),
        "Coin's 1h change (%)": lambda c: (c.get("market") or {}).get("ch1h"),
        "Open interest 1h change (%)": lambda c: (c.get("market") or {}).get("oi_ch1h"),
        "Funding (% a year)": lambda c: (c.get("market") or {}).get("funding_apr"),
        "A backtested setup fired": lambda c: (1.0 if (c.get("setup") or {}).get("fires") else 0.0) if c.get("setup") is not None else None,
    }

    def avg(vals):
        v = [float(x) for x in vals if x is not None]
        return (round(sum(v) / len(v), 2), len(v)) if v else (None, 0)
    win, lose = [c for p, c in rows if p > 0], [c for p, c in rows if p <= 0]
    out = []
    for name, f in measures.items():
        (w, nw), (l, nl) = avg(f(c) for c in win), avg(f(c) for c in lose)
        if nw or nl:
            out.append({"measure": name, "winners": w, "losers": l})
    groups = []
    for key, label in (("kind", "Source"), ("regime", "Market regime")):
        by = {}
        for p, c in rows:
            by.setdefault(c.get(key) or "unknown", []).append(p)
        groups.append({"by": label, "rows": [{"value": k, "n": len(v), "won": round(sum(1 for x in v if x > 0) / len(v), 2),
                                              "avg_pct": round(sum(v) / len(v), 2)} for k, v in sorted(by.items())]})
    return {"winners": len(win), "losers": len(lose), "measures": out, "groups": groups}


def close(con, cfg, address, coin, exit_px):
    rows = con.execute("SELECT * FROM opportunities WHERE address=? AND coin=? AND status='open'",
                       (address, coin)).fetchall()
    for r in rows:
        _close_paper(con, r["id"], exit_px)
        res = None
        if exit_px and r["entry_px"]:
            res = (exit_px / r["entry_px"] - 1) * 100 * (1 if r["side"] == "LONG" else -1)
        con.execute("UPDATE opportunities SET status='closed', closed_ts=?, exit_px=?, result_pct=? WHERE id=?",
                    (now_ms(), exit_px, res, r["id"]))
        con.commit()
        d = json.loads(r["details"] or "{}")
        if res is not None:
            res = copy_pct({**dict(r), "status": "closed", "exit_px": exit_px})  # what you got, not the trader
        if d.get("whatsapp"):
            notify.whatsapp(f"EdgeLab EXIT: {_nm(con, address)} closed {r['side']} {coin}"
                            + (f" at {_px(exit_px)}, {res:+.2f}% copied from the alert, after fees" if res is not None else ""), force=True)
        if r["pushed"] and cfg["opportunities"]["exit_alerts"]:
            hrs = (now_ms() - r["ts"]) / HOUR
            notify.send(f"EXIT {r['side']} {coin}",
                        f"{_nm(con, address)} closed {r['side']} {coin}"
                        + (f" at {_px(exit_px)}, {res:+.2f}% copied from the alert, after fees" if res is not None else "")
                        + f" after {hrs:.1f}h.")


def track_record(con):
    """How EdgeLab's own alerts have done, graded as a copier gets it (alert price -> trader exit, after fees); the trader's own move is kept for contrast."""
    closed = con.execute("SELECT * FROM opportunities WHERE status='closed' AND exit_px IS NOT NULL").fetchall()

    def stats(sel):
        r = np.array([copy_pct(x) for x in sel])
        t = np.array([x["result_pct"] for x in sel if x["result_pct"] is not None])
        return {"closed": len(r), "profitable": float((r > 0).mean()) if len(r) else None,
                "avg_pct": float(r.mean()) if len(r) else None,
                "trader_avg_pct": float(t.mean()) if len(t) else None}
    out = {"alerted": stats([x for x in closed if x["pushed"]]), "all": stats(closed)}
    # by score band, so you can see which scores are worth acting on
    out["by_score"] = [{"band": f"{lo}-{min(hi, 100)}", **stats([x for x in closed if lo <= x["score"] < hi])}
                       for lo, hi in ((0, 50), (50, 65), (65, 80), (80, 101))]
    out["paused"] = [s for s in ("LONG", "SHORT") if (g := copy_gate(con, s)) and g[1] <= 0]
    out["open"] = con.execute("SELECT COUNT(*) FROM opportunities WHERE status='open'").fetchone()[0]
    return out


def rescore_open(con, cfg):
    """Once after a scoring change: give open signals today's score, so the list never mixes two scales."""
    from .db import kv_get, kv_set
    from .volume import HELD_UP, _price
    if kv_get(con, "rescored") == "copy-record-v1":
        return 0
    n = 0
    for r in con.execute("SELECT * FROM opportunities WHERE status='open'").fetchall():
        d = json.loads(r["details"] or "{}")
        if r["address"].startswith("pattern:"):
            name = r["address"][8:]
            sc = 70 if name in HELD_UP and d.get("regime") in HELD_UP[name] else 45
        else:
            res = score_opportunity(con, cfg, r["address"], r["coin"], r["side"], r["entry_px"], r["notional"],
                                    d.get("alert_px") or _price(con, r["coin"], None, max_age_ms=5 * 60_000))
            sc = res["score"]
            d["checks"] = res["checks"]
            con.execute("UPDATE opportunities SET details=? WHERE id=?", (json.dumps(d, default=str), r["id"]))
        con.execute("UPDATE opportunities SET score=? WHERE id=?", (sc, r["id"]))
        n += 1
    con.commit()
    kv_set(con, "rescored", "copy-record-v1")
    return n
