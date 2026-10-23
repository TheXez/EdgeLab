"""Configuration. Defaults live here; overrides go in config.json at the project root.

Every threshold that decides what counts as "skill" or "edge" is in this file, so
changes are explicit and get journaled when made through the MCP server.
"""
import copy
import json
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # running as EdgeLab.exe
# As an exe, data and config live next to EdgeLab.exe, not in the temporary bundle dir.
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("EDGELAB_DATA", ROOT / "data"))
CONFIG_PATH = ROOT / "config.json"

DEFAULTS = {
    "api_url": "https://api.hyperliquid.xyz/info",
    "ws_url": "wss://api.hyperliquid.xyz/ws",
    "leaderboard_url": "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard",
    # Hyperliquid limits info requests by weight per IP; stay well under it.
    "requests_per_second": 0.6,     # (legacy; requests are now budgeted by Hyperliquid's weight system)
    # Coins streamed live (trade flow + new-wallet discovery).
    "watch_coins": ["BTC", "ETH", "SOL", "HYPE"],
    # Max extra coins (by trade count in your data) to keep candles/funding for.
    "max_tracked_coins": 25,

    # Crypto only by default. HIP-3 builder markets (names like "xyz:TSLA") include stock,
    # index and commodity perps; their fills are still stored, just not analyzed.
    # binance_only: analyze only coins listed as Binance USDT-M perpetuals (copyable there).
    "markets": {"include_hip3": False, "binance_only": True},
    "trades": {"entry_merge_minutes": 15},   # order fragments within this window = one entry

    "discovery": {
        "leaderboard_window": "month",      # day | week | month | allTime
        "leaderboard_top_n": 300,           # top N by PnL and top N by ROI (union)
        "min_account_value": 10000,
        "min_window_volume": 500000,
        "live_wallet_notional_threshold": 250000,  # USD seen in live trades -> track wallet
        "backfill_per_cycle": 20,
        "backfill_days": 90,             # 90 days is plenty to score; half the download of 180
        "max_turnover": 300,             # monthly volume / account value above this = market maker, skip
    },

    # Gates a trader must pass to be "verified". Returns are PnL / peak position notional
    # (unlevered), so they're comparable across leverage and account size.
    "skill": {
        "min_trades": 50,                # to be VERIFIED
        "min_span_days": 30,
        "min_trades_to_score": 25,       # scored at all (can be "promising") with less history
        "min_span_days_to_score": 14,
        "min_win_rate": 0.30,            # sanity floor only; the real test is the breakeven margin
        "min_winrate_over_breakeven": 0.05,  # must win 5+ points more often than breakeven
        "min_expectancy": 0.0005,        # mean return per trade on notional (0.05%)
        "min_profit_factor": 1.3,
        "max_top3_share": 0.50,          # top 3 trades can't be >50% of total PnL
        "max_avg_down_ratio": 0.25,      # share of trades that added to a loser
        "max_loser_hold_ratio": 3.0,     # median hold of losers vs winners
        "max_worst_loss_to_avg_win": 10.0,
        "max_q_value": 0.10,             # Benjamini-Hochberg across all traders
        "promising_max_q": 0.25,         # "promising" tier: clean and profitable, weaker evidence
        "require_both_halves_positive": True,
        "max_trades_per_day": 150,       # above this: market maker / HFT, excluded
        "min_median_hold_minutes": 2,    # ...or this fast AND above 20 trades/day
        "max_fill_gap_pct": 2.0,         # % of fills whose position doesn't follow the previous one
        "min_pnl_coverage": 0.5,         # reconstructed PnL vs exchange-reported realized PnL
        "max_pnl_coverage": 1.5,
    },

    "patterns": {
        "features": ["session", "trend", "vol_regime", "move_24h", "funding",
                     "range_pos", "weekend", "oi_trend", "flow"],
        "max_conditions": 2,
        "holdout_frac": 0.30,            # most recent 30% of time is never searched
        "min_n_discovery": 40,
        "min_n_holdout": 20,             # independent coin-day blocks in holdout
        "min_blocks": 30,                # independent coin-day blocks in discovery
        "fdr_q": 0.10,
        "min_win_rate_lb": 0.45,         # Wilson 95% lower bound, discovery set
        "holdout_max_p": 0.10,
        "min_months_positive_frac": 0.55,
        "decay_min_n": 20,
        "check_min_n": 30,               # blocks needed before check_setup gives a verdict
        "alias_overlap": 0.7,            # patterns sharing >=70% of trades = same edge
        # Mine on what a copier earns (copy_ret: in/out this many minutes after the trader, minus
        # fees), not the trader's own return ("ret"), whose edge vanished at alert time on live data.
        "label": "copy_ret",
        "copy_delay_minutes": 2,
    },

    "volume": {                          # volume-spike setups on 15m candles (edgelab/volume.py)
        "min_ratio": 3.0,                # candle volume vs the prior day's median candle
        "stop_pct": 5.0,                 # tested: 2-3% stops cut the bounce off, 5% keeps most of it
        "min_trades": 30, "min_days": 15,
        "all_binance_coins": True,       # scan and backtest every HL perp listed on Binance (~200), not only traded ones
        "live_min_trades": 30,           # once a setup has this many closed live signals, they decide its status
        "push": True,                    # alert on 'active' patterns (both halves positive, p <= 0.05 on days)
        "show_candidates": True,         # 'candidate' = positive but not yet significant: dashboard only
        "push_candidates": False,
        "active_score": 75, "candidate_score": 55,
        # the goal routine: every mining run sizes each setup for the best typical week within the ruin limit,
        # on history and on the live record; "achieved" only when the live record gets there
        "goal": {"start_usd": 10, "target_usd": 100, "week_days": 7, "max_ruin": 0.05},
    },

    # The Signals tab: every source ranked by score. A signal scores its base (setup status or trader checks) plus
    # factor_points for each live sign that agrees and minus for each against; alerts go out only at top_score or more.
    "signals": {"top_score": 80, "factor_points": 0},   # live evidence is recorded and graded, not scored (it didn't predict results)
    # Kronos (github.com/shiyu-coder/Kronos): its 4h forecast is recorded on each trader-copy alert, not scored (edgelab/kronos_sign.py)
    "kronos": {"enabled": True},

    "dashboard_port": 8765,
    "tray": True,                       # icon in the Windows notification area
    # Optional paid data provider. With a GoldRush key, EdgeLab uses hypercore.goldrushdata.com
    # (drop-in Hyperliquid API, no rate limits): faster history, no 10-wallet live cap.
    "data_provider": {"goldrush_api_key": "", "history_workers_with_goldrush": 4},
    "positions_requests_per_second": 2.0,   # separate budget for watching positions
    "live_scan": {"enabled": True, "max_coins": 200, "lookup_delay_s": 3, "per_trader_cooldown_s": 30},

    # Autonomous mode: watch the top-ranked traders and alert on new positions they open.
    "opportunities": {
        "autowatch_count": 30,
        "fill_with_candidates": True,    # until enough are verified, watch the best unverified too
        "push_min_score": 65,            # desktop/Telegram alert at or above this score
        "push_unverified": False,        # unverified traders' opportunities: dashboard only
        "push_promising": True,          # promising traders may alert, but only at a higher bar:
        "push_promising_min_score": 75,
        "push_followed": True,           # traders you followed by hand always alert
        "fresh_max_move_pct": 1.0,       # price already moved this much their way = late
        "consensus_hours": 6,
        "max_pushes_per_hour": 6,
        "exit_alerts": True,
    },
    "notify": {"desktop": True, "telegram_token": "", "telegram_chat_id": ""},
    # WhatsApp: only for the strongest opportunities. mode "" (off), "callmebot" (free relay
    # service) or "bridge" (the local bridge that WhatsApp MCP servers run).
    "whatsapp": {"mode": "", "min_score": 85, "max_per_hour": 4,
                 "phone": "", "callmebot_apikey": "",
                 "bridge_url": "http://127.0.0.1:8080/api/send", "bridge_recipient": "", "bridge_token": ""},
    # Optional: Claude writes an assessment of alerted opportunities (your Anthropic API key).
    "claude": {"api_key": "", "model": "claude-sonnet-5", "max_calls_per_hour": 12, "assess_min_score": 65},

    "schedule": {                        # seconds
        "positions": 30,                 # followed traders' open positions
        "ctx_snapshot": 300,
        "market_refresh": 900,
        "discovery": 21600,
        "backfill": 1800,
        "rebuild": 3600,                 # re-score hourly so new traders qualify sooner
        "mine": 86400,
        "volume_scan": 60,               # once per closed 15m candle: refresh candles, close signals, scan
        "wal_checkpoint": 600,           # fold the WAL into edgelab.db and empty the WAL file
        "listings": 300,                 # new coins on Binance USDT-M and Hyperliquid
        "truth_poll": 60,                # Trump's Truth Social posts (free RSS mirror), own thread
    },
    "listings": {"alerts": True},       # False = record new listings, no pop-ups or Telegram
    "watch": {                           # free, always-on announcement watchers (see watch.py)
        "enabled": True,
        "alerts": True,
        "alerts_per_hour": 10,           # shared cap across official-source alerts
        "pump_stream": False,            # pump.fun name matches: off, they were noise (no real sources)
        "keywords": ["trump", "elon", "musk", "doge"],   # matched in pump.fun launch names and symbols
        "crypto_terms": ["crypto", "coin", "token", "bitcoin", "btc", "ethereum", "eth", "solana", "sol",
                         "memecoin", "altcoin", "pump.fun", "stablecoin", "defi", "airdrop", "blockchain"],
    },
}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


GOLDRUSH_INFO = "https://hypercore.goldrushdata.com/info"
GOLDRUSH_WS = "wss://hypercore.goldrushdata.com/ws?key="


def load():
    user = {}
    if CONFIG_PATH.exists():
        user = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    cfg = _merge(DEFAULTS, user)
    key = (cfg.get("data_provider") or {}).get("goldrush_api_key")
    cfg["goldrush"] = bool(key)
    if key:
        cfg["api_url"] = GOLDRUSH_INFO
        cfg["ws_url"] = GOLDRUSH_WS + key
    return cfg


def set_value(dotted_key, value):
    """Set e.g. 'skill.min_trades' = 80 in config.json. Returns (old, new)."""
    user = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig")) if CONFIG_PATH.exists() else {}
    cur = load()
    parts = dotted_key.split(".")
    node = cur
    for p in parts[:-1]:
        if p not in node or not isinstance(node[p], dict):
            raise KeyError(f"unknown config section: {dotted_key}")
        node = node[p]
    if parts[-1] not in node:
        raise KeyError(f"unknown config key: {dotted_key}")
    old = node[parts[-1]]
    unode = user
    for p in parts[:-1]:
        unode = unode.setdefault(p, {})
    unode[parts[-1]] = value
    CONFIG_PATH.write_text(json.dumps(user, indent=2))
    return old, value
