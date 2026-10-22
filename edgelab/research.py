"""Long-history research, run on any machine with its own database (never the live one):

1. setups(): every volume setup backtested on years of Binance 15m candles and funding, split by BTC regime and by
   quarter, with the evidence that can be rebuilt historically (taker flow, funding crowding). Same feature and trade
   code as the live scanner (volume.bars / volume._trades), so results are comparable.
2. copies(): trader trades (from the live server's /api/research_trades) replayed as a copier would get them:
   in and out at Binance 1m opens `delay` minutes after the trader, after fees.

    python -m edgelab.research download <research.db> <coins.json> [years]
    python -m edgelab.research setups <research.db> <params.json> <out.json>
    python -m edgelab.research copies <research.db> <trades.json> <out.json> [delay_min]
"""
import json
import sys
import time

import numpy as np
import pandas as pd
import requests

from . import volume
from .binance import FAPI, symbol_map, to_binance, refresh as refresh_symbols
from .db import connect, now_ms

BAR = volume.BAR
S = requests.Session()


def _get(path, **params):
    """Binance futures GET, backing off when the per-minute weight gets close to the 2400 limit."""
    for attempt in range(6):
        r = S.get(FAPI + path, params=params, timeout=30)
        used = int(r.headers.get("X-MBX-USED-WEIGHT-1M", 0))
        if r.status_code in (418, 429):
            time.sleep(int(r.headers.get("Retry-After", 30)))
            continue
        r.raise_for_status()
        if used > 1800:
            time.sleep(15)
        return r.json()
    raise RuntimeError("Binance kept rate limiting")


def download(db, coins, years=2.0):
    """15m candles (+ taker buy share) and funding for each coin, oldest missing first. Resumable."""
    con = connect(db)
    con.execute("CREATE TABLE IF NOT EXISTS taker(coin TEXT, t INTEGER, buy_share REAL, PRIMARY KEY(coin, t))")
    refresh_symbols(con)
    smap, start0 = symbol_map(con), now_ms() - int(years * 365 * 86_400_000)
    for k, coin in enumerate(coins):
        sym = to_binance(coin, smap)
        if not sym:
            continue
        last = con.execute("SELECT MAX(t) FROM candles WHERE coin=? AND interval='15m'", (coin,)).fetchone()[0]
        start, n = (last + BAR) if last else start0, 0
        scale = 1000 if sym.startswith("1000000") else 1   # per-million symbols, quoted for 1000 like Hyperliquid 'k'
        while start < now_ms() - BAR:
            rows = _get("/fapi/v1/klines", symbol=sym, interval="15m", limit=1500, startTime=start)
            closed = [x for x in rows if x[6] < now_ms()]
            if not closed:
                break
            con.executemany("INSERT OR REPLACE INTO candles VALUES(?,'15m',?,?,?,?,?,?)",
                            [(coin, int(x[0]), float(x[1]) / scale, float(x[2]) / scale, float(x[3]) / scale,
                              float(x[4]) / scale, float(x[5]) * scale) for x in closed])
            con.executemany("INSERT OR REPLACE INTO taker VALUES(?,?,?)",
                            [(coin, int(x[0]), float(x[10]) / float(x[7]) if float(x[7]) else None) for x in closed])
            con.commit()
            n += len(closed)
            if len(rows) < 1500:
                break
            start = int(rows[-1][0]) + BAR
        lastf = con.execute("SELECT MAX(t) FROM funding WHERE coin=?", (coin,)).fetchone()[0]
        fs = (lastf + 1) if lastf else start0
        while fs < now_ms():
            rows = _get("/fapi/v1/fundingRate", symbol=sym, startTime=fs, limit=1000)
            if not rows:
                break
            # Binance pays every 8h (some coins 4h); the setups use Hyperliquid's hourly rate, so store per hour
            con.executemany("INSERT OR REPLACE INTO funding VALUES(?,?,?,NULL)",
                            [(coin, int(x["fundingTime"]), float(x["fundingRate"]) / 8) for x in rows])
            con.commit()
            if len(rows) < 1000:
                break
            fs = int(rows[-1]["fundingTime"]) + 1
        print(f"{k + 1}/{len(coins)} {coin}: +{n} candles", flush=True)
    con.close()


def _summ(r):
    r = np.asarray(r, float)
    return {"n": int(len(r)), "won": round(float((r > 0).mean()), 3) if len(r) else None,
            "avg_pct": round(float(r.mean()) * 100, 3) if len(r) else None, "sum_pct": round(float(r.sum()) * 100, 1)}


def setups(db, params, keep_rows=False):
    """Every family with its live parameters on the whole history. Returns per-family results and evidence tests."""
    con = connect(db)
    coins = [r[0] for r in con.execute("SELECT DISTINCT coin FROM candles WHERE interval='15m'")]
    rows = []
    for coin in coins:
        b = volume.bars(con, coin)
        if b is None:
            continue
        tk = pd.read_sql_query("SELECT t, buy_share FROM taker WHERE coin=?", con, params=(coin,))
        b = b.merge(tk, on="t", how="left")
        pos = {int(t): i for i, t in enumerate(b["t"].values)}
        for fam in volume.FAMILIES:
            p = {**volume.DEFAULTS, **{k: v[0] for k, v in fam["grid"].items()}, **(params.get(fam["name"]) or {})}
            for tr in volume._trades(b, fam, p):
                i = pos[int(tr[2])]
                x = b.iloc[i]
                rows.append({"pattern": fam["name"], "side": fam["side"], "coin": coin, "t": int(tr[2]), "ret": tr[0], "why": tr[4],
                             "regime": x["regime"], "ratio": x["ratio"], "z4h": x["z4h"], "rsi": x["rsi"],
                             "buy_share": x["buy_share"], "funding_apr": x["funding"] * 24 * 365 * 100 if pd.notna(x["funding"]) else None})
    con.close()
    df = pd.DataFrame(rows)
    df["q"] = pd.to_datetime(df["t"], unit="ms").dt.to_period("Q").astype(str)
    sg = np.where(df["side"] == "LONG", 1, -1)
    df["flow"] = np.select([df["buy_share"] > 0.6, df["buy_share"] < 0.4], [1, -1], 0) * sg   # +1 = taker flow agreed
    crowd = np.select([df["funding_apr"] > 30, df["funding_apr"] < -10], [1, -1], 0)          # +1 = longs crowded
    df["fund"] = -crowd * sg
    df["extended"] = (df["z4h"].abs() > 1.9) | (df["rsi"] > 78) | (df["rsi"] < 22)
    out = {}
    for name, g in df.groupby("pattern"):
        out[name] = {"side": g["side"].iloc[0], "params": params.get(name), "all": _summ(g["ret"]),
                     "by_regime": {k: _summ(v["ret"]) for k, v in g.groupby("regime")},
                     "by_quarter": {k: _summ(v["ret"]) for k, v in g.groupby("q")},
                     "quarters_positive": f"{sum(v['ret'].mean() > 0 for _, v in g.groupby('q'))}/{g['q'].nunique()}",
                     "flow": {int(k): _summ(v["ret"]) for k, v in g.groupby("flow")},
                     "funding": {int(k): _summ(v["ret"]) for k, v in g.groupby("fund")},
                     "extended": {bool(k): _summ(v["ret"]) for k, v in g.groupby("extended")},
                     "exits": g["why"].value_counts().to_dict()}
    if keep_rows:
        df.to_pickle(keep_rows)
    span = (pd.to_datetime(df["t"].min(), unit="ms").date().isoformat(), pd.to_datetime(df["t"].max(), unit="ms").date().isoformat())
    return {"span": span, "coins": len(coins), "trades": len(df), "families": out,
            "flow_all": {int(k): _summ(v["ret"]) for k, v in df.groupby("flow")},
            "funding_all": {int(k): _summ(v["ret"]) for k, v in df.groupby("fund")},
            "extended_all": {bool(k): _summ(v["ret"]) for k, v in df.groupby("extended")}}


def _minute_opens(con, coin, sym, stamps, scale):
    """Binance 1m opens at the given minute stamps, fetched in 1500-minute windows covering them (cached in candles 'bn1m')."""
    need = sorted(set(stamps))
    have = {int(r[0]): r[1] for r in con.execute(
        "SELECT t, o FROM candles WHERE coin=? AND interval='bn1m' AND t>=? AND t<=?", (coin, need[0], need[-1]))} if need else {}
    todo = [t for t in need if t not in have]
    while todo:
        start = todo[0]
        rows = _get("/fapi/v1/klines", symbol=sym, interval="1m", limit=1500, startTime=start)
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,'bn1m',?,?,?,?,?,?)",
                        [(coin, int(x[0]), float(x[1]) / scale, float(x[2]) / scale, float(x[3]) / scale, float(x[4]) / scale, float(x[5])) for x in rows])
        con.commit()
        for x in rows:
            have[int(x[0])] = float(x[1]) / scale
        end = start + 1500 * 60_000
        todo = [t for t in todo if t >= end and t not in have]
    return have


def copies(db, trades, delay_min=2):
    """Replay trader trades as a copier: in at the 1m open `delay_min` after the trader's entry, out the same delay after
    their exit, 0.1% round-trip fees. Adds BTC regime at entry from the research DB."""
    con = connect(db)
    smap = symbol_map(con)
    d = delay_min * 60_000
    df = pd.DataFrame(trades)
    df = df[df["exit_time"] - df["entry_time"] > d]   # trades shorter than the delay can't be copied
    R = volume.regime(con)
    out = []
    for k, (coin, g) in enumerate(df.groupby("coin")):
        sym = to_binance(coin, smap)
        if not sym:
            continue
        scale = 1000 if sym.startswith("1000000") else 1
        m = lambda t: (int(t) + d) // 60_000 * 60_000 + 60_000   # the first full minute after the delay
        opens = _minute_opens(con, coin, sym, [m(t) for t in g["entry_time"]] + [m(t) for t in g["exit_time"]], scale)
        for r in g.itertuples():
            a, b = opens.get(m(r.entry_time)), opens.get(m(r.exit_time))
            if not a or not b:
                continue
            sgn = 1 if r.direction == "long" else -1
            out.append({**r._asdict(), "copy_entry": a, "copy_exit": b,
                        "copy_pct": (sgn * (b / a - 1) - 0.001) * 100, "trader_pct": r.ret * 100,
                        "entry_gap_pct": (a / r.entry_px - 1) * 100 * sgn,   # + = copier paid a worse price than the trader
                        "regime": str(volume._regime_of(R, [int(r.entry_time)])[0])})
        print(f"{k + 1}/{df['coin'].nunique()} {coin}: {len(g)} trades", flush=True)
    con.close()
    return out


if __name__ == "__main__":
    cmd, db = sys.argv[1], sys.argv[2]
    if cmd == "download":
        download(db, json.load(open(sys.argv[3])), float(sys.argv[4]) if len(sys.argv) > 4 else 2.0)
    elif cmd == "setups":
        json.dump(setups(db, json.load(open(sys.argv[3]))), open(sys.argv[4], "w"), indent=1, default=str)
    elif cmd == "copies":
        res = copies(db, json.load(open(sys.argv[3]))["trades"], int(sys.argv[5]) if len(sys.argv) > 5 else 2)
        json.dump(res, open(sys.argv[4], "w"), default=str)
