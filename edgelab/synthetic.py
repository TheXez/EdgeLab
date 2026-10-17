"""Synthetic test world with a KNOWN answer, used to prove the pipeline works.

Planted edge: when a coin has flushed (24h move < -1.5 sigma) and the European session
opens a new hour, price drifts up over the next ~8 hours.

Trader population:
  skilled   trade the planted edge (plus some noise trades)       -> should be verified
  martingale  tiny take-profit, average down, huge stop           -> high win rate, should be rejected
  random    coin-flip entries                                     -> should be rejected
  lucky     a handful of trades                                   -> insufficient
  mm        hundreds of seconds-long trades per day               -> mm_hft
The miner should rediscover LONG when session=europe & move_24h=flush, and little else.
"""
import numpy as np

from .db import now_ms

HOUR = 3_600_000
FEE = 0.00035


def gen_market(rng, hours, start_px, t0, edge=True):
    closes, opens, highs, lows = [], [], [], []
    px, regimes, sig = start_px, [0.004, 0.007, 0.012], 0.007
    drift_left = 0
    lr_hist = []
    planted = np.zeros(hours, bool)
    for h in range(hours):
        if rng.random() < 1 / 200:
            sig = regimes[rng.integers(3)]
        hour = ((t0 + h * HOUR) // HOUR) % 24
        if len(lr_hist) >= 24 and drift_left == 0:
            vol = np.std(lr_hist[-24:], ddof=1)
            r24 = closes[-1] / closes[-25] - 1 if len(closes) >= 25 else 0
            z = r24 / (vol * np.sqrt(24)) if vol > 0 else 0
            if z < -1.5 and 7 <= hour < 13:
                drift_left = 8
                planted[h] = True
        mu = 0.0025 if (drift_left > 0 and edge) else 0.0
        drift_left = max(0, drift_left - 1)
        lr = mu + sig * rng.standard_t(5) / np.sqrt(5 / 3)
        o = px
        c = px * np.exp(lr)
        hi = max(o, c) * (1 + abs(rng.normal(0, sig / 3)))
        lo = min(o, c) * (1 - abs(rng.normal(0, sig / 3)))
        opens.append(o); closes.append(c); highs.append(hi); lows.append(lo)
        lr_hist.append(lr)
        px = c
    return np.array(opens), np.array(highs), np.array(lows), np.array(closes), planted


class Book:
    """Emits Hyperliquid-shaped fills with correct startPosition / closedPnl."""
    tid = 1

    def __init__(self, addr, coin, out):
        self.addr, self.coin, self.out = addr, coin, out
        self.pos, self.avg = 0.0, 0.0

    def fill(self, t, px, signed_sz):
        start = self.pos
        closed = 0.0
        if start != 0 and np.sign(signed_sz) != np.sign(start):
            red = min(abs(signed_sz), abs(start))
            closed = (px - self.avg) * red * np.sign(start)
        new = start + signed_sz
        if abs(new) < 1e-12:
            new, self.avg = 0.0, 0.0
        elif start == 0 or np.sign(signed_sz) == np.sign(start):
            self.avg = (self.avg * abs(start) + px * abs(signed_sz)) / abs(new)
        self.pos = new
        Book.tid += 1
        self.out.append((self.addr, Book.tid, Book.tid, self.coin, px, abs(signed_sz), "B" if signed_sz > 0 else "A",
                         int(t), start, "", closed, abs(signed_sz) * px * FEE, 0, None))


def build(con, days=540, seed=11, edge=True):
    rng = np.random.default_rng(seed)
    end = now_ms() // HOUR * HOUR
    t0 = end - days * 24 * HOUR
    hours = days * 24
    fills = []
    markets = {}
    for coin, p0 in (("BTC", 60000.0), ("ETH", 3000.0)):
        o, h, l, c, planted = gen_market(rng, hours, p0, t0, edge)
        markets[coin] = (o, h, l, c, planted)
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)",
                        [(coin, "1h", t0 + i * HOUR, o[i], h[i], l[i], c[i], 1.0) for i in range(hours)])
        # 1m candles (straight line open->close within each hour) so copy_ret can be labeled
        m = np.arange(60) / 60
        p1 = (o[:, None] + (c - o)[:, None] * m).ravel()
        t1 = t0 + np.arange(hours * 60) * 60_000
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)",
                        zip([coin] * len(t1), ["1m"] * len(t1), t1.tolist(), p1.tolist(), p1.tolist(),
                            p1.tolist(), p1.tolist(), [1.0] * len(t1)))
        r24 = np.r_[np.zeros(24), c[24:] / c[:-24] - 1]
        fr = 0.0000125 + 0.0004 * r24 + rng.normal(0, 0.000005, hours)
        con.executemany("INSERT OR REPLACE INTO funding VALUES(?,?,?,?)",
                        [(coin, t0 + i * HOUR + 1, float(fr[i]), 0.0) for i in range(hours)])

    def T(i, jitter=60_000):
        return t0 + i * HOUR + int(rng.integers(1_000, jitter))

    traders = []
    # skilled
    for k in range(8):
        a = f"0xskilled{k:02d}"
        traders.append((a, "skilled"))
        for coin, (o, h, l, c, planted) in markets.items():
            b = Book(a, coin, fills)
            i = 30
            while i < hours - 12:
                if planted[i] and rng.random() < 0.8:
                    sz = 20000 / o[i] * rng.uniform(0.8, 1.2)
                    b.fill(T(i), o[i], sz)
                    j = i + int(rng.integers(5, 8))
                    b.fill(T(j), o[j], -sz)
                    i = j + 1
                elif rng.random() < 0.004:
                    d = rng.choice([-1, 1])
                    sz = 20000 / o[i]
                    b.fill(T(i), o[i], d * sz)
                    j = i + int(rng.integers(3, 10))
                    b.fill(T(j), o[j], -d * sz)
                    i = j + 1
                else:
                    i += 1
    # martingale: high win rate, hidden tail risk
    for k in range(5):
        a = f"0xmartin{k:02d}"
        traders.append((a, "martingale"))
        for coin, (o, h, l, c, _) in markets.items():
            b = Book(a, coin, fills)
            i = 30
            while i < hours - 200:
                if rng.random() < 0.03:
                    d = rng.choice([-1, 1])
                    base = 10000 / o[i]
                    b.fill(T(i), o[i], d * base)
                    entry, adds = o[i], 0
                    j = i + 1
                    while j < hours - 3:
                        move = (c[j] / b.avg - 1) * d
                        if move >= 0.007:
                            break
                        if move <= -0.10:
                            break
                        if adds < 2 and (c[j] / entry - 1) * d <= -0.02 * (adds + 1):
                            b.fill(T(j + 1), o[j + 1], d * base * (2 ** adds))
                            adds += 1
                        j += 1
                    b.fill(T(j + 1), o[j + 1], -b.pos)
                    i = j + 2
                else:
                    i += 1
    # random
    for k in range(40):
        a = f"0xrandom{k:02d}"
        traders.append((a, "random"))
        for coin, (o, *_rest) in markets.items():
            b = Book(a, coin, fills)
            i = 30
            while i < hours - 30:
                if rng.random() < 0.02:
                    d = rng.choice([-1, 1])
                    sz = 15000 / o[i]
                    b.fill(T(i), o[i], d * sz)
                    j = i + int(rng.integers(1, 24))
                    b.fill(T(j), o[j], -d * sz)
                    i = j + 1
                else:
                    i += 1
    # lucky: few trades
    for k in range(3):
        a = f"0xlucky{k:02d}"
        traders.append((a, "lucky"))
        o = markets["BTC"][0]
        b = Book(a, "BTC", fills)
        for i in sorted(rng.choice(np.arange(30, hours - 30), 12, replace=False)):
            if b.pos:
                continue
            b.fill(T(i), o[i], 1000 / o[i] * 20)
            b.fill(T(i + 5), o[i + 5], -b.pos)
    # market maker
    a = "0xmarketmaker"
    traders.append((a, "mm"))
    o = markets["ETH"][0]
    b = Book(a, "ETH", fills)
    for i in range(hours - 20 * 24, hours - 1):
        for m in range(12):
            t = t0 + i * HOUR + m * 300_000
            sz = 5000 / o[i]
            b.fill(t, o[i] * 0.9999, sz)
            b.fill(t + 45_000, o[i] * 1.0004, -sz)

    con.executemany("INSERT OR IGNORE INTO fills VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", fills)
    con.executemany("INSERT OR IGNORE INTO traders(address,display_name,source,first_seen) VALUES(?,?,?,?)",
                    [(a, kind, "synthetic", now_ms()) for a, kind in traders])
    con.commit()
    return {"fills": len(fills), "traders": len(traders),
            "planted_events": {k: int(v[4].sum()) for k, v in markets.items()}}
