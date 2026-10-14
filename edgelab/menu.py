"""Interactive menu shown when EdgeLab.exe is double-clicked (no arguments)."""
import json
import os
import shutil
import sys
from pathlib import Path

from . import config


def launch_command():
    """How Claude should start the MCP server on this machine."""
    if config.FROZEN:
        return sys.executable, ["mcp"]
    return sys.executable, [str(config.ROOT / "run_mcp.py")]


def claude_desktop_config_path():
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", "")) / "Claude" / "claude_desktop_config.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    return Path.home() / ".config" / "Claude" / "claude_desktop_config.json"


def setup_claude(assume_yes=False):
    cmd, args = launch_command()
    path = claude_desktop_config_path()
    entry = {"command": cmd, "args": args}
    print(f"\nClaude Desktop config: {path}")
    print("Entry to add:\n" + json.dumps({"edgelab": entry}, indent=2))
    print("\nClaude Code users can instead run:\n  claude mcp add edgelab -- "
          + " ".join(f'"{x}"' if " " in x else x for x in [cmd, *args]))
    if not assume_yes and input("\nWrite this into Claude Desktop's config now? [y/N] ").strip().lower() != "y":
        print("Not changed.")
        return
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8") or "{}")
        except json.JSONDecodeError:
            print("Existing config isn't valid JSON; leaving it untouched. Add the entry above by hand.")
            return
        shutil.copy(path, path.with_suffix(".json.bak"))
        print(f"Backup saved: {path.with_suffix('.json.bak')}")
    data.setdefault("mcpServers", {})["edgelab"] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print("Done. Fully quit and reopen Claude Desktop to load EdgeLab.")


def _ask(prompt, default=""):
    v = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return v or default


def menu():
    from . import pipeline
    from .cli import _p, cmd_demo

    items = [
        ("Run the demo (synthetic test with a known answer)", lambda: cmd_demo(None)),
        ("Status", lambda: _p(pipeline.status())),
        ("Update data: discover traders, backfill, market data, rebuild scores", None),
        ("Mine patterns", lambda: _p(pipeline.job_mine())),
        ("Show verified traders", lambda: _p(pipeline.list_traders("verified", 25))),
        ("Show active patterns", lambda: _p(pipeline.list_patterns("active"))),
        ("Check a setup (the check mark)", None),
        ("Start EdgeLab in the background and open the dashboard", None),
        ("Connect to Claude Desktop / Claude Code", lambda: setup_claude()),
        ("Get alerts on your phone (Telegram)", None),
        ("Send a test alert", None),
        ("Faster data: use a GoldRush API key (paid, no rate limits)", None),
        ("Claude analysis of opportunities (your Anthropic API key)", None),
        ("WhatsApp alerts for opportunities scoring 85+", None),
    ]
    while True:
        print("\n==================  EdgeLab  ==================")
        print(f"Data folder: {config.DATA_DIR}")
        for i, (label, _) in enumerate(items, 1):
            print(f"  {i}. {label}")
        print("  0. Exit")
        choice = input("\nChoose: ").strip()
        if choice in ("0", "q", ""):
            return
        try:
            idx = int(choice) - 1
            label, fn = items[idx]
        except (ValueError, IndexError):
            continue
        try:
            if idx == 2:
                n = int(_ask("How many traders to backfill this round", "20"))
                print("Discovering...");  _p(pipeline.job_discover())
                print("Backfilling (about 1 request/second)...");  r = pipeline.job_backfill(n)
                _p({k: v for k, v in r.items() if k != "touched"})
                print("Market data...");  pipeline.job_market()
                print("Rebuilding...");  _p(pipeline.job_rebuild())
            elif idx == 6:
                from . import features, patterns
                from .db import connect
                coin = _ask("Coin", "BTC").upper()
                direction = _ask("Direction (long/short)", "long").lower()
                pipeline.job_market([coin])
                con = connect()
                ctx = features.current_context(con, coin)
                print("Live context:", {k: v for k, v in ctx.items() if k not in ("coin", "as_of")})
                res = patterns.check_setup(con, config.load(), coin, direction, ctx)
                con.close()
                print(f"\nVERDICT: {res['verdict']}")
                _p({k: res[k] for k in ("matched_patterns", "verified_traders_in_context",
                                        "non_verified_in_context", "dropped_for_sample_size")})
            elif idx == 7:
                return launch()
            elif idx == 9:
                from .notify import telegram_setup
                telegram_setup()
            elif idx == 13:
                from .notify import whatsapp_setup
                whatsapp_setup()
            elif idx == 12:
                from .claude_ai import setup
                setup()
            elif idx == 11:
                from .notify import goldrush_setup
                goldrush_setup()
            elif idx == 10:
                from .notify import send
                sent = send("EdgeLab test alert", "If you can read this, alerts will reach you here.")
                print("Sent via: " + (", ".join(sent) or "nothing configured"))
            else:
                fn()
        except KeyboardInterrupt:
            print("\nStopped.")
        except Exception as e:
            print(f"\nError: {e}")
        input("\nPress Enter to return to the menu...")


def launch():
    """Double-click behavior: start EdgeLab in the background and open the dashboard."""
    import os
    import time
    if os.environ.get("EDGELAB_NEEDS_REBUILD"):
        print("The latest update needs a rebuild: run build_exe.bat. Running the previous version until then.\n")
    import urllib.request
    import webbrowser
    from .daemon import is_running, start_background, stop_background
    url = f"http://127.0.0.1:{config.load().get('dashboard_port', 8765)}"
    if is_running():
        print(f"EdgeLab is running. Dashboard: {url}\n")
        c = input("Press Enter to open the dashboard, S to stop EdgeLab, or M for the menu: ").strip().lower()
        if c == "s":
            r = stop_background()
            print("Stopped." if r and r > 0 else "It didn't stop within 15 seconds; check data/daemon.log.")
            time.sleep(2)
            return
        if c == "m":
            return menu()
        webbrowser.open(url)
        return
    from .db import db_path
    dbp = db_path()
    print(f"Database: {dbp} ({dbp.stat().st_size / 1048576:.0f} MB)" if dbp.exists()
          else f"Database: {dbp} (new; nothing collected here yet)")
    print("Starting EdgeLab in the background...")
    start_background()
    for _ in range(40):
        try:
            urllib.request.urlopen(url + "/api/overview", timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    webbrowser.open(url)
    print(f"\nEdgeLab is running. Dashboard: {url}")
    print("It keeps working after you close this window. To stop it, open EdgeLab.exe again and press S.")
    time.sleep(6)
