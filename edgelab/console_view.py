"""A console window that shows what EdgeLab is doing: status, the latest opportunities and the live log.

Read-only. It reads the daemon's log file and asks the running dashboard for JSON, so it never
touches the database and cannot slow the engine. Start it with `EdgeLab.exe console`; Ctrl+C closes it.
"""
import json
import os
import re
import shutil
import sys
import time
import urllib.request
from datetime import datetime

from . import __version__
from .config import DATA_DIR

LOG = DATA_DIR / "daemon.log"
LINE = re.compile(r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d),\d+ (\S+) (INFO|WARNING|ERROR) (.*)$")
RESET, DIM, BOLD, GREEN, YELLOW, RED = "\033[0m", "\033[2m", "\033[1m", "\033[32m", "\033[33m", "\033[31m"


def _get(port, path):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=4) as r:
            return json.loads(r.read())
    except Exception:
        return None


def _log_lines(n):
    """The last n real log entries (tracebacks are folded into their ERROR line)."""
    try:
        with open(LOG, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 262144))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    out = []
    for raw in text.splitlines():
        m = LINE.match(raw)
        if m:
            out.append(m)
    return out[-n:]


def _ago(ts_ms):
    s = max(0, int(time.time() - ts_ms / 1000))
    if s < 90:
        return f"{s}s ago"
    if s < 5400:
        return f"{s // 60}m ago"
    return f"{s // 3600}h ago"


def _status_lines(ov):
    if ov is None:
        return [f"{RED}EdgeLab is not running.{RESET} Start it with EdgeLab.exe (or EdgeLab.exe daemon)."]
    live = ov.get("live") or {}
    hist = ov.get("history") or {}
    engine = "running" if ov.get("running") else "idle"
    rate = live.get("trades_per_min", 0)
    return [
        f"Engine {GREEN if ov.get('running') else YELLOW}{engine}{RESET}   "
        f"watching {live.get('coins', 0)} coins, {rate:,} trades/min, "
        f"{live.get('known_traders', 0)} known traders ({live.get('active_known_10m', 0)} active in 10 min)",
        f"Traders {ov.get('traders', 0):,} ({ov.get('verified', 0)} verified, {ov.get('autowatch', 0)} auto-watched)   "
        f"history {hist.get('done', 0):,}/{hist.get('total', 0):,}   setups {ov.get('setups', 0)}",
    ]


def _opportunity_lines(opp, names, width):
    items = (opp or {}).get("items") or []
    if opp is None:
        return [f"{DIM}(no opportunity data){RESET}"]
    if not items:
        return [f"{DIM}No opportunities yet. They appear when a known trader opens a trade on a coin Binance lists.{RESET}"]
    out = [f"{BOLD}{'when':<8} {'score':>5}  {'tier':<9} {'side':<5} {'coin':<8} {'trader':<18} {'status':<8} why{RESET}"]
    for o in items[:8]:
        who = names.get(o["address"]) or f"{o['address'][:6]}...{o['address'][-4:]}"
        score = o.get("score") or 0
        col = GREEN if score >= 85 else (YELLOW if score >= 65 else DIM)
        why = (o.get("reasons") or [""])[0]
        line = (f"{_ago(o['ts']):<8} {col}{score:>5}{RESET}  {o.get('tier', ''):<9} {o.get('side', ''):<5} "
                f"{o.get('coin', ''):<8} {who[:18]:<18} {o.get('status', ''):<8} {why}")
        out.append(_fit(line, width))
    return out


def _log_block(n, width):
    rows = _log_lines(n)
    if not rows:
        return [f"{DIM}(no log yet: {LOG}){RESET}"]
    out = []
    for m in rows:
        _, clock, logger, level, msg = m.groups()
        col = RED if level == "ERROR" else (YELLOW if level == "WARNING" else "")
        name = logger.replace("edgelab.", "")
        out.append(_fit(f"{DIM}{clock}{RESET} {col}{level:<7}{RESET} {name:<10} {msg}", width))
    return out


def _fit(line, width):
    """Shorten a line to the window width, ignoring colour codes when counting."""
    plain = re.sub(r"\033\[[0-9;]*m", "", line)
    if len(plain) <= width:
        return line
    return plain[: max(0, width - 1)] + "..."


def frame(port):
    width, height = shutil.get_terminal_size((110, 40))
    ov = _get(port, "/api/overview")
    opp = _get(port, "/api/opportunities") if ov is not None else None
    names = _get(port, "/api/nicknames") or {}
    head = [f"{BOLD}EdgeLab {__version__} - live console{RESET}   {DIM}updated {datetime.now():%H:%M:%S}   Ctrl+C closes{RESET}", ""]
    body = head + _status_lines(ov) + [""]
    body += [f"{BOLD}OPPORTUNITIES{RESET}"] + _opportunity_lines(opp, names, width) + [""]
    room = max(5, height - len(body) - 2)
    body += [f"{BOLD}LOG{RESET} {DIM}(newest at the bottom){RESET}"] + _log_block(room, width)
    return "\n".join(body[: height - 1])


def run(port=8765, interval=3):
    if sys.platform == "win32":
        os.system("")   # turns on ANSI colour handling in the Windows console
    try:
        while True:
            sys.stdout.write("\033[H\033[2J" + frame(port))
            sys.stdout.flush()
            time.sleep(interval)
    except KeyboardInterrupt:
        print()
        return 0
