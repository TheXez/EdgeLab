"""Local dashboard: a small web server on 127.0.0.1 (your PC only) serving one page plus a
JSON API. Runs inside the daemon. Actions require a per-session token embedded in the page,
so other websites can't trigger them."""
import gzip
import hmac
import json
import re
import logging
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import numpy as np

from . import binance, config, pipeline, tracker
from .db import connect, kv_get

log = logging.getLogger("edgelab.dashboard")
TOKEN = secrets.token_urlsafe(24)


def _j(v):
    return None if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))) else v


def clean(o):
    """Browsers reject NaN/Infinity in JSON (e.g. profit factor of a trader with no losses)."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        f = float(o)
        return None if f != f or f in (float("inf"), float("-inf")) else f
    if isinstance(o, np.integer):
        return int(o)
    return o


def changelog_html():
    """edgelab/CHANGELOG.md as an HTML fragment: headings, bullets, paragraphs, **bold** and `code`, nothing more."""
    import html, re
    from pathlib import Path
    md = Path(__file__).with_name("CHANGELOG.md").read_text(encoding="utf-8")

    def inline(t):
        t = html.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", lambda m: "<b>" + m.group(1) + "</b>", t)
        return re.sub(r"`([^`]+)`", lambda m: "<code>" + m.group(1) + "</code>", t)
    out, para, in_list = [], [], False

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>"); para.clear()
    for line in md.splitlines():
        if line.startswith("- "):
            flush()
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append("<li>" + inline(line[2:]) + "</li>"); continue
        if in_list:
            out.append("</ul>"); in_list = False
        if line.startswith("#"):
            flush()
            level = 1 if line.startswith("# ") else 2
            out.append(f"<h{level}>" + inline(line.lstrip("#").strip()) + f"</h{level}>")
        elif line.strip():
            para.append(line.strip())
        else:
            flush()
    flush()
    if in_list:
        out.append("</ul>")
    ver = __import__("edgelab").__version__
    return "".join(out).replace(f"<h2>{ver} ", f'<h2>{ver} <span class="now">running now</span> ', 1)


CHANGELOG_CSS = """.clog{max-width:760px}.clog h1{font-size:22px;margin:4px 0 6px}
.clog h2{font-size:17px;margin:26px 0 8px;padding-top:16px;border-top:1px solid var(--line)}
.clog p{color:var(--muted);margin:6px 0}.clog li{margin:6px 0}.clog ul{padding-left:20px}
.clog code{background:var(--raise,var(--panel));padding:1px 5px;border-radius:4px;font-size:14px}
.clog .now{display:inline-block;margin:0 4px;font-size:12px;padding:2px 8px;border:1px solid var(--long,var(--up));color:var(--long,var(--up));border-radius:99px;vertical-align:middle;font-weight:600}"""


def changelog_page():
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>EdgeLab changelog</title><style>
:root{{--ink:#15171A;--raise:#1C1F24;--line:#2E333B;--text:#E6E8EB;--muted:#9AA1AB;--long:#6DBA95;--focus:#8FA7C4;color-scheme:dark}}
body{{margin:0;background:var(--ink);color:var(--text);font:16px/1.6 system-ui,"Segoe UI",sans-serif}}
main{{max-width:760px;margin:0 auto;padding:28px max(16px,env(safe-area-inset-right)) 60px max(16px,env(safe-area-inset-left))}}
a{{color:var(--focus)}}{CHANGELOG_CSS}</style></head><body><main class="clog"><a href="./">← Back to EdgeLab</a>
{changelog_html()}</main></body></html>"""


def _data_bytes():
    from .db import db_path
    p = db_path()
    return sum(f.stat().st_size for f in (p, p.with_name(p.name + "-wal")) if f.exists())


def overview(con):
    q = lambda s: con.execute(s).fetchone()[0]
    hb = kv_get(con, "daemon_heartbeat")
    now = kv_get(con, "now")
    return {
        "running": bool(hb) and (time.time() - time.mktime(time.strptime(hb["at"], "%Y-%m-%d %H:%M:%S"))) < 90,
        "now": now["label"] if now else None, "progress": kv_get(con, "progress"),
        "traders": q("SELECT COUNT(*) FROM traders"),
        "scored": q("SELECT COUNT(*) FROM trader_scores"),
        "verified": q("SELECT COUNT(*) FROM trader_scores WHERE tier='verified'"),
        "following": q("SELECT COUNT(*) FROM watchlist"),
        "autowatch": q("SELECT COUNT(*) FROM autowatch"),
        "autowatch_verified": q("SELECT COUNT(*) FROM autowatch WHERE tier='verified'"),
        "telegram": bool(config.load()["notify"].get("telegram_chat_id")),
        "live": kv_get(con, "live"),
        "history": kv_get(con, "history"),
        "provider": "GoldRush" if config.load().get("goldrush") else "Hyperliquid public API",
        "claude": bool(config.load().get("claude", {}).get("api_key")),
        "version": __import__("edgelab").__version__,
        "needs_rebuild": bool(__import__("os").environ.get("EDGELAB_NEEDS_REBUILD")),
        "setups": q("SELECT COUNT(*) FROM patterns WHERE status='active'"),
        "live_wallets": q("SELECT MAX(rowid) FROM seen_wallets") or 0,
        "binance_filter": q("SELECT COUNT(*) FROM binance_symbols") > 0,
        "since": q("SELECT MIN(ts) FROM runs"),
        "data_bytes": _data_bytes(),
    }


def traders(con, tier="verified", limit=200):
    rows = con.execute("""SELECT s.address, s.tier, s.metrics_json, s.reasons, t.display_name,
                          (w.address IS NOT NULL) following FROM trader_scores s
                          LEFT JOIN traders t USING(address) LEFT JOIN watchlist w USING(address)
                          WHERE (?='all' OR s.tier=?)""", (tier, tier)).fetchall()
    out = []
    for r in rows:
        m = json.loads(r["metrics_json"])
        out.append({"address": r["address"], "name": r["display_name"], "tier": r["tier"],
                    "following": bool(r["following"]),
                    "roi_month": m.get("roi_month_pct"), "roi_all": m.get("roi_allTime_pct"),
                    "win_rate": m.get("win_rate"), "breakeven": m.get("breakeven_win_rate"),
                    "payoff": m.get("payoff"), "dd_pct": m.get("max_drawdown_pct"),
                    "dd_usd": m.get("max_drawdown_usd"), "pnl": m.get("total_pnl_usd"),
                    "trades": m.get("n"), "per_day": m.get("trades_per_day"),
                    "hold_min": m.get("median_hold_min"), "account": m.get("account_value"),
                    "reasons": json.loads(r["reasons"] or "[]")})
    # Score: equal-weight percentile of ROI (month, else all-time), win rate, and low drawdown.
    def pct(vals, higher_better=True):
        v = np.array([np.nan if x is None else x for x in vals], dtype=float)
        ok = ~np.isnan(v)
        rk = np.full(len(v), np.nan)
        if ok.sum():
            order = v[ok].argsort().argsort() / max(ok.sum() - 1, 1)
            rk[ok] = order if higher_better else 1 - order
        return rk
    # ROI is Hyperliquid's account figure: on a small or emptied account a few dollars read as +20,000%, so it only
    # counts from $1,000 of account value. Win rate counts as its 95% lower bound, so 4 wins out of 4 doesn't top 95 of 100.
    from .stats import wilson_lb
    roi = [(t["roi_month"] if t["roi_month"] is not None else t["roi_all"]) if (t["account"] or 0) >= 1000 else None for t in out]
    wr = [wilson_lb((t["win_rate"] or 0) * (t["trades"] or 0), t["trades"] or 0) if t["trades"] else None for t in out]
    parts = np.vstack([pct(roi), pct(wr), pct([t["dd_pct"] for t in out], False)])
    score = np.nanmean(np.where(np.isnan(parts), 0.5, parts), axis=0) * 100 if out else []
    for t, sc in zip(out, score):
        t["score"] = round(float(sc))
    out.sort(key=lambda t: -t["score"])
    return [{k: _j(v) for k, v in t.items()} for t in out[:limit]]


_LIVE_CACHE = {}


def trader_live(address):
    """Live account straight from Hyperliquid (any wallet, followed or not), cached ~8 s."""
    a = address.lower()
    if not re.fullmatch(r"0x[0-9a-f]{40}", a):
        raise ValueError("not a wallet address")
    hit = _LIVE_CACHE.get(a)
    if hit and time.time() - hit[0] < 8:
        return hit[1]
    from .hl_client import HLClient
    st = HLClient(config.load(), high_priority=True).clearinghouse_state(a)
    ms = st.get("marginSummary") or {}
    out = {"fetched_at": time.time(), "account_value": float(ms.get("accountValue") or 0),
           "position_value": float(ms.get("totalNtlPos") or 0), "margin_used": float(ms.get("totalMarginUsed") or 0),
           "withdrawable": float(st.get("withdrawable") or 0), "positions": []}
    con = connect()
    smap = binance.symbol_map(con)
    con.close()
    for ap in st.get("assetPositions", []):
        p = ap.get("position", {})
        szi = float(p.get("szi") or 0)
        if not szi:
            continue
        val = float(p.get("positionValue") or 0)
        entry = float(p.get("entryPx") or 0)
        mark = val / abs(szi) if szi else None
        side = "LONG" if szi > 0 else "SHORT"
        liq = float(p["liquidationPx"]) if p.get("liquidationPx") else None
        out["positions"].append({
            "coin": p["coin"], "binance": binance.to_binance(p["coin"], smap), "side": side, "size": abs(szi),
            "value": val, "entry": entry, "mark": mark, "upnl": float(p.get("unrealizedPnl") or 0),
            "roe_pct": float(p.get("returnOnEquity") or 0) * 100,
            "move_pct": (mark / entry - 1) * 100 * (1 if side == "LONG" else -1) if mark and entry else None,
            "leverage": (p.get("leverage") or {}).get("value"), "liq": liq,
            "liq_dist_pct": abs(mark - liq) / mark * 100 if liq and mark else None,
            "funding_paid": -float((p.get("cumFunding") or {}).get("sinceOpen") or 0)})
    out["positions"].sort(key=lambda x: -x["value"])
    _LIVE_CACHE[a] = (time.time(), out)
    return out


def trader_breakdown(con, address):
    rows = con.execute("""SELECT t.coin, t.direction, t.ret, t.pnl - t.fees net, t.exit_time - t.entry_time hold, f.mae
                          FROM trades t LEFT JOIN trade_features f ON f.trade_id=t.id WHERE t.address=?""",
                       (address,)).fetchall()
    if not rows:
        return None
    by = {}
    for r in rows:
        b = by.setdefault(r["coin"], [])
        b.append(r)
    coins = []
    for c, rs in sorted(by.items(), key=lambda kv: -len(kv[1]))[:8]:
        rets = np.array([x["ret"] for x in rs])
        coins.append({"coin": c, "n": len(rs), "win_rate": float((rets > 0).mean()), "avg_pct": float(rets.mean() * 100),
                      "pnl": float(sum(x["net"] for x in rs))})
    sides = {}
    for d in ("long", "short"):
        rs = [x for x in rows if x["direction"] == d]
        if rs:
            rets = np.array([x["ret"] for x in rs])
            sides[d] = {"n": len(rs), "win_rate": float((rets > 0).mean()), "avg_pct": float(rets.mean() * 100),
                        "pnl": float(sum(x["net"] for x in rs))}
    wm = [x["mae"] for x in rows if x["ret"] > 0 and x["mae"] is not None]
    return {"coins": coins, "sides": sides,
            "winner_mae_median_pct": float(np.median(wm) * 100) if wm else None,
            "winner_mae_p80_pct": float(np.percentile(wm, 80) * 100) if wm else None,
            "median_hold_h": float(np.median([x["hold"] for x in rows]) / 3_600_000)}


def trader_detail(con, address):
    a = address.lower()
    rep = pipeline.trader_report(a)
    tr = con.execute("""SELECT coin, direction, entry_time, exit_time, entry_px, exit_px, entry_notional,
                        pnl - fees net, ret FROM trades WHERE address=? ORDER BY exit_time""", (a,)).fetchall()
    cum, curve = 0.0, []
    for r in tr:
        cum += r["net"]
        curve.append([r["exit_time"], round(cum, 2)])
    step = max(1, len(curve) // 300)
    smap = binance.symbol_map(con)
    recent = [{"coin": r["coin"], "binance": binance.to_binance(r["coin"], smap), "side": r["direction"],
               "opened": r["entry_time"], "closed": r["exit_time"], "entry": r["entry_px"],
               "exit": r["exit_px"], "size": r["entry_notional"], "pnl": r["net"], "ret": r["ret"]}
              for r in tr[-25:]][::-1]
    return {"report": rep, "curve": curve[::step] + (curve[-1:] if curve else []), "recent": recent,
            "breakdown": trader_breakdown(con, a),
            "positions": positions(con, a), "following": con.execute(
                "SELECT 1 FROM watchlist WHERE address=?", (a,)).fetchone() is not None}


def positions(con, address=None):
    smap = binance.symbol_map(con)
    q = """SELECT p.*, w.label FROM positions p LEFT JOIN watchlist w USING(address)"""
    rows = con.execute(q + (" WHERE p.address=?" if address else "") + " ORDER BY p.value DESC",
                       (address,) if address else ()).fetchall()
    return [{"address": r["address"], "label": r["label"], "coin": r["coin"],
             "binance": binance.to_binance(r["coin"], smap), "side": "LONG" if r["szi"] > 0 else "SHORT",
             "size": abs(r["szi"]), "value": r["value"], "entry": r["entry_px"], "mark": r["mark_px"],
             "move_since_entry_pct": _j(round(100 * (r["mark_px"] / r["entry_px"] - 1) * (1 if r["szi"] > 0 else -1), 2))
             if r["entry_px"] and r["mark_px"] else None,
             "upnl": r["upnl"], "leverage": r["leverage"], "liq": r["liq_px"], "updated": r["updated"]}
            for r in rows]


def watchlist(con):
    rows = con.execute("""SELECT w.address, w.label, w.added, a.account_value, s.tier, s.metrics_json
                          FROM watchlist w LEFT JOIN account_state a USING(address)
                          LEFT JOIN trader_scores s USING(address) ORDER BY w.added""").fetchall()
    out = []
    for i, r in enumerate(rows):
        m = json.loads(r["metrics_json"]) if r["metrics_json"] else {}
        out.append({"address": r["address"], "label": r["label"], "account_value": r["account_value"],
                    "tier": r["tier"], "win_rate": m.get("win_rate"), "roi_month": m.get("roi_month_pct"),
                    "live": i < 10})
    return {"traders": out, "positions": positions(con)}


def log_tail(n=300):
    """The last n lines of the daemon log: what EdgeLab is doing, exactly, for the live console."""
    from .config import DATA_DIR
    try:
        with open(DATA_DIR / "daemon.log", "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 262144))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    return lines[-n:]


def opportunities_view(con, limit=60):
    from .opportunities import track_record
    from . import volume
    rows = con.execute("SELECT * FROM opportunities ORDER BY status='open' DESC, id DESC LIMIT ?", (limit,)).fetchall()   # every open one, then the newest closed
    marks, checks, vols = {}, {}, {}
    try:
        kb = {r["name"]: (r["status"], json.loads(r["stats_json"]).get("params")) for r in
              con.execute("SELECT name, status, stats_json FROM volume_patterns") if r["status"] in ("active", "candidate")}
    except Exception:
        kb = {}
    from .opportunities import plan_leverage
    trader_lev = {(r[0], r[1]): r[2] for r in con.execute("SELECT address, coin, leverage FROM positions WHERE leverage > 0")}
    out = []
    for r in rows:
        setup = None
        det = json.loads(r["details"] or "{}")
        sp = (det.get("plan") or {}).get("stop_pct_from_now")
        tl = trader_lev.get((r["address"], r["coin"]))
        lev, lev_src = (round(tl), "trader") if tl else (plan_leverage(sp / 100 if sp else None), "plan")
        if kb and r["status"] == "open":
            try:
                setup = volume.setup_check(con, r["coin"], kb, checks)
            except Exception as e:
                log.debug("setup check %s: %s", r["coin"], e)
        if r["coin"] not in marks:
            marks[r["coin"]] = volume.last_price(con, r["coin"])
        mk = marks[r["coin"]]
        sign = 1 if r["side"] == "LONG" else -1
        out.append({"id": r["id"], "ts": r["ts"], "address": r["address"], "coin": r["coin"], "side": r["side"],
                    "entry": r["entry_px"], "notional": r["notional"], "score": r["score"], "tier": r["tier"],
                    "reasons": json.loads(r["reasons"]), "details": det,
                    "status": r["status"], "pushed": bool(r["pushed"]), "exit": r["exit_px"],
                    "result_pct": _j(r["result_pct"]), "setup": setup, "mark": mk, "lev": lev, "lev_src": lev_src if lev else None,
                    "vol24": (vols[r["coin"]] if r["coin"] in vols else vols.setdefault(r["coin"], volume.volume24(con, r["coin"])))
                             if r["status"] == "open" else None,
                    "now_pct": _j(round((mk / r["entry_px"] - 1) * 100 * sign, 2)) if mk and r["entry_px"] and r["status"] == "open" else None})
    from .opportunities import paper_record
    taken = {r[0] for r in con.execute("SELECT opp_id FROM paper_trades WHERE status='open'")}
    for x in out:
        x["taken"] = x["id"] in taken
    from .db import cached
    return {"items": out, "record": cached("track_record", 60, lambda: track_record(con)), "paper": paper_record(con)}


def markets(con):
    """Live market snapshot plus how watched traders are positioned in each coin."""
    snap = kv_get(con, "markets") or {"at": None, "coins": []}
    smap = binance.symbol_map(con)
    pos = con.execute("""SELECT p.coin, p.szi, p.value, p.address, s.tier FROM positions p
                         LEFT JOIN trader_scores s USING(address)""").fetchall()
    agg = {}
    for r in pos:
        a = agg.setdefault(r["coin"], {"long_n": 0, "short_n": 0, "long_usd": 0.0, "short_usd": 0.0, "holders": []})
        side = "long" if r["szi"] > 0 else "short"
        a[f"{side}_n"] += 1
        a[f"{side}_usd"] += r["value"] or 0
        a["holders"].append({"address": r["address"], "side": side.upper(), "usd": r["value"], "tier": r["tier"]})
    for c in snap["coins"]:
        c["binance"] = binance.to_binance(c["coin"], smap)
        c["smart_pos"] = agg.get(c["coin"], {"long_n": 0, "short_n": 0, "long_usd": 0, "short_usd": 0, "holders": []})
    return snap


def flow_view(con, window="5m"):
    """The Graph view: per-coin taker flow and volume spikes, and the observed rotation between coins,
    straight from the live MarketState (same process, fresh to the second). Exchanges don't report money
    moving from one coin to another; the rotation is what the stream's wallet addresses show (daemon.Rotation)."""
    from . import daemon
    m = daemon.MARKET
    if m is None:   # no live stream in this process (a dashboard on a copied database)
        return {"at": time.time(), "window": window, "live": False, "covered_min": 0, "coins": [], "spikes": [], "rotation": None}
    w = m.rotation.WINDOWS.get(window, 5)
    coins = m.flow(w)
    return {"at": time.time(), "window": window, "minutes": w, "live": True,
            "covered_min": round(min(w, (time.time() - m.started) / 60), 1),
            "coins": coins, "spikes": [list(e) for e in list(m.spike_log)[-60:]], "rotation": m.rotation.view(window)}


def coin_check(con, coin):
    """EdgeLab's current verdict for a long and a short in this coin (pattern engine)."""
    from . import features, patterns
    cfg = config.load()
    ctx = features.current_context(con, coin)
    out = {"context": {k: v for k, v in ctx.items() if k not in ("coin", "as_of")}}
    for d in ("long", "short"):
        r = patterns.check_setup(con, cfg, coin, d, ctx)
        e = r["verified_traders_in_context"]
        out[d] = {"verdict": r["verdict"], "n": e.get("n", 0), "win_rate": e.get("win_rate"),
                  "raw_pct": e.get("expectancy_pct"), "excess_pct": e.get("excess_pct"),
                  "patterns": [m["pattern"] for m in r["matched_patterns"]]}
    return out


def events(con, kind, since=0, limit=60):
    rows = con.execute("SELECT id, ts, address, coin, text, data FROM events WHERE kind=? AND id>? "
                       "ORDER BY id DESC LIMIT ?", (kind, since, limit)).fetchall()
    return [{"id": r["id"], "ts": r["ts"], "address": r["address"], "coin": r["coin"], "text": r["text"],
             "data": json.loads(r["data"]) if r["data"] else None} for r in rows]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(clean(body), default=str, allow_nan=False).encode()
        gz = len(data) > 1400 and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gz:
            data = gzip.compress(data, 5)
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if gz:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            from .dashboard_html import PAGE
            return self._send(200, PAGE.replace("__TOKEN__", TOKEN).encode(), "text/html; charset=utf-8")
        if u.path == "/changelog":
            return self._send(200, changelog_page().encode(), "text/html; charset=utf-8")
        if u.path == "/deck":
            from .deck_html import PAGE as DECK
            return self._send(200, DECK.replace("__TOKEN__", TOKEN).encode(), "text/html; charset=utf-8")
        if u.path == "/api/ping":
            return self._send(200, b"{}")
        con = connect()
        held, t0 = False, time.time()
        try:
            if u.path in ("/api/backtest", "/api/compound", "/api/screen", "/api/research", "/api/research_trades"):   # each rebuilds every coin's features
                if not HEAVY.acquire(blocking=False):
                    return self._send(429, {"error": "Another backtest is running. Try again in a moment."})
                held = True
            if u.path == "/api/overview":
                return self._send(200, overview(con))
            if u.path == "/api/traders":
                return self._send(200, traders(con, q.get("tier", "verified")))
            if u.path == "/api/trader":
                return self._send(200, trader_detail(con, q["address"]))
            if u.path == "/api/trader_live":
                try:
                    return self._send(200, trader_live(q["address"]))
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
                except Exception as e:
                    return self._send(502, {"error": f"Couldn't reach Hyperliquid: {e}"})
            if u.path == "/api/nicknames":
                from .names import all_names
                return self._send(200, all_names(con))
            if u.path == "/api/health":
                from . import health
                return self._send(200, health.report(con))
            if u.path == "/api/markets":
                return self._send(200, markets(con))
            if u.path == "/api/flow":
                return self._send(200, flow_view(con, q.get("window", "5m")))
            if u.path == "/api/coin_check":
                return self._send(200, coin_check(con, q["coin"]))
            if u.path == "/api/log":
                return self._send(200, log_tail(int(q.get("n", 300))))
            if u.path == "/api/showcase":
                from . import volume
                return self._send(200, volume.showcase(con, q.get("pattern")) or {})
            if u.path == "/api/changelog":
                return self._send(200, {"html": "<style>" + CHANGELOG_CSS + "</style>" + changelog_html()})
            if u.path == "/api/lab":
                from . import volume
                return self._send(200, volume.lab(con))
            if u.path == "/api/backtest":
                from . import volume
                params = {k: float(q[k]) for k in ("ratio", "z", "stop", "target") if q.get(k)}
                if q.get("hold"):
                    params["hold"] = int(q["hold"])
                r = volume.backtest(con, q["pattern"], params, int(q["days"]) if q.get("days") else None)
                return self._send(200, r)
            if u.path == "/api/compound":
                from . import volume
                params = {k: float(q[k]) for k in ("ratio", "z", "stop", "target") if q.get(k)}
                if q.get("hold"):
                    params["hold"] = int(q["hold"])
                return self._send(200, volume.compound(con, q["pattern"], params, float(q.get("risk", 10)),
                                                       float(q.get("leverage", 5)), int(q.get("week", 7)), float(q.get("start", 10))))
            if u.path == "/api/screen":
                from . import volume
                r = volume.screen(con, json.loads(q["cond"]), q.get("side", "LONG"), int(q.get("hold", 16)),
                                  float(q.get("stop", 5)), float(q.get("target", 0)), int(q["days"]) if q.get("days") else None)
                return self._send(200, r)
            if u.path == "/api/volume24":
                from . import volume
                return self._send(200, volume.volume24(con, q["coin"]) or {})
            if u.path == "/api/chart":
                from . import volume
                from .db import cached
                args = (q["coin"], min(int(q.get("days", 2)), 60), q.get("tf", "15m"),
                        int(q["since"]) if q.get("since") else None, int(q["until"]) if q.get("until") else None)
                if args[3] is None:   # a first load, not a poll for the newest bars
                    return self._send(200, cached(("chart",) + args, 10, lambda: volume.chart(con, *args)))
                return self._send(200, volume.chart(con, *args))
            if u.path == "/api/research":   # every closed signal with its conditions; heavy, one at a time
                from . import signals
                return self._send(200, signals.research(con))
            if u.path == "/api/research_trades":
                from . import signals
                return self._send(200, signals.research_trades(con, min(int(q.get("sample", 30000)), 100000)))
            if u.path == "/api/signals":
                from . import signals
                return self._send(200, signals.feed(con))
            if u.path == "/api/opportunities":
                return self._send(200, opportunities_view(con))
            if u.path == "/api/watchlist":
                return self._send(200, watchlist(con))
            if u.path == "/api/events":
                return self._send(200, events(con, q.get("kind", "trade"), int(q.get("since", 0))))
            return self._send(404, {"error": "not found"})
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            return   # the browser left before the answer was sent
        except ValueError as e:   # bad input, e.g. an unknown screener condition: our own message
            return self._send(400, {"error": str(e)})
        except Exception:
            log.exception("api error")
            return self._send(500, {"error": "Something went wrong on the server; details are in the log."})
        finally:
            con.close()
            if held:
                HEAVY.release()
            if time.time() - t0 > 1.5:   # for health checks: which requests are slow, and when
                log.warning("slow request %s %.1fs", self.path[:120], time.time() - t0)

    def do_POST(self):
        if not hmac.compare_digest(self.headers.get("X-Token") or "", TOKEN):
            return self._send(403, {"error": "Reload the page to continue."})
        n = int(self.headers.get("Content-Length") or 0)
        if n > 65536:
            return self._send(413, {"error": "Request too large."})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "Bad request."})
        if not isinstance(body, dict):
            return self._send(400, {"error": "Bad request."})
        con = connect()
        try:
            if self.path == "/api/follow":
                return self._send(200, tracker.watch(con, body["address"], body.get("label") or None))
            if self.path == "/api/unfollow":
                return self._send(200, tracker.unwatch(con, body["address"]))
            if self.path == "/api/nickname":
                from .names import set_name
                return self._send(200, set_name(con, body["address"], body.get("name", "")))
            if self.path == "/api/take":
                from . import opportunities as O
                try:
                    return self._send(200, O.take(con, int(body["id"]), body.get("note", "")))
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
            if self.path == "/api/ask_claude":
                from . import claude_ai, opportunities as O
                pkg = O.package(con, int(body["id"]))
                text, err = claude_ai.ask(pkg, force=True)
                if text:
                    r = con.execute("SELECT details FROM opportunities WHERE id=?", (int(body["id"]),)).fetchone()
                    d = json.loads(r["details"] or "{}")
                    d["claude"], d["claude_error"] = text, None
                    con.execute("UPDATE opportunities SET details=? WHERE id=?", (json.dumps(d, default=str), int(body["id"])))
                    con.commit()
                return self._send(200 if text else 400, {"text": text, "error": err})
            return self._send(404, {"error": "not found"})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception:
            log.exception("api error")
            return self._send(500, {"error": "Something went wrong on the server; details are in the log."})
        finally:
            con.close()


_SERVER = None
HEAVY = threading.Semaphore(1)


def serve_in_thread(port=8765):
    """Start once per process; an engine restart (tray, crash recovery) reuses the running server."""
    global _SERVER
    if _SERVER is not None:
        return _SERVER
    srv = _SERVER = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log.info("dashboard at http://127.0.0.1:%s", port)
    return srv
