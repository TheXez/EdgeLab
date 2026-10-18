"""EdgeLab CLI.   python -m edgelab <command>"""
import argparse
import json
import logging
import os
import sys


def _p(obj):
    print(json.dumps(obj, indent=2, default=str))


def cmd_demo(args):
    prev = os.environ.get("EDGELAB_DB")
    try:
        _demo()
    finally:
        if prev is None:
            os.environ.pop("EDGELAB_DB", None)
        else:
            os.environ["EDGELAB_DB"] = prev


def _demo():
    from .config import DATA_DIR
    demo_db = DATA_DIR / "demo.db"
    for suffix in ("", "-wal", "-shm"):
        p = demo_db.with_name(demo_db.name + suffix)
        if p.exists():
            p.unlink()
    os.environ["EDGELAB_DB"] = str(demo_db)
    from . import config, pipeline, synthetic, patterns
    from .db import connect
    con = connect()
    print("Generating synthetic market + 57 traders with a planted edge...")
    _p(synthetic.build(con))
    con.close()
    print("\nRebuilding trades, labeling context, scoring traders...")
    _p(pipeline.job_rebuild())
    print("\nTrader tiers by true type:")
    con = connect()
    for r in con.execute("""SELECT t.display_name kind, s.tier, COUNT(*) n, ROUND(AVG(s.win_rate),3) avg_wr,
                            ROUND(AVG(s.expectancy)*100,3) avg_exp_pct
                            FROM trader_scores s JOIN traders t USING(address) GROUP BY 1,2 ORDER BY 1,2"""):
        print(f"  {r['kind']:<11} -> {r['tier']:<13} x{r['n']:<3} win rate {r['avg_wr']:.1%}  expectancy {r['avg_exp_pct']}%")
    m = con.execute("SELECT reasons FROM trader_scores WHERE address='0xmartin00'").fetchone()
    print("  martingale #0 rejected because:", json.loads(m["reasons"]))
    con.close()
    print("\nMining patterns (discovery -> FDR -> holdout)...")
    _p(pipeline.job_mine())
    print("\nActive patterns:")
    for p in pipeline.list_patterns("active", 10):
        h = p["hold"]
        print(f"  {p['description']:<55} holdout n={h['n']:<4} win {h['win_rate']:.0%}  "
              f"raw {h['expectancy_pct']:.3f}%  excess {h['excess_pct']:.3f}% CI95 {h['excess_ci95_pct']}")
        if p["disc"].get("aliases"):
            print(f"      same edge as: {', '.join(p['disc']['aliases'][:6])}{' ...' if len(p['disc']['aliases']) > 6 else ''}")
    cfg = config.load()
    con = connect()
    print("\nCheck: LONG BTC, europe session after a flush (the planted edge)")
    _p({k: v for k, v in patterns.check_setup(con, cfg, "BTC", "long",
                                               {"session": "europe", "move_24h": "flush"}).items()
        if k in ("verdict", "verified_traders_in_context", "non_verified_in_context")})
    print("  matched patterns:", [m["pattern"] for m in patterns.check_setup(
        con, cfg, "BTC", "long", {"session": "europe", "move_24h": "flush"})["matched_patterns"]])
    print("\nCheck: LONG BTC, US session, normal conditions (no planted edge)")
    _p({k: v for k, v in patterns.check_setup(con, cfg, "BTC", "long",
                                               {"session": "us", "move_24h": "normal"}).items()
        if k in ("verdict", "verified_traders_in_context")})
    con.close()


def main():
    ap = argparse.ArgumentParser(prog="edgelab")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("demo", help="run the full pipeline on synthetic data with a planted edge")
    sub.add_parser("status")
    sub.add_parser("discover", help="refresh leaderboard shortlist + promote live wallets")
    b = sub.add_parser("backfill")
    b.add_argument("--limit", type=int, default=None)
    b.add_argument("--address", nargs="*")
    mk = sub.add_parser("market")
    mk.add_argument("--coins", nargs="*")
    sub.add_parser("snapshot")
    vf = sub.add_parser("verify-fills", help="diagnose fill-history gaps for one wallet")
    vf.add_argument("address")
    sub.add_parser("rebuild")
    sub.add_parser("mine")
    tr = sub.add_parser("traders")
    tr.add_argument("--tier", default="verified")
    tr.add_argument("--limit", type=int, default=25)
    sub.add_parser("volume", help="the volume-spike knowledge base: every setup and how it measured")
    bt = sub.add_parser("backtest", help="backtest a volume setup with any parameters, e.g. backtest capitulation_bounce --z 2 --hold 8")
    bt.add_argument("pattern")
    for k in ("ratio", "z", "stop", "target"):
        bt.add_argument("--" + k, type=float)
    bt.add_argument("--hold", type=int, help="15m bars (4=1h, 16=4h)")
    bt.add_argument("--days", type=int, help="only the last N days")
    cp = sub.add_parser("compound", help="what a small account does taking every signal with leverage, over rolling weeks")
    cp.add_argument("pattern")
    for k in ("ratio", "z", "stop", "target"):
        cp.add_argument("--" + k, type=float)
    cp.add_argument("--hold", type=int)
    cp.add_argument("--risk", type=float, default=10.0, help="%% of balance used as margin per trade")
    cp.add_argument("--leverage", type=float, default=5.0)
    cp.add_argument("--start", type=float, default=10.0, help="starting balance in USD")
    cp.add_argument("--week", type=int, default=7, help="window length in days")
    pt = sub.add_parser("patterns")
    pt.add_argument("--status", default="active")
    c = sub.add_parser("check")
    c.add_argument("coin")
    c.add_argument("direction", choices=["long", "short"])
    c.add_argument("--context", help='JSON, e.g. \'{"session":"europe"}\' (default: live)')
    sub.add_parser("daemon", help="run the real-time daemon in the foreground")
    sub.add_parser("mcp", help="run the MCP server (stdio)")
    sub.add_parser("menu", help="the text menu (demo, update, mine, connect Claude)")
    sub.add_parser("telegram-setup", help="get opportunity alerts on your phone via Telegram")
    sub.add_parser("notify-test", help="send a test alert to every configured channel")
    sub.add_parser("whatsapp-setup", help="WhatsApp alerts for opportunities scoring 85+")
    sub.add_parser("version", help="show the version and where the running code comes from")
    sub.add_parser("health", help="where traders drop out of the funnel, and why")
    sub.add_parser("claude-setup", help="let Claude write an assessment of each alerted opportunity")
    sub.add_parser("goldrush-setup", help="use GoldRush (paid, no rate limits) as the data source")
    sub.add_parser("dashboard", help="open the dashboard in your browser")
    sub.add_parser("console", help="live console window: status, opportunities and the log")
    sc = sub.add_parser("setup-claude", help="add EdgeLab to Claude Desktop's config")
    sc.add_argument("-y", action="store_true")
    args = ap.parse_args()
    if args.cmd == "mcp":  # stdio transport: keep stdout clean, skip console logging setup
        from .mcp_server import main as m
        return m()
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")

    from . import config, pipeline
    if args.cmd is None:
        from .menu import launch
        return launch()
    if args.cmd == "telegram-setup":
        from .notify import telegram_setup
        return telegram_setup()
    if args.cmd == "whatsapp-setup":
        from .notify import whatsapp_setup
        return whatsapp_setup()
    if args.cmd == "version":
        import os
        from . import __version__
        from .db import db_path
        dbp = db_path()
        size = f"{dbp.stat().st_size / 1048576:.0f} MB" if dbp.exists() else "not created yet"
        return print(f"EdgeLab {__version__}\ncode: {os.environ.get('EDGELAB_CODE', 'source')}\ndatabase: {dbp} ({size})")
    if args.cmd == "health":
        from . import health
        from .db import connect
        return _p(health.report(connect()))
    if args.cmd == "claude-setup":
        from .claude_ai import setup
        return setup()
    if args.cmd == "goldrush-setup":
        from .notify import goldrush_setup
        return goldrush_setup()
    if args.cmd == "notify-test":
        from .notify import send
        sent = send("EdgeLab test alert", "If you can read this, opportunity alerts will reach you here.")
        return print("Sent via: " + (", ".join(sent) or "nothing (desktop alerts are Windows-only; Telegram not set up)"))
    if args.cmd == "menu":
        from .menu import menu
        return menu()
    if args.cmd == "dashboard":
        import webbrowser
        return webbrowser.open(f"http://127.0.0.1:{config.load().get('dashboard_port', 8765)}")
    if args.cmd == "console":
        from .console_view import run as run_console
        return run_console(config.load().get("dashboard_port", 8765))
    if args.cmd == "setup-claude":
        from .menu import setup_claude
        return setup_claude(args.y)
    if args.cmd == "demo":
        return cmd_demo(args)
    if args.cmd == "status":
        return _p(pipeline.status())
    if args.cmd == "discover":
        return _p(pipeline.job_discover())
    if args.cmd == "backfill":
        return _p(pipeline.job_backfill(args.limit, args.address))
    if args.cmd == "market":
        return _p(pipeline.job_market(args.coins))
    if args.cmd == "verify-fills":
        return _p(pipeline.job_verify_fills(args.address))
    if args.cmd == "snapshot":
        return _p(pipeline.job_snapshot())
    if args.cmd == "rebuild":
        return _p(pipeline.job_rebuild())
    if args.cmd == "mine":
        return _p(pipeline.job_mine())
    if args.cmd == "traders":
        return _p(pipeline.list_traders(args.tier, args.limit))
    if args.cmd == "volume":
        from . import volume
        from .db import connect
        return _p(volume.knowledge_base(connect()))
    if args.cmd == "backtest":
        params = {k: getattr(args, k) for k in ("ratio", "z", "stop", "target", "hold") if getattr(args, k) is not None}
        r = pipeline.volume_backtest(args.pattern, params, args.days)
        r.pop("last_trades", None)
        return _p(r)
    if args.cmd == "compound":
        params = {k: getattr(args, k) for k in ("ratio", "z", "stop", "target", "hold") if getattr(args, k) is not None}
        return _p(pipeline.volume_compound(args.pattern, params, args.risk, args.leverage, args.week, args.start))
    if args.cmd == "patterns":
        return _p(pipeline.list_patterns(args.status))
    if args.cmd == "check":
        from . import features, patterns
        from .db import connect
        con = connect()
        if args.context:
            ctx = json.loads(args.context)
        else:
            pipeline.job_market([args.coin])
            ctx = features.current_context(con, args.coin)
        return _p(patterns.check_setup(con, config.load(), args.coin, args.direction, ctx))
    if args.cmd == "daemon":
        from .daemon import run
        return run()


if __name__ == "__main__":
    main()
