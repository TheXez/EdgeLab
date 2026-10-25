"""Volume-spike setups: a knowledge base of what happens after a sudden volume change on 15m candles,
backtested on history, forward-tested live 24/7, and re-tuned as data accumulates.

Families: a fixed library of named, readable hypotheses (not a blind search), each with a small parameter
grid (volume ratio, hold, stop, and a threshold where it applies). Every mining run backtests every
combination the way you would trade it: next 15m open in, out at the hold's close or the stop (intrabar),
one trade per coin at a time, net of fees. Significance is measured on whole-day blocks because every coin
moves together on a shock day; Benjamini-Hochberg is applied across ALL combinations of ALL families, and
the chosen combination must also be positive on the newest 30% of days, which the search never sees.

Live: once per 15m candle, every coin's last closed candle is checked against every family (with its
chosen parameters) and each match is recorded as a signal, whatever the family's status. Signals close
themselves at the stop or the hold. That live record is the forward test, and once it has enough trades it
outranks history: a family is promoted or demoted on what it actually did after it was chosen. Active
families also become opportunities ('pattern:<name>') so the normal alerts and scoreboard cover them.
"""
import functools
import itertools
import json
import logging
import operator
import time

import numpy as np
import pandas as pd

from . import config, notify
from .db import event, journal, kv_get, kv_set, now_ms
from .stats import bh_qvalues, cluster_bootstrap_ci, cluster_p, cluster_t

log = logging.getLogger("edgelab.volume")
BAR = 15 * 60_000
DAY = 86_400_000
FEE = 0.001   # round trip, Binance USDT-M taker
DEFAULTS = {"ratio": 3.0, "hold": 16, "stop": 5.0, "target": 0.0}
# hold in 15m bars (1h..8h); target = take profit in % (0 = hold to the end). A small target with a wide stop is
# how a setup gets a 90%+ win rate: many small wins, a few larger losses; the search decides whether that pays.
GRID = {"ratio": [3.0, 5.0], "hold": [4, 8, 16, 32], "stop": [3.0, 5.0, 8.0], "target": [0.0, 0.5, 1.0, 2.0]}

FAMILIES = [
    dict(name="capitulation_bounce", side="LONG", grid={"z": [1.5, 2.0, 2.5, 3.0]},
         rule=lambda b, p: (b["bar_z"] < -1) & (b["z4h"] < -p["z"]),
         desc="High-volume down candle ending a 4h drop of z+ sigma: long (forced sellers exhausted)"),
    dict(name="blowoff_fade", side="SHORT", grid={"z": [1.5, 2.0, 2.5, 3.0]},
         rule=lambda b, p: (b["bar_z"] > 1) & (b["z4h"] > p["z"]),
         desc="High-volume up candle after a 4h pump of z+ sigma: short"),
    dict(name="pump_continuation", side="LONG", grid={"z": [1.5, 2.0, 2.5, 3.0]},
         rule=lambda b, p: (b["bar_z"] > 1) & (b["z4h"] > p["z"]),
         desc="High-volume up candle after a 4h pump of z+ sigma: long (momentum)"),
    dict(name="breakout_up", side="LONG", grid={},
         rule=lambda b, p: (b["brk"] == "up") & (b["bar_z"] > 1),
         desc="High-volume close above the prior 24h high: long"),
    dict(name="breakdown_short", side="SHORT", grid={},
         rule=lambda b, p: (b["brk"] == "down") & (b["bar_z"] < -1),
         desc="High-volume close below the prior 24h low: short"),
    dict(name="quiet_then_spike_up", side="LONG", grid={},
         rule=lambda b, p: b["quiet"] & (b["bar_z"] > 1),
         desc="Volume spike after 2 quiet hours, candle up: long"),
    dict(name="quiet_then_spike_down", side="SHORT", grid={},
         rule=lambda b, p: b["quiet"] & (b["bar_z"] < -1),
         desc="Volume spike after 2 quiet hours, candle down: short"),
    dict(name="spike_up_fade", side="SHORT", grid={},
         rule=lambda b, p: b["bar_z"] > 1,
         desc="Any high-volume up candle: short it"),
    dict(name="hammer_bounce", side="LONG", grid={"z": [1.0, 1.5, 2.0, 2.5]},
         rule=lambda b, p: (b["wick_low"] > 0.5) & (b["z4h"] < -p["z"]),
         desc="High-volume candle with a long lower wick after a z+ sigma drop: long (buyers stepped in)"),
    dict(name="shooting_star", side="SHORT", grid={"z": [1.0, 1.5, 2.0, 2.5]},
         rule=lambda b, p: (b["wick_up"] > 0.5) & (b["z4h"] > p["z"]),
         desc="High-volume candle with a long upper wick after a z+ sigma pump: short (sellers stepped in)"),
    dict(name="double_capitulation", side="LONG", grid={"z": [1.5, 2.0, 2.5]},
         rule=lambda b, p: b["prev_spike"] & (b["bar_z"] < -1) & (b["z4h"] < -p["z"]),
         desc="Second high-volume down candle in a row after a z+ sigma drop: long"),
    dict(name="funding_squeeze_bounce", side="LONG", grid={"z": [1.0, 1.5, 2.0]},
         rule=lambda b, p: (b["funding"] < -0.000005) & (b["bar_z"] < -1) & (b["z4h"] < -p["z"]),
         desc="Capitulation while shorts pay funding: long (crowded shorts get squeezed)"),
    dict(name="hot_funding_fade", side="SHORT", grid={"z": [1.0, 1.5, 2.0]},
         rule=lambda b, p: (b["funding"] > 0.00003) & (b["bar_z"] > 1) & (b["z4h"] > p["z"]),
         desc="Pump while longs pay heavy funding: short (crowded longs)"),
    # open interest: Binance's 15m history (30 days), as of the candle's open so live and backtest see the same thing
    dict(name="spike_up_new_longs", side="LONG", grid={"oi": [1.0, 2.0, 4.0]},
         rule=lambda b, p: (b["bar_z"] > 1) & (b["oi_ch"] > p["oi"]),
         desc="High-volume up candle while open interest rose oi%+ in the hour before: long (new longs opening)"),
    dict(name="spike_down_new_shorts", side="SHORT", grid={"oi": [1.0, 2.0, 4.0]},
         rule=lambda b, p: (b["bar_z"] < -1) & (b["oi_ch"] > p["oi"]),
         desc="High-volume down candle while open interest rose oi%+ in the hour before: short (new shorts opening)"),
    dict(name="flush_bounce", side="LONG", grid={"oi": [1.0, 2.0, 4.0]},
         rule=lambda b, p: (b["bar_z"] < -1) & (b["oi_ch"] < -p["oi"]),
         desc="High-volume down candle while open interest fell oi%+: long (longs flushed out, the selling is done)"),
    dict(name="squeeze_fade", side="SHORT", grid={"oi": [1.0, 2.0, 4.0]},
         rule=lambda b, p: (b["bar_z"] > 1) & (b["oi_ch"] < -p["oi"]),
         desc="High-volume up candle while open interest fell oi%+: short (shorts squeezed out, the buying is done)"),
    # Hyperliquid vs Binance: the same 15m close on both exchanges
    dict(name="hl_leads_up", side="LONG", grid={"g": [0.1, 0.2, 0.4]},
         rule=lambda b, p: (b["gap"] > p["g"]) & (b["bar_z"] > 0),
         desc="Volume spike with Hyperliquid g%+ above Binance: long (Hyperliquid buyers lead, Binance follows)"),
    dict(name="hl_leads_down", side="SHORT", grid={"g": [0.1, 0.2, 0.4]},
         rule=lambda b, p: (b["gap"] < -p["g"]) & (b["bar_z"] < 0),
         desc="Volume spike with Hyperliquid g%+ below Binance: short (Hyperliquid sellers lead, Binance follows)"),
]
BY_NAME = {f["name"]: f for f in FAMILIES}
# setups that passed walk-forward tuning on 2 years of Binance history (settings picked on year 1, judged on unseen
# year 2: average after fees > +0.05%, day t > 1.5, best 5 days < 60% of the profit), and the BTC regimes they passed in.
# Oct 2026 run (all 13 testable setups, ~5,000 settings each): none passed, so EL signals show but never alert.
HELD_UP = {}
ER_TREND = 0.25   # BTC's efficiency ratio over 24h (net move / path walked) at or beyond this = trending
_REG = {}


def describe(fam, p):
    """The rule in words with its chosen thresholds filled in."""
    return fam["desc"].replace("z+", f"{p['z']:g}+" if "z" in p else "z+").replace("oi%+", f"{p.get('oi', 0):g}%+").replace("g%+", f"{p.get('g', 0):g}%+")


def regime(con):
    """BTC's market regime for every 15m candle: 'up' / 'down' when the last 24h moved efficiently (efficiency ratio,
    net move over the path walked, at least ER_TREND), else 'chop'. Uses closes up to the candle, nothing later."""
    global _REG
    last = con.execute("SELECT MAX(t), COUNT(*) FROM candles WHERE coin='BTC' AND interval='15m'").fetchone()
    if _REG.get("key") != tuple(last):
        b = pd.read_sql_query("SELECT t, c FROM candles WHERE coin='BTC' AND interval='15m' ORDER BY t", con)
        er = (b["c"].diff(96) / b["c"].diff().abs().rolling(96).sum()).values
        reg = np.where(er >= ER_TREND, "up", np.where(er <= -ER_TREND, "down", "chop"))
        _REG = {"key": tuple(last), "t": b["t"].values, "reg": reg, "er": er}   # swapped whole: readers never see half
    return _REG


def _regime_of(R, ts):
    """Regime at each time in ts (ms array): the BTC candle at or before it; none within 30 min = 'chop'."""
    ts = np.asarray(ts, dtype=np.int64)
    if not len(R["t"]):
        return np.full(len(ts), "chop")
    i = np.searchsorted(R["t"], ts, side="right") - 1
    return np.where((i >= 0) & (ts - R["t"][np.maximum(i, 0)] <= 2 * BAR), R["reg"][np.maximum(i, 0)], "chop")


def regime_now(con):
    R = regime(con)
    if not len(R["t"]):
        return {"regime": "unknown", "er": None}
    er = R["er"][-1]
    return {"regime": str(R["reg"][-1]), "er": round(float(er), 2) if np.isfinite(er) else None, "t": int(R["t"][-1])}


def bars(con, coin, limit=None):
    """15m candles with the spike features, computed from prior bars only (same code for backtest and live)."""
    q = "SELECT t,o,h,l,c,v FROM candles WHERE coin=? AND interval='15m' ORDER BY t" + (" DESC LIMIT ?" if limit else "")
    g = pd.read_sql_query(q, con, params=(coin, limit) if limit else (coin,))
    if limit:
        g = g.iloc[::-1].reset_index(drop=True)
    if len(g) < 120:
        return None
    ntl = g["v"] * g["c"]
    g["ratio"] = ntl / ntl.shift(1).rolling(96, min_periods=48).median()     # vs the prior day's typical candle
    sig = np.log(g["c"]).diff().shift(1).rolling(96, min_periods=48).std()
    g["bar_z"] = (g["c"] / g["o"] - 1) / sig                                  # candle move in 15m sigmas
    g["z4h"] = np.log(g["c"].shift(1) / g["c"].shift(17)) / (sig * 4)         # the 4h before the candle
    g["brk"] = np.select([g["c"] > g["h"].shift(1).rolling(96).max(), g["c"] < g["l"].shift(1).rolling(96).min()],
                         ["up", "down"], "none")
    g["quiet"] = g["ratio"].shift(1).rolling(8).mean() < 0.7
    rng = (g["h"] - g["l"]).replace(0, np.nan)
    g["wick_low"] = (np.minimum(g["o"], g["c"]) - g["l"]) / rng          # 1 = the whole candle is a lower wick
    g["wick_up"] = (g["h"] - np.maximum(g["o"], g["c"])) / rng
    g["prev_spike"] = g["ratio"].shift(1) >= 3
    d = g["c"].diff()
    up, dn = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    g["rsi"] = 100 - 100 / (1 + up / dn)                                      # Wilder RSI-14 on 15m closes
    fu = pd.read_sql_query("SELECT t, rate FROM funding WHERE coin=? ORDER BY t", con, params=(coin,))
    if len(fu):
        i = np.searchsorted(fu["t"].values, g["t"].values, side="right") - 1
        g["funding"] = np.where(i >= 0, fu["rate"].values[np.maximum(i, 0)], np.nan)
    else:
        g["funding"] = np.nan
    oi = pd.read_sql_query("SELECT t, oi FROM oi_hist WHERE coin=? AND t>=? ORDER BY t", con, params=(coin, int(g["t"].iloc[0]) - DAY))
    if len(oi):
        ot, ov = oi["t"].values, oi["oi"].values

        def oi_at(ts):   # the last OI print at or before ts; older than 30 min = unknown
            i = np.searchsorted(ot, ts, side="right") - 1
            return np.where((i >= 0) & (ts - ot[np.maximum(i, 0)] <= 2 * BAR), ov[np.maximum(i, 0)], np.nan)
        g["oi_ch"] = (oi_at(g["t"].values) / oi_at(g["t"].values - 4 * BAR) - 1) * 100   # the hour before the candle
    else:
        g["oi_ch"] = np.nan
    bn = pd.read_sql_query("SELECT t, c AS bn_c FROM candles WHERE coin=? AND interval='bn15m' AND t>=?", con,
                           params=(coin, int(g["t"].iloc[0])))
    g = g.merge(bn, on="t", how="left")
    gap = (g["c"] / g["bn_c"] - 1) * 100
    g["gap"] = gap.where(gap.abs() < 20)          # a unit mismatch, not a real gap
    g["regime"] = _regime_of(regime(con), g["t"].values)
    g["coin"] = coin
    return g


def matches(b, fam, p):
    return ((b["ratio"] >= p["ratio"]) & fam["rule"](b, p)).fillna(False)


def _trades(b, fam, p):
    """Trade every signal the way you would: next open in, out at the hold's close or the stop (intrabar),
    one trade per coin at a time. Returns (net return, day block, signal time, coin, exit reason, entry price,
    exit price, exit time) per trade."""
    sgn, hz, stop, tgt = (1 if fam["side"] == "LONG" else -1), int(p["hold"]), p["stop"] / 100, p.get("target", 0) / 100
    o, h, l, c, t = (b[k].values for k in "ohlct")
    out, busy = [], -1
    for i in np.flatnonzero(matches(b, fam, p).values):
        if i < busy or i + hz >= len(b):
            continue
        e = o[i + 1]
        lo, hi = l[i + 1:i + 1 + hz], h[i + 1:i + 1 + hz]
        adverse = (lo <= e * (1 - stop)) if sgn == 1 else (hi >= e * (1 + stop))
        favor = ((hi >= e * (1 + tgt)) if sgn == 1 else (lo <= e * (1 - tgt))) if tgt else np.zeros(hz, bool)
        ia = int(np.argmax(adverse)) if adverse.any() else hz
        ifv = int(np.argmax(favor)) if favor.any() else hz
        if ifv < ia:            # target first; same candle as the stop counts as stopped (conservative)
            r, why, k = tgt, "target", ifv
        elif ia < hz:
            r, why, k = -stop, "stop", ia
        else:
            r, why, k = sgn * (c[i + hz] / e - 1), "time", hz - 1
        out.append((r - FEE, t[i] // DAY, t[i], b["coin"].iloc[0], why, float(e), float(e * (1 + sgn * r)), int(t[i + 1 + k]) + BAR))
        busy = i + hz
    return out


def _stats(tr, ci=True):
    if len(tr) < 5:
        return {"n": len(tr)}
    r, d, t = np.array([x[0] for x in tr]), np.array([x[1] for x in tr]), np.array([x[2] for x in tr])
    s = {"n": int(len(r)), "days": int(len(set(d))), "per_day": round(len(r) / ((t.max() - t.min()) / DAY + 1), 2),
         "mean_pct": round(float(r.mean() * 100), 3), "p_day": round(float(cluster_p(r, d)), 4),
         "t_day": round(cluster_t(r, d), 2), "win_rate": round(float((r > 0).mean()), 3),
         "sum_pct": round(float(r.sum() * 100), 1), "worst_pct": round(float(r.min() * 100), 2)}
    if ci:
        lo, hi = cluster_bootstrap_ci(r, d)
        s["ci95_pct"] = [round(lo * 100, 2), round(hi * 100, 2)]
    return s


def _all_bars(con):
    coins = [r[0] for r in con.execute("SELECT DISTINCT coin FROM candles WHERE interval='15m'")]
    return [b for b in (bars(con, c) for c in coins) if b is not None]


def backtest(con, name, params=None, days=None, B=None):
    """Backtest one family with any parameters (defaults: its chosen ones). On demand from the CLI, MCP and
    the Lab tab; the same code the daily mining run uses, so numbers agree."""
    fam = BY_NAME[name]
    p = {**DEFAULTS, **{k: v[0] for k, v in fam["grid"].items()}, **(chosen_params(con, name) or {}), **(params or {})}
    return {"pattern": name, **_report(fam, p, B or _all_bars(con), days)}


def _report(fam, p, B, days=None):
    """Backtest one rule with one parameter set: all / discovery / holdout stats, daily equity, last trades."""
    if days:
        since = now_ms() - days * DAY
        B = [b[b["t"] >= since - 100 * BAR].reset_index(drop=True) for b in B]
        B = [b for b in B if len(b) >= 120]
    tr = [x for b in B for x in _trades(b, fam, p)]
    if days:
        tr = [x for x in tr if x[2] >= since]
    if not tr:
        return {"params": p, "coins": len(B), "all": {"n": 0}}
    tmin, tmax = min(x[2] for x in tr), max(x[2] for x in tr)
    cutoff = tmin + (tmax - tmin) * 0.7
    by_day = {}
    for r, d, *_ in tr:
        by_day.setdefault(int(d), []).append(r)
    equity, cum = [], 0.0
    for d in sorted(by_day):
        cum += sum(by_day[d])
        equity.append({"day": time.strftime("%Y-%m-%d", time.gmtime(d * 86400)), "trades": len(by_day[d]),
                       "pct": round(sum(by_day[d]) * 100, 2), "cum_pct": round(cum * 100, 2)})
    return {"side": fam["side"], "params": p, "coins": len(B),
            "all": _stats(tr), "discovery": _stats([x for x in tr if x[2] < cutoff]),
            "holdout": _stats([x for x in tr if x[2] >= cutoff]), "by_day": equity,
            "last_trades": [{"t": int(x[2]), "coin": x[3], "ret_pct": round(x[0] * 100, 2)} for x in tr[-30:]]}


FEATURES = ("ratio", "bar_z", "z4h", "brk", "quiet", "wick_low", "wick_up", "prev_spike", "funding", "rsi", "oi_ch", "gap", "regime")
OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le, "==": operator.eq, "!=": operator.ne}


def screen(con, conditions, side="LONG", hold=16, stop=5.0, target=0.0, days=None, B=None):
    """Ad-hoc screener: conditions = {feature: (op, value)} over the per-candle features of bars(). Returns the coins
    whose last closed candle matches right now, and the historical record of that exact rule traded like the
    families (next open in, stop/target intrabar, hold, one trade per coin, fees). One hypothesis, one test: the
    p-value has no multiple-testing correction, so it is optimistic compared with the knowledge base."""
    conds = []
    for f, (op, v) in conditions.items():
        if f not in FEATURES or op not in OPS:
            raise ValueError(f"unknown condition {f} {op}; features: {', '.join(FEATURES)}, ops: {' '.join(OPS)}")
        if f in ("quiet", "prev_spike"):
            v = str(v).lower() in ("1", "true", "yes")
        elif f not in ("brk", "regime"):
            v = float(v)
        conds.append((f, op, v))
    if not conds:
        raise ValueError("no conditions")
    fam = {"name": "screen", "side": side.upper(),
           "rule": lambda b, p: functools.reduce(operator.and_, [OPS[op](b[f], v) for f, op, v in conds])}
    p = {"ratio": 0.0, "hold": int(hold), "stop": float(stop), "target": float(target or 0)}
    B = B or _all_bars(con)
    now, matches_now = now_ms(), []
    for b in B:
        last = b[b["t"] + BAR <= now].iloc[-1:]
        if len(last) and bool(matches(last, fam, p).iloc[0]):
            r = last.iloc[0]
            matches_now.append({"coin": r["coin"], "t": int(r["t"]), "close": float(r["c"]),
                                **{f: (r[f] if isinstance(r[f], str) else None if not np.isfinite(float(r[f])) else round(float(r[f]), 4))
                                   for f in dict.fromkeys(["ratio", "rsi", "z4h"] + [c[0] for c in conds])}})
    return {"conditions": [f"{f} {op} {v}" for f, op, v in conds], "side": fam["side"], "matches_now": matches_now,
            "caveat": "One ad-hoc test, no multiple-testing correction: the p-value is optimistic. Confirm on holdout and live.",
            **_report(fam, p, B, days)}


def compound(con, name, params=None, risk_pct=10.0, leverage=5.0, week_days=7, start=10.0, B=None):
    """What a small account does if it takes EVERY signal of this setup: each trade puts risk_pct of the
    current balance in as margin at `leverage` (so a trade's P&L is balance x risk x leverage x return),
    compounding in signal order through every rolling window of week_days. Returns the distribution of
    weekly multiples, the chance of 10x, and the chance of ruin (ending below a fifth of the start).
    A trade whose loss would exceed the margin is a liquidation: the margin is lost, no more."""
    fam = BY_NAME[name]
    p = {**DEFAULTS, **{k: v[0] for k, v in fam["grid"].items()}, **(chosen_params(con, name) or {}), **(params or {})}
    B = B or _all_bars(con)
    tr = [x for b in B for x in _trades(b, fam, p)]
    return {"pattern": name, "params": p, **_compound(tr, risk_pct, leverage, week_days, start)}


def _compound(tr, risk_pct, leverage, week_days=7, start=10.0, overlap_ms=4 * 3_600_000):
    """Signals often fire on many coins in the same few hours (a market-wide flush). One account can't put
    risk_pct of itself into each of them in turn, so trades that start within overlap_ms of a group's first one
    share that slice: the group moves the balance by the average of its members, once."""
    tr = sorted(tr, key=lambda x: x[2])
    if len(tr) < 10:
        return {"weeks": 0, "trades": len(tr)}
    f, L = risk_pct / 100, leverage
    groups, cur, t0 = [], [], None
    for x in tr:
        if cur and x[2] - t0 >= overlap_ms:
            groups.append((t0, cur)); cur = []
        if not cur:
            t0 = x[2]
        cur.append(max(-1.0, L * x[0]) * f)            # fraction of balance won/lost; margin is the floor
    groups.append((t0, cur))
    gains = np.array([float(np.mean(g)) for _, g in groups])
    t = np.array([g[0] for g in groups])
    W = week_days * DAY
    starts = np.arange(t[0], t[-1] - W + 1, DAY)
    mult = []
    for s in starts:
        m = (t >= s) & (t < s + W)
        mult.append(float(np.prod(1 + gains[m])) if m.any() else 1.0)
    mult = np.array(mult)
    return {"risk_pct": risk_pct, "leverage": leverage, "start_usd": start, "trades": len(tr), "groups": len(groups),
            "weeks": len(mult), "trades_per_week": round(len(tr) / ((t[-1] - t[0]) / W), 1),
            "median_multiple": round(float(np.median(mult)), 3), "p10_multiple": round(float(np.percentile(mult, 10)), 3),
            "p90_multiple": round(float(np.percentile(mult, 90)), 3), "best_multiple": round(float(mult.max()), 3),
            "worst_multiple": round(float(mult.min()), 3),
            "median_end_usd": round(start * float(np.median(mult)), 2),
            "chance_of_10x": round(float((mult >= 10).mean()), 3), "chance_of_doubling": round(float((mult >= 2).mean()), 3),
            "chance_of_ruin": round(float((mult <= 0.2).mean()), 3), "chance_of_loss": round(float((mult < 1).mean()), 3),
            "max_single_loss_pct_of_balance": round(float(-gains.min() * 100), 1)}


def chosen_params(con, name):
    r = con.execute("SELECT stats_json FROM volume_patterns WHERE name=?", (name,)).fetchone()
    return json.loads(r[0]).get("params") if r else None


def regime_stats(con, tr):
    """A setup's trades split by BTC's regime when each fired. A regime is blocked when the setup lost there over at
    least 20 trades. ponytail: judged on the same history the setup was chosen on; the live record re-grades it daily."""
    by = {}
    for x, k in zip(tr, _regime_of(regime(con), [x[2] for x in tr])):
        by.setdefault(str(k), []).append(x[0])
    return {k: {"n": len(v), "mean_pct": round(float(np.mean(v)) * 100, 3), "win_rate": round(float(np.mean(np.array(v) > 0)), 3),
                "blocked": bool(len(v) >= 20 and np.mean(v) < 0)} for k, v in by.items()}


def live_record(con, name, params=None):
    """The forward test: closed live signals of this family (with its current parameters), and the newest 30 alone."""
    tr = live_trades(con, name, params)
    s = _stats(tr)
    if len(tr) >= 30:
        s["last30_mean_pct"] = round(float(np.mean([x[0] for x in sorted(tr, key=lambda x: x[2])[-30:]])) * 100, 3)
    s["open"] = con.execute("SELECT COUNT(*) FROM volume_signals WHERE pattern=? AND status='open'", (name,)).fetchone()[0]
    return s


def live_trades(con, name, params=None):
    rows = con.execute("SELECT ret_pct, signal_t, coin, params_json FROM volume_signals WHERE pattern=? AND status='closed'",
                       (name,)).fetchall()
    pj = json.dumps(params, sort_keys=True) if params else None
    return [(r["ret_pct"] / 100, r["signal_t"] // DAY, r["signal_t"], r["coin"]) for r in rows if pj is None or r["params_json"] == pj]


def best_sizing(tr, G):
    """The sizing that maximizes the typical (median) weekly multiple while keeping the chance of ruin
    at or below the goal limit. None when nothing qualifies."""
    best = None
    for risk in (10, 25, 50, 100):
        for lev in (3, 5, 10, 20):
            c = _compound(tr, risk, lev, G["week_days"], G["start_usd"])
            if c.get("weeks") and c["chance_of_ruin"] <= G["max_ruin"] and (best is None or c["median_multiple"] > best["median_multiple"]):
                best = c
    return best


def check_goal(con, cfg, B=None, trades=None):
    """The routine behind the goal: for every setup, the best honest sizing on history AND on the live record.
    Achieved only when the LIVE record (enough closed signals) compounds to the target in a typical week within
    the ruin limit. Backtests cannot achieve it: a search over enough combinations always finds a lucky one."""
    G = cfg["volume"]["goal"]
    target = G["target_usd"] / G["start_usd"]
    B = B or _all_bars(con)
    rows, achieved = [], []
    for fam in FAMILIES:
        p = chosen_params(con, fam["name"]) or {**DEFAULTS, **{k: v[0] for k, v in fam["grid"].items()}}
        tr = (trades or {}).get(fam["name"]) or [x for b in B for x in _trades(b, fam, p)]
        h = best_sizing(tr, G)
        lt = live_trades(con, fam["name"], p)
        lv = best_sizing(lt, G) if len(lt) >= cfg["volume"]["live_min_trades"] else None
        rows.append({"pattern": fam["name"], "params": p, "history": h, "live": lv, "live_trades": len(lt)})
        if lv and lv["median_multiple"] >= target:
            achieved.append(fam["name"])
    rows.sort(key=lambda r: -((r["live"] or r["history"] or {}).get("median_multiple") or 0))
    status = {"v": 2, "target": f"${G['start_usd']:g} to ${G['target_usd']:g} in {G['week_days']} days", "target_multiple": target,
              "achieved": bool(achieved), "achieved_by": achieved, "checked": now_ms(),
              "best": rows[0] if rows else None, "setups_tried": len(rows), "rows": rows[:8]}
    prev = kv_get(con, "volume_goal") or {}
    kv_set(con, "volume_goal", status)
    if achieved and not prev.get("achieved"):
        event(con, "system", f"GOAL REACHED on the live record: {', '.join(achieved)} compound to the target in a typical week.")
        notify.send("EdgeLab: goal reached", f"{', '.join(achieved)}: live signals compound ${G['start_usd']:g} to "
                                             f"${G['target_usd']:g} in {G['week_days']} days within the ruin limit.")
    return status


def _decide(hist, live, V):
    """Live results outrank history once there are enough of them: that is the self-correction."""
    if live.get("n", 0) >= V["live_min_trades"]:
        if live.get("last30_mean_pct", 0) < 0:
            return "rejected", f"live: switched off, its last 30 signals averaged {live['last30_mean_pct']:+.2f}% (re-checked daily)"
        if live["mean_pct"] > 0 and live["p_day"] <= 0.1:
            return "active", f"live: {live['n']} trades, {live['mean_pct']:+.2f}% avg, p={live['p_day']}"
        if live["mean_pct"] > 0:
            return "candidate", f"live: positive ({live['mean_pct']:+.2f}%) but not yet significant"
        return "rejected", f"live: {live['n']} trades averaged {live['mean_pct']:+.2f}%"
    if hist.get("validated"):
        return ("active" if hist["all"]["p_day"] <= 0.05 else "candidate"), "history: passed FDR and holdout"
    if hist["all"].get("n", 0) < V["min_trades"] or hist["all"].get("days", 0) < V["min_days"]:
        return "insufficient", "history: too few trades or days"
    if hist.get("consistent"):
        return "candidate", "history: positive in both halves, not significant after correction"
    return "rejected", "history: not positive in both halves"


def mine(con, cfg=None):
    """Backtest every family x parameter combination, pick each family's parameters by discovery (BH across all
    tests) confirmed on holdout, fold in the live record, and store the result: the knowledge base."""
    cfg = cfg or config.load()
    V = cfg["volume"]
    B = _all_bars(con)
    if not B:
        return {"status": "no 15m candles"}
    tmin, tmax = min(b["t"].min() for b in B), max(b["t"].max() for b in B)
    cutoff = tmin + (tmax - tmin) * 0.7
    tests = []
    for fam in FAMILIES:
        grid = {**GRID, **fam["grid"]}
        for combo in itertools.product(*grid.values()):
            time.sleep(0)   # let the dashboard answer a request between combinations
            p = dict(zip(grid.keys(), combo))
            tr = [x for b in B for x in _trades(b, fam, p)]
            d, h = [x for x in tr if x[2] < cutoff], [x for x in tr if x[2] >= cutoff]
            sd, sh = _stats(d, ci=False), _stats(h, ci=False)
            tests.append({"family": fam["name"], "params": p, "all": _stats(tr, ci=False), "discovery": sd, "holdout": sh,
                          "p": sd.get("p_day", 1.0) if sd.get("n", 0) >= V["min_trades"] else 1.0})
    for t, q in zip(tests, bh_qvalues([t["p"] for t in tests])):
        t["q"] = round(float(q), 4)
    ts, out, chosen_trades = now_ms(), [], {}
    con.execute(f"DELETE FROM volume_patterns WHERE name NOT IN ({','.join('?' * len(FAMILIES))})", [f["name"] for f in FAMILIES])
    for fam in FAMILIES:
        mine_ = [t for t in tests if t["family"] == fam["name"]]
        pos = [t for t in mine_ if t["all"].get("n", 0) >= V["min_trades"] and t["discovery"].get("mean_pct", 0) > 0
               and t["holdout"].get("mean_pct", 0) > 0 and t["holdout"].get("n", 0) >= 10]
        ok = [t for t in pos if t["q"] <= 0.1]
        if ok or pos:
            best = max(ok or pos, key=lambda t: t["discovery"]["t_day"])
        else:   # keep what was chosen before (so the live record stays comparable), else the defaults
            prev = chosen_params(con, fam["name"]) or {**DEFAULTS, **{k: v[0] for k, v in fam["grid"].items()}}
            best = min(mine_, key=lambda t: sum(abs(t["params"][k] - prev.get(k, t["params"][k])) for k in t["params"]))
        p = best["params"]
        tr = chosen_trades[fam["name"]] = [x for b in B for x in _trades(b, fam, p)]
        hist = {"validated": bool(ok), "consistent": bool(pos), "q": best["q"], "all": _stats(tr),
                "discovery": _stats([x for x in tr if x[2] < cutoff]), "holdout": _stats([x for x in tr if x[2] >= cutoff])}
        live = live_record(con, fam["name"], p)
        status, why = _decide(hist, live, V)
        stats = {"params": p, "history": hist, "live": live, "why": why, "coins": len(B), "regimes": regime_stats(con, tr),
                 "days": round((tmax - tmin) / DAY), "hold_hours": p["hold"] / 4, "tests": len(mine_),
                 "alternatives": sorted([{"params": t["params"], "q": t["q"], "mean_pct": t["all"].get("mean_pct"),
                                          "holdout_mean_pct": t["holdout"].get("mean_pct"), "n": t["all"].get("n", 0)}
                                         for t in (ok or pos)], key=lambda a: -(a["mean_pct"] or 0))[:5]}
        con.execute("INSERT OR REPLACE INTO volume_patterns VALUES(?,?,?,?,?,?,?)",
                    (fam["name"], fam["side"], int(p["hold"]), fam["desc"], status, ts, json.dumps(stats)))
        out.append({"pattern": fam["name"], "status": status, "params": p, "trades": hist["all"].get("n", 0),
                    "mean_pct": hist["all"].get("mean_pct"), "holdout_mean_pct": hist["holdout"].get("mean_pct"),
                    "live_n": live.get("n", 0), "live_mean_pct": live.get("mean_pct"), "why": why})
    con.commit()
    journal(con, "run", "volume patterns", out, "volume")
    goal = check_goal(con, cfg, B, chosen_trades)
    journal(con, "run", "goal check", goal, "volume,goal")
    return {"patterns": out, "coins": len(B), "days": round((tmax - tmin) / DAY), "tests": len(tests), "goal": goal}


def knowledge_base(con):
    rows = con.execute("SELECT * FROM volume_patterns ORDER BY status, name").fetchall()
    return [{**{k: r[k] for k in ("name", "side", "hold_bars", "description", "status", "updated")},
             **json.loads(r["stats_json"])} for r in rows]


def _price(con, coin, fallback, max_age_ms=None):
    """Price now: the live trade stream (seconds old), else the last market snapshot, else the candle close."""
    from . import daemon
    if daemon.MARKET is not None and daemon.MARKET.px.get(coin):
        return float(daemon.MARKET.px[coin])
    m = kv_get(con, "markets") or {}
    if m.get("at") and time.time() - m["at"] < 120:
        for x in m.get("coins", []):
            if x.get("coin") == coin and x.get("px"):
                return float(x["px"])
    r = con.execute("SELECT mark, t FROM asset_ctx WHERE coin=? ORDER BY t DESC LIMIT 1", (coin,)).fetchone()
    if r and r["mark"] and now_ms() - r["t"] < 10 * 60_000:
        return float(r["mark"])
    for iv in ("1m", "15m"):
        c = con.execute("SELECT c, t FROM candles WHERE coin=? AND interval=? ORDER BY t DESC LIMIT 1", (coin, iv)).fetchone()
        if c and c[0] and (max_age_ms is None or now_ms() - c[1] < max_age_ms):
            return float(c[0])      # the trade stream writes 1m candles for every coin, snapshots only for traded ones
    return float(fallback) if fallback else None


def last_price(con, coin):
    """Latest price for a coin from any source EdgeLab has, or None."""
    return _price(con, coin, None)


def scan(con, cfg=None, now=None):
    """Check the last closed candle of every coin against every family. Every match is recorded as a signal
    (the forward test); matches on active families also become opportunities (alerts)."""
    from .opportunities import _push_allowed
    cfg = cfg or config.load()
    V, now = cfg["volume"], now or now_ms()
    kb = {r["name"]: (r["status"], json.loads(r["stats_json"])) for r in con.execute("SELECT name, status, stats_json FROM volume_patterns")}
    alert_score = {"active": V["active_score"]} | ({"candidate": V["candidate_score"]} if V["show_candidates"] else {})
    seen = kv_get(con, "volume_scan", {})
    signals, alerts = [], []
    for coin in [r[0] for r in con.execute("SELECT DISTINCT coin FROM candles WHERE interval='15m'")]:
        b = bars(con, coin, limit=200)
        if b is None:
            continue
        b = b[b["t"] + BAR <= now]           # closed candles only
        if b.empty or seen.get(coin) == int(b["t"].iloc[-1]):
            continue
        seen[coin] = int(b["t"].iloc[-1])
        last = b.iloc[-1:]
        if not np.isfinite(last["ratio"].iloc[0]) or last["ratio"].iloc[0] < min(GRID["ratio"]):
            continue
        try:   # this candle's open interest and Binance close, so the OI and gap setups see what the backtest saw
            from . import binance
            if binance.refresh_coin(con, coin):
                b = bars(con, coin, limit=200)
                b = b[b["t"] + BAR <= now]
                last = b.iloc[-1:]
        except Exception as e:
            log.warning("binance refresh %s: %s", coin, e)
        reg = str(last["regime"].iloc[0])
        conf = {}
        px = None
        for fam in FAMILIES:
            status, st = kb.get(fam["name"], (None, {}))
            p = st.get("params") or {**DEFAULTS, **{k: v[0] for k, v in fam["grid"].items()}}
            if not bool(matches(last, fam, p).iloc[0]):
                continue
            if con.execute("SELECT 1 FROM volume_signals WHERE pattern=? AND coin=? AND status='open'", (fam["name"], coin)).fetchone():
                continue
            px = px or _price(con, coin, last["c"].iloc[0])
            if fam["side"] not in conf:
                try:
                    from .signals import confluence
                    conf[fam["side"]] = confluence(con, coin, fam["side"])
                except Exception as e:
                    log.warning("confluence %s: %s", coin, e)
                    conf[fam["side"]] = {"net": 0, "agree": 0, "against": 0, "factors": []}
            cf = conf[fam["side"]]
            blocked = (st.get("regimes") or {}).get(reg, {}).get("blocked", False)
            sgn = 1 if fam["side"] == "LONG" else -1
            stop_px, exit_ts = px * (1 - sgn * p["stop"] / 100), now + int(p["hold"]) * BAR
            target_px = px * (1 + sgn * p["target"] / 100) if p.get("target") else None
            cur = con.execute("""INSERT INTO volume_signals(ts,pattern,params_json,coin,side,signal_t,entry_px,stop_px,exit_ts,status,target_px,factors)
                                 VALUES(?,?,?,?,?,?,?,?,?,'open',?,?)""",
                              (now, fam["name"], json.dumps(p, sort_keys=True), coin, fam["side"], int(last["t"].iloc[0]),
                               px, stop_px, exit_ts, target_px, json.dumps({**cf, "regime": reg, "blocked": blocked})))
            con.commit()   # the next family's evidence check makes network calls: don't hold the write lock meanwhile
            signals.append((coin, fam["name"]))
            sid = cur.lastrowid
            if status not in alert_score or blocked or con.execute(
                    "SELECT 1 FROM opportunities WHERE coin=? AND status='open' AND address LIKE 'pattern:%'", (coin,)).fetchone():
                continue
            h = st.get("history", {}).get("all", {})
            lv = st.get("live", {})
            reasons = [describe(fam, p),
                       f"Volume {last['ratio'].iloc[0]:.1f}x the prior day's typical candle, prior 4h move {last['z4h'].iloc[0]:+.1f} sigma",
                       f"Backtest: {h.get('n', 0)} trades, {h.get('win_rate', 0):.0%} won, {h.get('mean_pct', 0):+.2f}% average after fees"
                       + (f"; live so far: {lv['n']} trades, {lv['mean_pct']:+.2f}%" if lv.get("mean_pct") is not None else
                          f"; live so far: {lv['n']} trades" if lv.get("n") else "") + f". Status: {status}",
                       f"Live evidence: {cf['agree']} sign{'s' if cf['agree'] != 1 else ''} agree, {cf['against']} against (recorded, not scored)",
                       "Passed the unseen-year test in this market trend" if fam["name"] in HELD_UP and reg in HELD_UP[fam["name"]]
                       else "Has not passed the unseen-year test: shown for research, never alerted"]
            S = cfg.get("signals", {})
            # only setups that passed the walk-forward test (HELD_UP) may score 70; none reach the alert tier
            held_up = fam["name"] in HELD_UP and reg in HELD_UP[fam["name"]]
            score = 70 if held_up else 45
            push = ((status == "active" and V["push"] or status == "candidate" and V["push_candidates"])
                    and score >= S.get("top_score", 80) and _push_allowed(con, cfg))
            details = {"pattern": fam["name"], "signal_id": sid, "alert_px": px, "stop_px": stop_px, "exit_ts": exit_ts,
                       "factors": cf, "regime": reg, "setup_status": status,
                       "plan": {"entry_now": px, "stop_px": stop_px, "target_px": target_px, "hold_h": p["hold"] / 4,
                                "stop_pct_from_now": p["stop"], "target_pct_from_now": p.get("target") or None,
                                "rr_now": (p["target"] / p["stop"]) if p.get("target") else None, "size_for_1pct_risk": 1 / p["stop"]}}
            cur = con.execute("""INSERT INTO opportunities(ts,address,coin,side,entry_px,notional,score,tier,reasons,details,status,pushed)
                                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                              (now, "pattern:" + fam["name"], coin, fam["side"], px, None, score, "pattern",
                               json.dumps(reasons), json.dumps(details), "open", int(push)))
            con.execute("UPDATE volume_signals SET opp_id=? WHERE id=?", (cur.lastrowid, sid))
            alerts.append((coin, fam["name"]))
            event(con, "system", f"Volume setup: {fam['side']} {coin} ({fam['name']}, {status})", coin=coin)
            if push:
                notify.send(f"{fam['side']} {coin} signal (score {score})",
                            f"{reasons[0]} Entry {px:.6g}, stop {stop_px:.6g}"
                            + (f", target {target_px:.6g}" if target_px else "") + f", at most {p['hold'] / 4:g}h. {reasons[2]}. {reasons[3]}: "
                            + "; ".join(f["text"] for f in cf["factors"] if f["v"]) + ".")
        con.commit()
    kv_set(con, "volume_scan", seen)
    return {"signals": signals, "alerts": alerts}


def close_due(con, cfg=None, now=None):
    """Close live signals (and their opportunities) at the stop, from intrabar extremes, or at the end of the hold."""
    from .opportunities import close
    cfg, now = cfg or config.load(), now or now_ms()
    n = 0
    for r in con.execute("SELECT * FROM volume_signals WHERE status='open'").fetchall():
        sgn, tgt = (1 if r["side"] == "LONG" else -1), r["target_px"]
        px = None
        for k in con.execute("SELECT l, h FROM candles WHERE coin=? AND interval='15m' AND t>? AND t+?<=? ORDER BY t",
                             (r["coin"], r["signal_t"], BAR, now)).fetchall():
            if (sgn == 1 and k["l"] <= r["stop_px"]) or (sgn == -1 and k["h"] >= r["stop_px"]):
                px = r["stop_px"]
                break
            if tgt and ((sgn == 1 and k["h"] >= tgt) or (sgn == -1 and k["l"] <= tgt)):
                px = tgt
                break
        if px is None and now >= r["exit_ts"]:
            last = con.execute("SELECT c FROM candles WHERE coin=? AND interval='15m' ORDER BY t DESC LIMIT 1", (r["coin"],)).fetchone()
            px = _price(con, r["coin"], last[0] if last else r["entry_px"])
        elif px is None:
            continue
        ret = (sgn * (px / r["entry_px"] - 1) - FEE) * 100
        con.execute("UPDATE volume_signals SET status='closed', exit_px=?, ret_pct=?, closed_ts=? WHERE id=?", (px, ret, now, r["id"]))
        con.commit()
        if r["opp_id"]:
            close(con, cfg, "pattern:" + r["pattern"], r["coin"], px)
        n += 1
    return n


def job(con, client, cfg):
    """Once per closed 15m candle (checked every minute): refresh 15m candles, close what is due, scan."""
    from .ingest import refresh_candles, tracked_coins
    boundary = now_ms() // BAR * BAR
    if boundary == kv_get(con, "volume_boundary") or now_ms() - boundary < 20_000:   # let the exchange close the candle
        return {"skipped": True}
    coins = set(tracked_coins(con, cfg))
    if cfg["volume"].get("all_binance_coins", True):   # every coin you could copy on Binance, not just the traded ones
        u = kv_get(con, "volume_universe") or {}
        if now_ms() - u.get("at", 0) > 6 * 3_600_000:
            from .daemon import stream_coins
            u = {"at": now_ms(), "coins": stream_coins(cfg)}
            kv_set(con, "volume_universe", u)
        coins |= set(u.get("coins", []))
    for c in sorted(coins):
        try:
            refresh_candles(con, client, c, "15m", cfg["discovery"]["backfill_days"])
            refresh_candles(con, client, c, "1m", 1)     # official 1m candles over the stream's provisional ones
        except Exception as e:
            log.warning("15m refresh %s failed: %s", c, e)
    out = {"closed": close_due(con, cfg), **scan(con, cfg)}
    from . import el_signals
    out["el"] = el_signals.job(con, cfg)   # consensus shorts and the funding-fade basket, forward-tested
    kv_set(con, "volume_boundary", boundary)
    return out


def showcase(con, name=None):
    """One setup fully traded out, for the Lab's stats screen: the rule in words, every trade (with how and when it
    ended), how trades ended, wins vs losses, by coin, by day, and discovery vs unseen days. The default is the best
    setup. Cached 15 minutes per setup; the backtest is the same code as everywhere else."""
    rank = {"active": 0, "candidate": 1, "insufficient": 2, "rejected": 3}
    rows = {r["name"]: r for r in con.execute("SELECT name, status, stats_json FROM volume_patterns")}
    if not rows:
        return None
    if name not in rows:
        name = min(rows.values(), key=lambda r: (rank.get(r["status"], 9),
                                                 -(json.loads(r["stats_json"])["history"]["all"].get("t_day") or 0)))["name"]
    row = rows[name]
    cache = kv_get(con, "volume_showcase2") or {}
    hit = cache.get(name)
    if hit and now_ms() - hit.get("at", 0) < 15 * 60_000 and hit.get("status") == row["status"]:
        return hit
    fam, p = BY_NAME[name], json.loads(row["stats_json"])["params"]
    B = _all_bars(con)
    tr = sorted([x for b in B for x in _trades(b, fam, p)], key=lambda x: x[2])
    r = np.array([x[0] for x in tr]) if tr else np.array([])
    wins, losses = r[r > 0], r[r <= 0]
    exits = {k: sum(1 for x in tr if x[4] == k) for k in ("target", "stop", "time")}
    by_coin = {}
    for x in tr:
        by_coin.setdefault(x[3], []).append(x[0])
    coins = sorted(({"coin": c, "n": len(v), "won": round(sum(1 for z in v if z > 0) / len(v), 3), "sum_pct": round(sum(v) * 100, 2)}
                    for c, v in by_coin.items()), key=lambda z: -z["n"])
    rule = describe(fam, p)
    out = {"pattern": name, "status": row["status"], "side": fam["side"], "params": p, "coins": len(B), "at": now_ms(),
           "rule": rule, "ratio": p["ratio"], "stop_pct": p["stop"], "target_pct": p.get("target") or 0, "hold_h": p["hold"] / 4,
           "avg_win_pct": round(float(wins.mean() * 100), 3) if len(wins) else None,
           "avg_loss_pct": round(float(losses.mean() * 100), 3) if len(losses) else None,
           "exits": exits, "by_coin": coins[:12], "coins_traded": len(coins),
           "first_t": int(tr[0][2]) if tr else None, "last_t": int(tr[-1][2]) if tr else None,
           "trades": [{"t": int(x[2]), "coin": x[3], "ret_pct": round(x[0] * 100, 2), "why": x[4], "entry": x[5], "exit": x[6], "exit_t": x[7]} for x in tr],
           "setups": [{"name": k, "status": v["status"], "side": BY_NAME[k]["side"]} for k, v in sorted(rows.items(), key=lambda kv: (rank.get(kv[1]["status"], 9), kv[0])) if k in BY_NAME],
           **{k: v for k, v in _report(fam, p, B).items() if k in ("all", "discovery", "holdout", "by_day")}}
    cache = {k: v for k, v in cache.items() if now_ms() - v.get("at", 0) < 15 * 60_000}
    cache[name] = out
    kv_set(con, "volume_showcase2", cache)
    return out


_CHECKS = {}   # coin -> (last closed candle t, result): the answer only changes when a candle closes


def setup_check(con, coin, kb=None, cache=None):
    """Would any active or candidate volume setup fire on this coin's last closed candle? Used on the
    opportunities view to say whether a trader's entry also fits the backtested setups."""
    if kb is None:
        kb = {r["name"]: (r["status"], json.loads(r["stats_json"]).get("params"))
              for r in con.execute("SELECT name, status, stats_json FROM volume_patterns") if r["status"] in ("active", "candidate")}
    if cache is not None and coin in cache:
        return cache[coin]
    last_t = con.execute("SELECT MAX(t) FROM candles WHERE coin=? AND interval='15m' AND t+?<=?", (coin, BAR, now_ms())).fetchone()[0]
    hit = _CHECKS.get(coin)
    if hit and hit[0] == last_t and (hit[1] is None or set(n["name"] for n in hit[1].get("needs", [])) == set(kb)):
        if cache is not None:
            cache[coin] = hit[1]
        return hit[1]
    out = None
    b = bars(con, coin, limit=200)
    if b is not None:
        b = b[b["t"] + BAR <= now_ms()]
    if b is not None and not b.empty:
        last = b.iloc[-1:]
        r = last.iloc[0]
        num = lambda k: round(float(r[k]), 2) if np.isfinite(float(r[k])) else None
        fires, needs = [], []
        for n, (st, p) in kb.items():
            fam = BY_NAME.get(n)
            if not fam:
                continue
            p = p or {**DEFAULTS, **{k: v[0] for k, v in fam["grid"].items()}}
            needs.append({"name": n, "side": fam["side"], "status": st, "ratio": p["ratio"], "z": p.get("z")})
            if bool(matches(last, fam, p).iloc[0]):
                fires.append({"name": n, "side": fam["side"], "status": st})
        out = {"t": int(r["t"]), "ratio": num("ratio"), "z4h": num("z4h"), "rsi": num("rsi"), "bar_z": num("bar_z"),
               "fires": fires, "needs": needs}
    _CHECKS[coin] = (last_t, out)
    if cache is not None:
        cache[coin] = out
    return out


def volume24(con, coin):
    """24h traded value (Hyperliquid, USD) from 15m candles and how it compares with the mean of the 7 days before."""
    rows = con.execute("SELECT t, v*c FROM candles WHERE coin=? AND interval='15m' AND t>=? ORDER BY t",
                       (coin, now_ms() - 8 * DAY)).fetchall()
    if len(rows) < 96:
        return None
    cut = rows[-1][0] + BAR - DAY          # the newest candle's last 24h, so a lagging feed still gives a real number
    last = sum(v for t, v in rows if t >= cut)
    prior = [v for t, v in rows if t < cut]
    days = len(prior) / 96
    avg = sum(prior) / days if days >= 1 else None
    return {"usd": round(last), "avg7_usd": round(avg) if avg else None,
            "vs_avg_pct": round((last / avg - 1) * 100) if avg else None}


def lab(con):
    """Everything the Lab tab shows."""
    sig = con.execute("SELECT * FROM volume_signals ORDER BY id DESC LIMIT 60").fetchall()
    goal = kv_get(con, "volume_goal")
    if goal and goal.get("v") != 2:      # stored before concurrent trades shared the account: recompute once
        try:
            goal = check_goal(con, config.load())
        except Exception as e:
            log.warning("goal recompute failed: %s", e)
    return {"patterns": knowledge_base(con), "goal": goal,
            "signals": [{k: r[k] for k in r.keys() if k != "params_json"} for r in sig],
            "open": con.execute("SELECT COUNT(*) FROM volume_signals WHERE status='open'").fetchone()[0],
            "closed": con.execute("SELECT COUNT(*) FROM volume_signals WHERE status='closed'").fetchone()[0]}


TIMEFRAMES = {"1m": ("1m", 60_000), "3m": ("1m", 180_000), "5m": ("1m", 300_000), "15m": ("15m", BAR),
              "1h": ("15m", 3_600_000), "4h": ("15m", 14_400_000)}   # chart timeframe -> (stored interval, bar ms); 1h/4h from 15m, which every coin has


def _bucket(rows, ms):
    out = []
    for t, o, h, l, c, v in rows:
        b = t // ms * ms
        if out and out[-1][0] == b:
            a = out[-1]
            a[2], a[3], a[4], a[5] = max(a[2], h), min(a[3], l), c, a[5] + v
        else:
            out.append([b, o, h, l, c, v])
    return out


def chart(con, coin, days=2, timeframe="15m", since=None, until=None):
    """Candles at a chart timeframe (3m/5m built from 1m, 4h from 1h) plus every live signal of this coin. The bar
    still forming is built from the live 1m candles the trade stream writes, so every timeframe moves in real time;
    `since` (ms) returns only bars from that time on, for cheap polling. 1m history exists from the day EdgeLab
    started storing it."""
    base, ms = TIMEFRAMES.get(timeframe, TIMEFRAMES["15m"])
    base_ms = TIMEFRAMES[base][1]
    start = int(since) // ms * ms if since else now_ms() - int(days) * DAY
    cs = [list(r) for r in con.execute("SELECT t,o,h,l,c,v FROM candles WHERE coin=? AND interval=? AND t>=? ORDER BY t",
                                       (coin, base, start)).fetchall()]
    if base != "1m":   # bars newer than the last exchange-refreshed base candle: from live 1m candles
        tail_from = (cs[-1][0] + base_ms) if cs else start
        tail = [list(r) for r in con.execute("SELECT t,o,h,l,c,v FROM candles WHERE coin=? AND interval='1m' AND t>=? ORDER BY t",
                                             (coin, tail_from)).fetchall()]
        cs += _bucket(tail, base_ms)
    if ms != base_ms:
        cs = _bucket(cs, ms)
    if until:
        cs = [k for k in cs if k[0] <= int(until)]
    sg = con.execute("""SELECT id, pattern, side, signal_t, entry_px, stop_px, target_px, exit_ts, status, exit_px, ret_pct, closed_ts
                        FROM volume_signals WHERE coin=? AND signal_t>=? ORDER BY signal_t""", (coin, start)).fetchall()
    return {"coin": coin, "timeframe": timeframe, "bar_ms": ms, "candles": cs, "signals": [dict(r) for r in sg], "at": now_ms()}
