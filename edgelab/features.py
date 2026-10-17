"""Label the market context at any moment, using only data available BEFORE that moment.
The same function labels historical trade entries and "right now" for live checks, so
what the miner learned and what the checker sees are defined identically."""
import numpy as np
import pandas as pd

from .db import now_ms

HOUR = 3_600_000
FEATURES = ["session", "weekend", "trend", "vol_regime", "move_24h", "funding", "range_pos", "oi_trend", "flow"]

# Hourly funding: Hyperliquid's baseline is ~0.00125%/hr (0.0000125).
FUNDING_NEG, FUNDING_HOT = -0.000005, 0.00003


def load_market(con, coin):
    c = pd.read_sql_query("SELECT t,o,h,l,c FROM candles WHERE coin=? AND interval='1h' ORDER BY t",
                          con, params=(coin,))
    if len(c) < 60:
        return None
    c["close_t"] = c["t"] + HOUR
    lr = np.log(c["c"]).diff()
    c["ema20"] = c["c"].ewm(span=20, adjust=False).mean()
    c["ema50"] = c["c"].ewm(span=50, adjust=False).mean()
    c["vol24"] = lr.rolling(24).std()
    c["vol_pct"] = c["vol24"].rolling(720, min_periods=200).rank(pct=True)
    c["ret24"] = c["c"] / c["c"].shift(24) - 1
    c["hi24"] = c["h"].rolling(24).max()
    c["lo24"] = c["l"].rolling(24).min()
    fu = pd.read_sql_query("SELECT t, rate FROM funding WHERE coin=? ORDER BY t", con, params=(coin,))
    oi = pd.read_sql_query("SELECT t, oi FROM asset_ctx WHERE coin=? ORDER BY t", con, params=(coin,))
    fl = pd.read_sql_query("SELECT t, buy_ntl, sell_ntl FROM flow_1m WHERE coin=? ORDER BY t", con, params=(coin,))
    return {"c": c, "fu": fu, "oi": oi, "fl": fl}


def _asof(ts_arr, query, max_age):
    """Index of last ts <= query, or -1 if none / too stale."""
    idx = np.searchsorted(ts_arr, query, side="right") - 1
    ok = idx >= 0
    idx_c = np.where(ok, idx, 0)
    if len(ts_arr):
        ok &= (query - ts_arr[idx_c]) <= max_age
    else:
        ok &= False
    return np.where(ok, idx, -1)


def label(mk, times):
    """Return DataFrame of categorical features for epoch-ms times (vectorized)."""
    times = np.asarray(times, dtype=np.int64)
    n = len(times)
    dt = pd.to_datetime(times, unit="ms", utc=True)
    hour = dt.hour.values
    out = pd.DataFrame(index=range(n))
    out["session"] = np.select([hour < 7, hour < 13, hour < 20], ["asia", "europe", "us"], "late")
    out["weekend"] = np.where(dt.dayofweek.values >= 5, "yes", "no")
    for col in FEATURES[2:]:
        out[col] = "na"
    if mk is None:
        return out

    c = mk["c"]
    i = _asof(c["close_t"].values, times, 2 * HOUR)
    v = i >= 0
    ii = np.where(v, i, 0)
    cl, e20, e50 = c["c"].values[ii], c["ema20"].values[ii], c["ema50"].values[ii]
    vol, vpct, r24 = c["vol24"].values[ii], c["vol_pct"].values[ii], c["ret24"].values[ii]
    hi, lo = c["hi24"].values[ii], c["lo24"].values[ii]

    trend = np.select([(cl > e50) & (e20 > e50), (cl < e50) & (e20 < e50)], ["up", "down"], "range")
    out["trend"] = np.where(v & (i >= 50), trend, "na")

    vr = np.select([vpct < 1 / 3, vpct > 2 / 3], ["low", "high"], "mid")
    out["vol_regime"] = np.where(v & ~np.isnan(vpct), vr, "na")

    with np.errstate(divide="ignore", invalid="ignore"):
        z = r24 / (vol * np.sqrt(24))
        rp = (cl - lo) / (hi - lo)
    mv = np.select([z < -1.5, z > 1.5], ["flush", "pump"], "normal")
    out["move_24h"] = np.where(v & np.isfinite(z), mv, "na")
    rpos = np.select([rp < 0.25, rp > 0.75], ["low", "high"], "mid")
    out["range_pos"] = np.where(v & np.isfinite(rp), rpos, "na")

    fu = mk["fu"]
    j = _asof(fu["t"].values, times, 2 * HOUR)
    rate = fu["rate"].values[np.where(j >= 0, j, 0)] if len(fu) else np.zeros(n)
    fb = np.select([rate < FUNDING_NEG, rate > FUNDING_HOT], ["negative", "hot"], "neutral")
    out["funding"] = np.where(j >= 0, fb, "na")

    oi = mk["oi"]
    if len(oi) > 1:
        a = _asof(oi["t"].values, times, 15 * 60_000)
        b = _asof(oi["t"].values, times - 4 * HOUR, 15 * 60_000)
        ok = (a >= 0) & (b >= 0)
        oa = oi["oi"].values[np.where(ok, a, 0)]
        ob = oi["oi"].values[np.where(ok, b, 0)]
        with np.errstate(divide="ignore", invalid="ignore"):
            ch = oa / ob - 1
        ot = np.select([ch > 0.02, ch < -0.02], ["rising", "falling"], "flat")
        out["oi_trend"] = np.where(ok & np.isfinite(ch), ot, "na")

    fl = mk["fl"]
    if len(fl):
        t = fl["t"].values
        cb = np.concatenate([[0], np.cumsum(fl["buy_ntl"].values)])
        cs = np.concatenate([[0], np.cumsum(fl["sell_ntl"].values)])
        lo_i = np.searchsorted(t, times - HOUR, side="left")
        hi_i = np.searchsorted(t, times, side="left")
        b, s = cb[hi_i] - cb[lo_i], cs[hi_i] - cs[lo_i]
        tot = b + s
        with np.errstate(divide="ignore", invalid="ignore"):
            imb = (b - s) / tot
        fb2 = np.select([imb > 0.1, imb < -0.1], ["buyers", "sellers"], "balanced")
        out["flow"] = np.where((hi_i - lo_i) >= 30, fb2, "na")  # need >=30 min of data
    return out


def _sparse(arr, fn):
    """Sparse table for O(1) range min/max queries over many trades at once."""
    tab = [arr]
    k = 1
    while (1 << k) <= len(arr):
        prev = tab[-1]
        tab.append(fn(prev[:-(1 << (k - 1))], prev[(1 << (k - 1)):]))
        k += 1
    return tab


def _range_query(tab, fn, a, b):
    """fn over arr[a:b] for arrays of (a, b) with b > a."""
    length = b - a
    k = np.floor(np.log2(length)).astype(int)
    out = np.empty(len(a))
    for kk in np.unique(k):
        m = k == kk
        t = tab[kk]
        out[m] = fn(t[a[m]], t[b[m] - (1 << kk)])
    return out


def _mae(con, coin, trades):
    """Max adverse excursion (fraction of entry) from 15m candles, falling back to 1h. Vectorized:
    the old per-trade loop took minutes on large histories while holding the database."""
    res = np.full(len(trades), np.nan)
    e = trades["entry_time"].values.astype(np.int64)
    x = trades["exit_time"].values.astype(np.int64)
    px = trades["entry_px"].values.astype(float)
    is_long = (trades["direction"].values == "long")
    for interval, step in (("15m", 15 * 60_000), ("1h", HOUR)):
        c = pd.read_sql_query("SELECT t,h,l FROM candles WHERE coin=? AND interval=? ORDER BY t",
                              con, params=(coin, interval))
        if c.empty:
            continue
        t = c["t"].values
        a = np.searchsorted(t, e - step, side="right")
        b = np.searchsorted(t, x, side="right")
        todo = np.isnan(res) & (b > a)
        if not todo.any():
            continue
        lo = _range_query(_sparse(c["l"].values.astype(float), np.minimum), np.minimum, a[todo], b[todo])
        hi = _range_query(_sparse(c["h"].values.astype(float), np.maximum), np.maximum, a[todo], b[todo])
        p = px[todo]
        res[todo] = np.where(is_long[todo], np.maximum(0, (p - lo) / p), np.maximum(0, (hi - p) / p))
    return res


def rebuild_features(con, only_missing=False, copy_delay_min=2):
    q = "SELECT t.id, t.coin, t.direction, t.entry_time, t.exit_time, t.entry_px FROM trades t"
    if only_missing:
        q += " LEFT JOIN trade_features f ON f.trade_id=t.id WHERE f.trade_id IS NULL"
    tr = pd.read_sql_query(q, con)
    total = 0
    for coin, g in tr.groupby("coin"):
        g = g.reset_index(drop=True)
        mk = load_market(con, coin)
        lab = label(mk, g["entry_time"].values)
        mae = _mae(con, coin, g)
        hold = (g["exit_time"] - g["entry_time"]) / HOUR
        rows = [(int(g.at[k, "id"]), *[lab.at[k, f] for f in FEATURES],
                 None if np.isnan(mae[k]) else float(mae[k]), float(hold[k])) for k in range(len(g))]
        con.executemany(f"INSERT OR REPLACE INTO trade_features(trade_id,{','.join(FEATURES)},mae,hold_hours) "
                        f"VALUES({','.join('?' * (len(FEATURES) + 3))})", rows)
        con.commit()   # per coin: keep write transactions short
        total += len(rows)
    con.commit()
    return {"labeled": total, "copy_labeled": label_copy_ret(con, copy_delay_min)}


def label_copy_ret(con, delay_min=2):
    """copy_ret = what a copier earns entering and exiting delay_min minutes after the trader,
    at the next 1m open, minus round-trip fees. Fills trades still NULL whose both copy times
    the stored 1m candles cover; the rest stay NULL (and pattern mining skips them)."""
    from .opportunities import FEE_PCT
    delay, total = delay_min * 60_000, 0
    for coin in [r[0] for r in con.execute("SELECT DISTINCT coin FROM trades")]:
        mn, mx = con.execute("SELECT MIN(t), MAX(t) FROM candles WHERE coin=? AND interval='1m'", (coin,)).fetchone()
        if mn is None:
            continue
        g = pd.read_sql_query(
            """SELECT t.id, t.direction, t.entry_time, t.exit_time FROM trades t
               JOIN trade_features f ON f.trade_id=t.id
               WHERE t.coin=? AND f.copy_ret IS NULL AND t.entry_time>=? AND t.exit_time<=?""",
            con, params=(coin, mn - delay, mx - delay))
        if g.empty:
            continue
        c = pd.read_sql_query("SELECT t, o FROM candles WHERE coin=? AND interval='1m' AND t>=? ORDER BY t",
                              con, params=(coin, int(g["entry_time"].min())))
        t, o = c["t"].values, c["o"].values

        def px(at):   # open of the first 1m candle at/after `at`; NaN across a gap > 5 min
            i = np.minimum(np.searchsorted(t, at, side="left"), len(t) - 1)
            return np.where((t[i] >= at) & (t[i] - at <= 5 * 60_000), o[i], np.nan)
        e = px(g["entry_time"].values + delay)
        x = px(g["exit_time"].values + delay)
        sign = np.where(g["direction"].values == "long", 1.0, -1.0)
        r = sign * (x / e - 1) - FEE_PCT / 100
        ok = np.isfinite(r)
        con.executemany("UPDATE trade_features SET copy_ret=? WHERE trade_id=?",
                        [(float(v), int(i)) for v, i in zip(r[ok], g["id"].values[ok])])
        con.commit()
        total += int(ok.sum())
    return total


def current_context(con, coin, at_ms=None):
    at = at_ms or now_ms()
    lab = label(load_market(con, coin), [at]).iloc[0].to_dict()
    lab["coin"] = coin
    lab["as_of"] = pd.to_datetime(at, unit="ms", utc=True).isoformat()
    return lab


WEEK = 7 * 24 * HOUR


def drift_benchmark(con, df, window_ms=WEEK):
    """What a random entry in the same direction would have earned from the coin's drift
    over the trade's holding period. Drift is measured over [entry, entry + 7 days]: a
    forward window, so it cannot correlate with anything the context features saw before
    entry (a window including pre-entry prices would leak the context and bias results).
    Subtracting it separates context edge from riding a trending market."""
    bench = np.zeros(len(df))
    if df.empty:
        return bench
    for coin in df["coin"].unique():
        c = pd.read_sql_query("SELECT t, c FROM candles WHERE coin=? AND interval='1h' ORDER BY t",
                              con, params=(coin,))
        if len(c) < 24:
            continue
        ct = (c["t"].values + HOUR).astype(np.int64)   # candle close times
        cc = c["c"].values
        m = (df["coin"] == coin).values
        sub = df.loc[m]
        e = sub["entry_time"].values.astype(np.int64)
        i0 = np.searchsorted(ct, e, side="right") - 1                  # last close at/before entry
        i1 = np.searchsorted(ct, e + window_ms, side="right") - 1      # last close within window
        ok = (i0 >= 0) & (i1 - i0 >= 24)                               # need >= 1 day of forward data
        i0c, i1c = np.where(ok, i0, 0), np.where(ok, i1, 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.log(cc[i1c] / cc[i0c]) / (ct[i1c] - ct[i0c])        # log-return per ms
        d = np.where(ok & np.isfinite(d), d, 0.0)
        sign = np.where(sub["direction"].values == "long", 1.0, -1.0)
        hold = (sub["exit_time"].values - e).astype(float)
        bench[m] = sign * (np.exp(d * hold) - 1.0)
    return bench
