"""High-level jobs shared by the CLI, the daemon, and the MCP server. Every job is
timed and written to the runs table so the tool has a record of its own activity."""
import json
import logging
import time

from . import config, features, ingest, patterns, scoring, trades, volume
from .db import connect, event, journal, kv_get, kv_set, log_run
from .hl_client import HLClient

log = logging.getLogger("edgelab.pipeline")


LABELS = {
    "discover": "Checking the Hyperliquid leaderboard for new traders",
    "backfill": "Downloading trade history",
    "market": "Updating prices and funding rates",
    "rebuild": "Re-scoring every trader",
    "mine": "Searching for setups that beat the market",
    "verify_fills": "Checking a wallet's history for gaps",
}


def _summary(con, job, res):
    """One calm sentence per finished job for the Activity feed."""
    if not isinstance(res, dict) or res.get("error"):
        return f"{LABELS.get(job, job)} failed: {res.get('error') if isinstance(res, dict) else res}"
    if job == "discover":
        return (f"Leaderboard checked: {res.get('tracked_from_leaderboard', 0)} traders shortlisted, "
                f"{res.get('consistent', 0)} of them profitable in every time window and downloaded first "
                f"({res.get('skipped_market_makers', 0)} market makers skipped), "
                f"{res.get('promoted', 0)} active wallets added from live trading.")
    if job == "backfill":
        return f"Downloaded history for {res.get('traders', 0)} traders ({res.get('new_fills', 0):,} new fills)."
    if job == "rebuild":
        tiers = res.get("scores", {}).get("tiers", {})
        v = tiers.get("verified", 0)
        prev = kv_get(con, "verified_count", 0)
        kv_set(con, "verified_count", v)
        delta = f" ({'+' if v >= prev else ''}{v - prev} since last check)" if prev != v else ""
        return f"Scored {res.get('scores', {}).get('scored', 0)} traders: {v} verified{delta}."
    if job == "mine":
        if "status" in res:
            return f"Setup search skipped: {res['status']} ({res.get('verified_trades', 0)} trades so far)."
        return (f"Setup search: {res.get('independent_edges', 0)} validated setups after testing "
                f"{res.get('tests_run', 0)} combinations.")
    if job == "volume_scan" and (res.get("alerts") or res.get("signals")):
        return (f"Volume scan: {len(res['signals'])} setups matched the last candle, "
                f"{len(res['alerts'])} listed as opportunities, {res.get('closed', 0)} signals closed.")
    return None


def _run(job, fn, *a, **kw):
    con = connect()
    t0 = time.time()
    quiet = job in ("snapshot", "positions", "rebuild_incremental", "volume_scan")
    if not quiet:
        kv_set(con, "now", {"job": job, "label": LABELS.get(job, job), "since": time.time()})
    try:
        res = fn(con, *a, **kw)
        if res != {"skipped": True}:
            log_run(con, job, "ok", time.time() - t0, res)
        if not quiet:
            text = _summary(con, job, res)
            if text:
                event(con, "system", text)
        return res
    except Exception as e:
        log_run(con, job, "error", time.time() - t0, str(e))
        log.exception("job %s failed", job)
        if not quiet:
            event(con, "system", f"{LABELS.get(job, job)} failed: {e}")
        return {"error": str(e)}
    finally:
        if not quiet:
            kv_set(con, "now", None)
            kv_set(con, "progress", None)
        con.close()


def job_discover():
    cfg = config.load()
    def f(con):
        from . import binance
        out = {"binance": binance.refresh(con)}
        out.update(ingest.refresh_leaderboard(con, HLClient(cfg), cfg))
        out.update(ingest.promote_live_wallets(con, cfg))
        return out
    return _run("discover", f)


def job_backfill(limit=None, addresses=None):
    cfg = config.load()
    return _run("backfill", lambda con: ingest.backfill(con, HLClient(cfg), cfg, limit, addresses))


def job_market(coins=None):
    cfg = config.load()
    def f(con):
        return ingest.refresh_market(con, HLClient(cfg), cfg, coins)
    return _run("market", f)


def job_volume_scan():
    cfg = config.load()
    return _run("volume_scan", lambda con: volume.job(con, HLClient(cfg, high_priority=True), cfg))


def volume_backtest(pattern, params=None, days=None):
    con = connect()
    try:
        return volume.backtest(con, pattern, params, days)
    finally:
        con.close()


def volume_compound(pattern, params=None, risk_pct=10.0, leverage=5.0, week_days=7, start=10.0):
    con = connect()
    try:
        return volume.compound(con, pattern, params, risk_pct, leverage, week_days, start)
    finally:
        con.close()


def job_snapshot():
    cfg = config.load()
    return _run("snapshot", lambda con: ingest.snapshot_ctx(con, HLClient(cfg), cfg))


def job_verify_fills(address, days=None):
    cfg = config.load()
    return _run("verify_fills", lambda con: ingest.verify_fills(con, HLClient(cfg), cfg, address, days))




import threading as _th
REBUILD_LOCK = _th.Lock()   # the hourly pass and the history worker never score at the same time


def job_rebuild_incremental(addresses):
    """Rebuild only the given traders' trades, label only new trades, then re-score everyone."""
    cfg = config.load()
    def f(con):
        from . import opportunities
        with REBUILD_LOCK:
            out = {"trades": trades.rebuild_trades(con, addresses)}
            out["features"] = features.rebuild_features(con, only_missing=True, copy_delay_min=cfg["patterns"]["copy_delay_minutes"])
            out["scores"] = scoring.score_traders(con, cfg)
            out["autowatch"] = opportunities.refresh_autowatch(con, cfg)
        return out
    return _run("rebuild_incremental", f)


def job_rebuild(addresses=None, full=None):
    """Hourly re-score. Rebuilding every trade gives each one a new id, which forces re-labeling all of them from the
    1m candle history: gigabytes of reads that slowed the dashboard for minutes every hour. So the hourly pass rebuilds
    only traders whose fills changed since the last pass (new trades get labeled), and everything once a day."""
    cfg = config.load()
    def f(con):
        from . import opportunities
        from .db import kv_get, kv_set, now_ms
        started = now_ms()
        last = kv_get(con, "rebuild_at") or 0
        is_full = full if full is not None else (addresses is None and started - (kv_get(con, "rebuild_full_at") or 0) > 86_400_000)
        todo = addresses if addresses is not None or is_full else \
            [r[0] for r in con.execute("SELECT address FROM traders WHERE last_backfill>=?", (last,))]
        with REBUILD_LOCK:
            out = {"full": is_full, "trades": trades.rebuild_trades(con, todo) if todo is None or todo else {"traders": 0}}
            out["features"] = features.rebuild_features(con, only_missing=not is_full, copy_delay_min=cfg["patterns"]["copy_delay_minutes"])
            out["scores"] = scoring.score_traders(con, cfg)
            out["autowatch"] = opportunities.refresh_autowatch(con, cfg)
        kv_set(con, "rebuild_at", started)
        if is_full:
            kv_set(con, "rebuild_full_at", started)
        return out
    return _run("rebuild", f)


def job_mine():
    cfg = config.load()
    def f(con):
        out = patterns.mine(con, cfg)
        out["decay"] = patterns.check_decay(con, cfg)
        out["volume"] = volume.mine(con, cfg)
        act = [p["pattern"] for p in out["volume"].get("patterns", []) if p["status"] == "active"]
        event(con, "system", f"Volume setups re-measured on {out['volume'].get('coins', 0)} coins, "
                             f"{out['volume'].get('tests', 0)} parameter combinations: "
                             + (f"active: {', '.join(act)}." if act else "none active yet."))
        return out
    return _run("mine", f)


# ------------------------------------------------------------------ reports
def status():
    con = connect()
    q = lambda s: con.execute(s).fetchone()[0]
    out = {
        "traders_tracked": q("SELECT COUNT(*) FROM traders"),
        "fills": q("SELECT COUNT(*) FROM fills"),
        "trades": q("SELECT COUNT(*) FROM trades"),
        "tiers": {r[0]: r[1] for r in con.execute("SELECT tier, COUNT(*) FROM trader_scores GROUP BY tier")},
        "patterns": {r[0]: r[1] for r in con.execute("SELECT status, COUNT(*) FROM patterns GROUP BY status")},
        "live_wallets_seen": q("SELECT COUNT(*) FROM seen_wallets"),
        "coins_with_candles": q("SELECT COUNT(DISTINCT coin) FROM candles"),
        "recent_runs": [dict(r) for r in con.execute(
            "SELECT datetime(ts/1000,'unixepoch') at, job, status, seconds FROM runs ORDER BY id DESC LIMIT 8")],
    }
    from .db import kv_get
    out["daemon_heartbeat"] = kv_get(con, "daemon_heartbeat")
    con.close()
    return out


def list_traders(tier="verified", limit=25, order_by="expectancy"):
    if order_by not in ("expectancy", "win_rate", "n_trades", "profit_factor", "q_value"):
        order_by = "expectancy"
    con = connect()
    rows = con.execute(f"""SELECT s.address, t.display_name, s.tier, s.n_trades, ROUND(s.win_rate,3) win_rate,
                           ROUND(s.expectancy*100,4) expectancy_pct, ROUND(s.profit_factor,2) profit_factor,
                           ROUND(s.q_value,4) q_value FROM trader_scores s LEFT JOIN traders t USING(address)
                           WHERE (?='all' OR s.tier=?) ORDER BY s.{order_by} DESC LIMIT ?""",
                       (tier, tier, limit)).fetchall()
    con.close()
    return [dict(r) for r in rows]


def trader_report(address):
    con = connect()
    r = con.execute("SELECT * FROM trader_scores WHERE address=?", (address.lower(),)).fetchone()
    t = con.execute("SELECT * FROM traders WHERE address=?", (address.lower(),)).fetchone()
    con.close()
    if not r:
        return {"error": "no score for this address (backfill + rebuild first)"}
    return {"address": r["address"], "name": t["display_name"] if t else None, "tier": r["tier"],
            "metrics": json.loads(r["metrics_json"]), "reasons": json.loads(r["reasons"])}


def list_patterns(status="active", limit=20):
    con = connect()
    rows = con.execute("""SELECT id, notes description, status, ROUND(score,4) holdout_ci_lo_pct, n_trials,
                          disc_json, hold_json, fwd_json FROM patterns WHERE (?='all' OR status=?)
                          ORDER BY score DESC LIMIT ?""", (status, status, limit)).fetchall()
    con.close()
    out = []
    for r in rows:
        d = dict(r)
        for k in ("disc_json", "hold_json", "fwd_json"):
            d[k.replace("_json", "")] = json.loads(d.pop(k)) if d[k] else None
        out.append(d)
    return out


def memory_add(kind, title, body, tags=""):
    con = connect()
    journal(con, kind, title, body, tags)
    con.close()
    return {"ok": True}


def memory_search(query="", kind=None, limit=20):
    con = connect()
    rows = con.execute("""SELECT id, datetime(ts/1000,'unixepoch') at, kind, title, body, tags FROM journal
                          WHERE (title LIKE ? OR body LIKE ? OR tags LIKE ?) AND (? IS NULL OR kind=?)
                          ORDER BY id DESC LIMIT ?""",
                       (f"%{query}%", f"%{query}%", f"%{query}%", kind, kind, limit)).fetchall()
    con.close()
    return [dict(r) for r in rows]


def sql_query(sql, limit=200):
    s = sql.strip().rstrip(";")
    if not s.lower().startswith(("select", "with")):
        return {"error": "read-only: only SELECT / WITH queries are allowed"}
    con = connect(readonly=True)
    try:
        cur = con.execute(s)
        cols = [c[0] for c in cur.description]
        rows = cur.fetchmany(limit)
        return {"columns": cols, "rows": [list(r) for r in rows], "truncated_at": limit}
    except Exception as e:
        return {"error": str(e)}
    finally:
        con.close()
