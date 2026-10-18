"""MCP server exposing EdgeLab to Claude (Claude Desktop / Claude Code), over stdio.
Nothing here can place trades or touch keys. Heavy jobs are capped so tool calls return."""
import json
import logging
import subprocess
import sys

from . import config, features, patterns, pipeline
from .daemon import PID_FILE, is_running
from .db import DATA_DIR, connect, journal

logging.basicConfig(level=logging.WARNING, stream=sys.stderr)  # never log to stdout (stdio transport)

INSTRUCTIONS = """EdgeLab: a local, read-only research tool that tracks Hyperliquid perp traders, verifies
statistical skill, mines context patterns from verified traders, and validates them on holdout data.
Typical loop: status -> discover_traders -> backfill -> refresh_market -> rebuild -> mine_patterns ->
list_patterns / check_setup. For copy-trading: ranked_traders -> trader_report -> follow_trader -> following.
Analysis is limited to coins listed as Binance USDT-M perpetuals. Use memory_add to record hypotheses and conclusions, and memory_search
before repeating an experiment. Be honest about sample sizes: treat INSUFFICIENT DATA as an answer.
Changing gates after seeing results is itself a form of data mining; journal every such change."""

try:  # MCP Python SDK v2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # v1
    from mcp.server.fastmcp import FastMCP as _Server

server = _Server("edgelab", instructions=INSTRUCTIONS)


@server.tool()
def status() -> dict:
    """Database counts, trader tiers, pattern statuses, recent jobs, daemon heartbeat."""
    out = pipeline.status()
    out["daemon_pid"] = is_running()
    return out


@server.tool()
def daemon_start() -> dict:
    """Start EdgeLab in the background (live stream, scheduled jobs, dashboard at http://127.0.0.1:8765)."""
    from .daemon import start_background
    was = is_running()
    pid = start_background()
    return {"already_running": pid} if was else {"started": pid, "dashboard": "http://127.0.0.1:8765",
                                                  "log": str(DATA_DIR / "daemon.log")}


@server.tool()
def daemon_stop() -> dict:
    """Stop the background daemon."""
    from .daemon import stop_background
    r = stop_background()
    if r is None:
        return {"running": False}
    return {"stopped": r} if r > 0 else {"warning": f"daemon {-r} did not exit within 15s; check data/daemon.log"}


@server.tool()
def follow_trader(address: str, label: str | None = None) -> dict:
    """Follow a Hyperliquid wallet: live trade alerts and position tracking in the dashboard."""
    from . import tracker
    con = connect()
    try:
        return tracker.watch(con, address, label)
    finally:
        con.close()


@server.tool()
def unfollow_trader(address: str) -> dict:
    """Stop following a wallet."""
    from . import tracker
    con = connect()
    try:
        return tracker.unwatch(con, address)
    finally:
        con.close()


@server.tool()
def following() -> dict:
    """Followed traders, their open positions (with Binance symbols), and the latest trade alerts."""
    from . import dashboard
    con = connect()
    try:
        w = dashboard.watchlist(con)
        w["recent_alerts"] = dashboard.events(con, "trade", 0, 20)
        return w
    finally:
        con.close()


@server.tool()
def opportunities() -> dict:
    """Recent opportunities found autonomously (new positions by top traders), their scores and
    reasons, open/closed status, results, and EdgeLab's own alert track record by score band."""
    from . import dashboard
    con = connect()
    try:
        return dashboard.opportunities_view(con, 40)
    finally:
        con.close()


@server.tool()
def paper_trades(limit: int = 40) -> dict:
    """Positions the user took by hand on paper from the dashboard ("Take this position"): entered at the click
    price, closed when the trader closed, result after fees, and a snapshot of the score checks, market verdict
    and volume-setup check at the moment of taking. Use it to find what the winners had in common."""
    from .opportunities import paper_record
    con = connect()
    try:
        return paper_record(con, limit)
    finally:
        con.close()


@server.tool()
def set_nickname(address: str, name: str = "") -> dict:
    """Give a wallet a nickname shown everywhere (dashboard, alerts). Empty name removes it."""
    from .names import set_name
    con = connect()
    try:
        return set_name(con, address, name)
    finally:
        con.close()


@server.tool()
def health() -> dict:
    """Funnel from leaderboard to verified traders, the most common reasons traders don't qualify,
    live-scan coverage, opportunities in the last 24h, and a plain-language diagnosis."""
    from . import health as h
    con = connect()
    try:
        return h.report(con)
    finally:
        con.close()


@server.tool()
def explain_opportunity(opportunity_id: int) -> dict:
    """Everything EdgeLab knows about one opportunity (trader record, reasons, risks, trade plan with
    stop/target/risk-reward from the trader's own history, context) so Claude can reason about it."""
    from . import opportunities as O
    con = connect()
    try:
        return O.package(con, opportunity_id) or {"error": "no such opportunity"}
    finally:
        con.close()


@server.tool()
def trader_profile(address: str) -> dict:
    """A trader's full profile: score and gate results, per-coin and long/short breakdown, how far their
    winners usually go against them, recent trades, and their LIVE account and open positions."""
    from . import dashboard
    con = connect()
    try:
        d = dashboard.trader_detail(con, address)
        d.pop("curve", None)
        from .names import label
        d["nickname"] = label(con, address)
        try:
            d["live"] = dashboard.trader_live(address)
        except Exception as e:
            d["live"] = {"error": str(e)}
        return dashboard.clean(d)
    finally:
        con.close()


@server.tool()
def ranked_traders(tier: str = "verified", limit: int = 25) -> list:
    """Traders ranked like the dashboard: blend of 30-day ROI, win rate and low drawdown, with
    win rate vs breakeven, win/loss ratio and max drawdown."""
    from . import dashboard
    con = connect()
    try:
        return dashboard.traders(con, tier, limit)
    finally:
        con.close()


@server.tool()
def discover_traders() -> dict:
    """Refresh the Hyperliquid leaderboard shortlist and promote high-volume wallets seen live."""
    return pipeline.job_discover()


@server.tool()
def backfill(limit: int = 10, addresses: list[str] | None = None) -> dict:
    """Download fills for the stalest tracked traders (limit, max 40) or for specific addresses."""
    return pipeline.job_backfill(min(limit, 40), addresses)


@server.tool()
def verify_fills(address: str, days: int | None = None) -> dict:
    """Data-integrity diagnostic: re-download one wallet's fills (aggregated and raw), count
    position-continuity breaks in each and in the database, and report where gaps come from."""
    return pipeline.job_verify_fills(address, days)


@server.tool()
def refresh_market(coins: list[str] | None = None) -> dict:
    """Refresh 1h/15m candles and funding for given coins (default: all tracked coins)."""
    return pipeline.job_market(coins)


@server.tool()
def rebuild() -> dict:
    """Rebuild round-trip trades from fills, relabel market context, and re-score all traders."""
    return pipeline.job_rebuild()


@server.tool()
def mine_patterns() -> dict:
    """Run discovery -> FDR -> holdout validation, then the decay check on active patterns."""
    return pipeline.job_mine()


@server.tool()
def list_traders(tier: str = "verified", limit: int = 25, order_by: str = "expectancy") -> list:
    """Traders by tier (verified|candidate|rejected|insufficient|mm_hft|all)."""
    return pipeline.list_traders(tier, limit, order_by)


@server.tool()
def trader_report(address: str) -> dict:
    """Full metrics for one trader, including every gate they failed."""
    return pipeline.trader_report(address)


@server.tool()
def list_patterns(status: str = "active", limit: int = 20) -> list:
    """Patterns by status (active|decaying|retired|all) with discovery, holdout and forward stats."""
    return pipeline.list_patterns(status, limit)


@server.tool()
def volume_patterns() -> list:
    """The volume-spike knowledge base: every setup, its chosen parameters, backtest (history, discovery,
    holdout), live forward record and status (active|candidate|rejected|insufficient)."""
    from . import volume
    con = connect()
    try:
        return volume.knowledge_base(con)
    finally:
        con.close()


@server.tool()
def volume_backtest(pattern: str, params: dict | None = None, days: int | None = None) -> dict:
    """Backtest a volume setup (see volume_patterns for names) with any parameters: ratio (volume vs prior day),
    hold (15m bars: 4=1h, 16=4h), stop (%), z (sigma threshold where the setup has one). days limits to recent data."""
    return pipeline.volume_backtest(pattern, params, days)


@server.tool()
def volume_compound(pattern: str, params: dict | None = None, risk_pct: float = 10.0, leverage: float = 5.0,
                    week_days: int = 7, start_usd: float = 10.0) -> dict:
    """What a small account does taking every signal of a volume setup with risk_pct of its balance as margin at
    this leverage, compounded through every rolling window of week_days: median/p10/p90 multiple, chance of 10x,
    chance of ruin. Use it to answer "can $10 become $100 in a week" honestly."""
    return pipeline.volume_compound(pattern, params, risk_pct, leverage, week_days, start_usd)


@server.tool()
def screen(conditions: dict, side: str = "LONG", hold: int = 16, stop: float = 5.0, target: float = 0.0,
           days: int | None = None) -> dict:
    """Ad-hoc screener over 15m candle features, e.g. "coins with RSI below 30 and volume 3x":
    conditions={"rsi": ["<", 30], "ratio": [">=", 3]}. Features: ratio (volume vs the prior day's typical candle),
    bar_z (candle move in 15m sigmas), z4h (prior 4h move in sigmas), brk ("up"/"down"/"none": close beyond the prior
    24h range), quiet (true after 2 quiet hours), wick_low / wick_up (0..1 share of the candle), prev_spike (true if the
    prior candle had 3x volume), funding (current rate), rsi (RSI-14 on 15m closes). Ops: > >= < <= == !=.
    Returns matches_now (coins whose last closed candle matches) and the historical record of that exact rule traded
    like the knowledge-base setups: in at the next open, out at the stop or target (intrabar) or after hold 15m bars
    (16 = 4h), one trade per coin, fees included; n, win rate, mean after fees, day-cluster p, discovery/holdout split.
    HONESTY: this is one ad-hoc test with NO multiple-testing correction, unlike volume_patterns (BH across every
    combination). Its p-value is optimistic; every condition you try is another test. Trust holdout and live more."""
    from . import volume
    con = connect()
    try:
        return volume.screen(con, {k: tuple(v) for k, v in conditions.items()}, side, hold, stop, target, days)
    finally:
        con.close()


@server.tool()
def current_context(coin: str, refresh: bool = True) -> dict:
    """Label the live market context for a coin (refreshes its market data first)."""
    if refresh:
        pipeline.job_market([coin])
    con = connect()
    try:
        return features.current_context(con, coin)
    finally:
        con.close()


@server.tool()
def check_setup(coin: str, direction: str, context: dict | None = None, refresh: bool = True) -> dict:
    """The 'extra check mark'. direction: long|short. context: optional feature->value dict
    (e.g. {"session":"europe","move_24h":"flush"}); if omitted, the live context is used."""
    cfg = config.load()
    if context is None:
        context = current_context(coin, refresh)
    con = connect()
    try:
        res = patterns.check_setup(con, cfg, coin, direction.lower(), context)
        journal(con, "check", f"check {direction} {coin}: {res['verdict']}",
                {"context": res["context"], "verdict": res["verdict"]}, "check")
        return res
    finally:
        con.close()


@server.tool()
def sql_query(sql: str, limit: int = 200) -> dict:
    """Read-only SQL over the memory database. Tables: traders, fills, trades, trade_features,
    trader_scores, patterns, candles, funding, asset_ctx, flow_1m, seen_wallets, journal, runs."""
    return pipeline.sql_query(sql, min(limit, 1000))


@server.tool()
def memory_add(kind: str, title: str, body: str, tags: str = "") -> dict:
    """Write to the journal. kind: note|hypothesis|finding|decision."""
    return pipeline.memory_add(kind, title, body, tags)


@server.tool()
def memory_search(query: str = "", kind: str | None = None, limit: int = 20) -> list:
    """Search the journal (notes, findings, run summaries, alerts, config changes, checks)."""
    return pipeline.memory_search(query, kind, limit)


@server.tool()
def get_config() -> dict:
    """Current configuration, including all skill and pattern gates."""
    return config.load()


@server.tool()
def set_config(key: str, value: str, reason: str) -> dict:
    """Change one setting, e.g. key='skill.min_trades', value='80' (JSON). A reason is required
    and journaled, so the history of threshold changes stays auditable."""
    try:
        v = json.loads(value)
    except json.JSONDecodeError:
        v = value
    old, new = config.set_value(key, v)
    con = connect()
    journal(con, "config", f"{key}: {old} -> {new}", reason, "config")
    con.close()
    return {"key": key, "old": old, "new": new}


def main():
    server.run()


if __name__ == "__main__":
    main()
