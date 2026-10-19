"""Binance USDT-M perpetuals available to trade, so analysis only covers coins you can
copy on Binance. Public endpoint, no key. Hyperliquid 'kPEPE' = Binance '1000PEPEUSDT'."""
import logging

import requests

from .db import now_ms

log = logging.getLogger("edgelab.binance")
URL = "https://fapi.binance.com/fapi/v1/exchangeInfo"

SCHEMA = "CREATE TABLE IF NOT EXISTS binance_symbols(base TEXT PRIMARY KEY, symbol TEXT, updated INTEGER)"


def refresh(con):
    con.execute(SCHEMA)
    try:
        r = requests.get(URL, timeout=30)
        r.raise_for_status()
        syms = [s for s in r.json()["symbols"] if s.get("contractType") == "PERPETUAL"
                and s.get("quoteAsset") == "USDT" and s.get("status") == "TRADING"]
    except Exception as e:  # e.g. HTTP 451 where Binance futures is geo-restricted
        log.warning("Binance symbol list unavailable: %s", e)
        return {"error": f"Binance unreachable ({e}); keeping previous list"}
    ts = now_ms()
    con.execute("DELETE FROM binance_symbols")
    con.executemany("INSERT OR REPLACE INTO binance_symbols VALUES(?,?,?)",
                    [(s["baseAsset"], s["symbol"], ts) for s in syms])
    con.commit()
    return {"binance_perps": len(syms)}


def symbol_map(con):
    con.execute(SCHEMA)
    return {r[0]: r[1] for r in con.execute("SELECT base, symbol FROM binance_symbols")}


def to_binance(coin, smap):
    """Hyperliquid coin name -> Binance symbol, or None if not listed there."""
    if not smap or ":" in coin:
        return None
    for base in (coin, "1000" + coin[1:] if coin.startswith("k") and coin[1:2].isupper() else None,
                 "1000000" + coin[1:] if coin.startswith("k") else None):
        if base and base in smap:
            return smap[base]
    return None


def allowed_coins(con, cfg):
    """Set of Hyperliquid coins to analyze, or None meaning 'no filter' (list unavailable)."""
    if not cfg["markets"].get("binance_only", True):
        return None
    smap = symbol_map(con)
    if not smap:
        return None
    coins = {r[0] for r in con.execute("SELECT DISTINCT coin FROM fills")}
    return {c for c in coins if to_binance(c, smap)}


# ---------------------------------------------------------------- market data for the signals
# Open interest history (Binance keeps 30 days at 15m) and Binance's own 15m candles (stored as interval 'bn15m'),
# so setups can be backtested on "is new money opening positions" and "is Hyperliquid leading Binance".
FAPI = "https://fapi.binance.com"
BAR = 15 * 60_000
OI_SCHEMA = "CREATE TABLE IF NOT EXISTS oi_hist(coin TEXT, t INTEGER, oi REAL, PRIMARY KEY(coin, t))"
_S = requests.Session()


def _get(path, **params):
    r = _S.get(FAPI + path, params=params, timeout=20)
    r.raise_for_status()
    return r.json()


def refresh_coin(con, coin, smap=None, days=30, kline_days=60):
    """Bring one coin's Binance OI history and 15m candles up to date (backfills on first sight). Returns requests made."""
    con.execute(OI_SCHEMA)
    sym = to_binance(coin, smap if smap is not None else symbol_map(con))
    if not sym:
        return 0
    now, n = now_ms(), 0
    last = con.execute("SELECT MAX(t) FROM oi_hist WHERE coin=?", (coin,)).fetchone()[0]
    start = max(last + 1 if last else 0, now - days * 86_400_000 + BAR)
    while start < now - BAR:   # pages of 500 x 15m, oldest first
        rows = _get("/futures/data/openInterestHist", symbol=sym, period="15m", limit=500,
                    startTime=start, endTime=min(now, start + 500 * BAR))
        n += 1
        con.executemany("INSERT OR REPLACE INTO oi_hist VALUES(?,?,?)",
                        [(coin, int(r["timestamp"]), float(r["sumOpenInterestValue"])) for r in rows])
        start += 500 * BAR
    last = con.execute("SELECT MAX(t) FROM candles WHERE coin=? AND interval='bn15m'", (coin,)).fetchone()[0]
    start = last + BAR if last else now - kline_days * 86_400_000
    while start < now - BAR:
        rows = _get("/fapi/v1/klines", symbol=sym, interval="15m", limit=1000, startTime=start)
        n += 1
        closed = [k for k in rows if k[6] < now]
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,'bn15m',?,?,?,?,?,?)",
                        [(coin, int(k[0]), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])) for k in closed])
        if len(rows) < 1000:
            break
        start = int(rows[-1][0]) + BAR
    con.commit()
    return n


def marks(con, coins):
    """Binance mark price and funding for every USDT-M perp, in one request: {hyperliquid coin: (mark, funding)}.
    Hyperliquid 'kX' is 1000 X, the same unit as Binance '1000X'; Binance '1000000X' is quoted per million."""
    smap = symbol_map(con)
    sym = {to_binance(c, smap): c for c in coins}
    out = {}
    for r in _get("/fapi/v1/premiumIndex"):
        c = sym.get(r["symbol"])
        if c:
            m = float(r["markPrice"]) / (1000 if r["symbol"].startswith("1000000") else 1)
            out[c] = (m, float(r["lastFundingRate"]))
    return out


def loop(stop_flag):
    """Keep every scanned coin's Binance OI and candles fresh (own thread, own connection), and the Binance marks."""
    import time
    from .db import connect, kv_set
    con = connect()
    while not stop_flag.is_set():
        try:
            coins = [r[0] for r in con.execute("SELECT DISTINCT coin FROM candles WHERE interval='15m'")]
            kv_set(con, "bn_marks", {"at": time.time(), "coins": marks(con, coins)})
            smap = symbol_map(con)
            for c in coins:
                if stop_flag.is_set():
                    break
                try:
                    if refresh_coin(con, c, smap):
                        stop_flag.wait(0.3)   # Binance: 1000 OI requests / 5 min, 2400 weight / min
                except Exception as e:
                    log.warning("binance data %s: %s", c, e)
                    stop_flag.wait(2)
        except Exception as e:
            log.warning("binance loop: %s", e)
        stop_flag.wait(300)
    con.close()
