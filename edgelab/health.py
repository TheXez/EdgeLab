"""Health report: where traders drop out of the funnel and why, so a stalled run is diagnosable
at a glance (dashboard Activity tab, `EdgeLab.exe health`, or the `health` tool in Claude)."""
import json
import time
from collections import Counter

from .db import kv_get, now_ms

CATEGORIES = [
    ("trades over", "Not enough trades or history yet"),
    ("gaps", "Gaps in their fill history"),
    ("reconstruction", "Rebuilt profit doesn't match the exchange"),
    ("market-maker", "Market maker / high-frequency"),
    ("martingale", "Averages down with small wins (martingale)"),
    ("breakeven", "Win rate too close to breakeven"),
    ("win rate", "Win rate too low"),
    ("expectancy", "Average return per trade too small"),
    ("profit factor", "Profit factor too low"),
    ("top-3", "Profit came from a few lucky trades"),
    ("holds losers", "Holds losing trades far longer than winners"),
    ("tail risk", "Worst loss far bigger than typical win"),
    ("significant", "Not statistically significant yet"),
    ("dollar", "Loses money in dollar terms"),
    ("both halves", "Edge faded in the recent half"),
]


def _category(reason):
    r = reason.lower()
    for key, label in CATEGORIES:
        if key in r:
            return label
    return "Other"


def report(con):
    q = lambda s, *a: con.execute(s, a).fetchone()[0]
    listed = q("SELECT COUNT(*) FROM traders")
    skipped = q("SELECT COUNT(*) FROM traders WHERE priority<0")
    consistent = q("SELECT COUNT(*) FROM traders WHERE priority>=10")
    downloaded = q("SELECT COUNT(*) FROM traders WHERE last_backfill>0 AND priority>=0")
    queue = q("SELECT COUNT(*) FROM traders WHERE last_backfill=0 AND priority>=0")
    with_trades = q("SELECT COUNT(DISTINCT address) FROM trades")
    tiers = {r[0]: r[1] for r in con.execute("SELECT tier, COUNT(*) FROM trader_scores GROUP BY tier")}
    reasons = Counter()
    for r in con.execute("SELECT reasons FROM trader_scores WHERE tier NOT IN ('verified')"):
        for cat in {_category(x) for x in json.loads(r[0] or "[]")}:
            reasons[cat] += 1
    live = kv_get(con, "live") or {}
    since = now_ms() - 24 * 3_600_000
    opp = {r[0]: r[1] for r in con.execute("SELECT tier, COUNT(*) FROM opportunities WHERE ts>? GROUP BY tier", (since,))}
    pushed = q("SELECT COUNT(*) FROM opportunities WHERE ts>? AND pushed=1", since)
    trade_events = q("SELECT COUNT(*) FROM events WHERE kind='trade' AND ts>?", since)
    autow = q("SELECT COUNT(*) FROM autowatch")
    errors = [r[0] for r in con.execute("SELECT detail FROM runs WHERE status='error' AND ts>? ORDER BY id DESC LIMIT 3", (since,))]
    mig = kv_get(con, "migration_v2")

    diag = []
    import os
    if os.environ.get("EDGELAB_NEEDS_REBUILD"):
        diag.append("An update is waiting that needs a rebuild: run build_exe.bat. The previous version is running until then.")
    active = downloaded + skipped
    if listed and downloaded < 0.6 * (listed - skipped):
        diag.append(f"Still downloading: {downloaded} of {listed - skipped} traders done, {queue} in the queue. "
                    "Verified traders mostly appear once this is well along.")
    if mig and mig.get("redownload"):
        diag.append(f"Storage was upgraded: {mig['redownload']} wallets with gaps in their history are being re-downloaded.")
    if reasons:
        top, n = reasons.most_common(1)[0]
        diag.append(f"Most common reason traders don't qualify: \"{top}\" ({n} traders).")
    if tiers.get("verified", 0) + tiers.get("promising", 0) == 0 and sum(tiers.values()) >= 50:
        diag.append("No verified or promising traders among 50+ scored. Check the reasons above; if one dominates, "
                    "that check may be too strict for this market.")
    if live.get("known_traders", 0) < 10:
        diag.append(f"The live scan only knows {live.get('known_traders', 0)} good traders, so few of the market's trades can match. "
                    "This grows as traders get scored.")
    if not sum(opp.values()) and autow:
        diag.append(f"No opportunities in 24h while watching {autow} traders: they haven't opened new positions on Binance-listed coins.")
    if errors:
        diag.append("Recent job errors: " + "; ".join(e[:120] for e in errors))
    if not diag:
        diag.append("Everything looks healthy.")
    return {
        "funnel": [("On the list", listed), ("Skipped as market makers", skipped),
                   ("Profitable in every window (downloaded first)", consistent),
                   ("History downloaded", downloaded), ("Have trades on Binance coins", with_trades),
                   ("Scored", sum(tiers.values())), ("Promising", tiers.get("promising", 0)),
                   ("Verified", tiers.get("verified", 0)), ("Watched automatically", autow)],
        "tiers": tiers, "why_not_qualified": reasons.most_common(10),
        "live": {"coins": live.get("coins"), "trades_per_min": live.get("trades_per_min"),
                 "known_traders": live.get("known_traders"), "active_known_10m": live.get("active_known_10m")},
        "last_24h": {"trade_alerts": trade_events, "opportunities": opp, "alerts_sent": pushed},
        "diagnosis": diag, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "database": _db_info()}


def _db_info():
    from .db import db_path
    p = db_path()
    return {"path": p.name, "mb": round(p.stat().st_size / 1048576, 1) if p.exists() else 0}
