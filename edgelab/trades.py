"""Turn raw fills into trades using LIFO lot matching.

Every entry decision (an open, or an add to an existing position) becomes a lot. Order
fragments in the same direction within `entry_merge_minutes`, with no reduction in
between, merge into one lot. Reductions close the NEWEST lots first (LIFO): a trader who
holds a core position and buys a dip, then sells the bounce, is recorded as exactly
that, with the core left as its own long-lived lot. A lot becomes a trade once fully
closed.

Why not flat-to-flat round trips: live-data audit showed most profitable traders scale
in and out around a core position and rarely go flat (one wallet: 0.2% of fills from
flat, $443k PnL invisible). LIFO lots capture every style, and each entry decision gets
its own market context.

Positions that existed before our history starts become a "phantom" lot at the bottom of
the stack: its closes are ignored because we never saw its entry. Hyperliquid's startPosition on every fill is
treated as ground truth; if our running position disagrees (gap in history), lots are
reset to a phantom of the true size.
"""
import logging
from collections import deque

from . import config

log = logging.getLogger("edgelab.trades")


def _sign(x):
    return (x > 0) - (x < 0)


def is_hip3(coin):
    return ":" in coin


def reconstruct(fills, merge_ms=15 * 60_000):
    """fills: list of dicts for ONE address and ONE coin, sorted by time."""
    out = []
    lots = deque()
    pos = None
    last_red_time = -1

    def new_lot(direction, t, qty, px, fee, add, against, phantom=False):
        return {"direction": direction, "entry_time": t, "qty_total": qty, "qty_open": qty, "cost": qty * px,
                "fees": fee, "closed_qty": 0.0, "proceeds": 0.0, "pnl": 0.0, "exit_time": None, "liq": 0,
                "n_fills": 1, "add": add, "against": against, "phantom": phantom}

    for f in fills:
        delta = f["sz"] if f["side"] == "B" else -f["sz"]
        pos0 = f["start_position"]
        tol = 1e-9 + 1e-6 * max(abs(pos0), abs(delta))

        # resync with the exchange's own position if we missed fills
        if pos is None or abs(pos0 - pos) > tol:
            lots.clear()
            if abs(pos0) > tol:
                lots.append(new_lot("long" if pos0 > 0 else "short", f["time"], abs(pos0), 0.0, 0.0, 0, 0, True))
        flat0 = abs(pos0) < tol
        if flat0 or _sign(delta) == _sign(pos0):
            inc, red = abs(delta), 0.0
        else:
            red = min(abs(delta), abs(pos0))
            inc = abs(delta) - red if abs(delta) - red > tol else 0.0
        fee_red = f["fee"] * (red / abs(delta)) if delta else 0.0
        fee_inc = f["fee"] - fee_red

        # --- reduce: close newest lots first (LIFO)
        if red > 0:
            last_red_time = f["time"]
        remaining = red
        while remaining > tol and lots:
            lot = lots[-1]
            take = min(remaining, lot["qty_open"])
            if not lot["phantom"]:
                entry_px = lot["cost"] / lot["qty_total"]
                sgn = 1 if lot["direction"] == "long" else -1
                lot["closed_qty"] += take
                lot["proceeds"] += take * f["px"]
                lot["pnl"] += (f["px"] - entry_px) * take * sgn
                lot["fees"] += fee_red * take / red
                lot["exit_time"] = f["time"]
                lot["liq"] |= int(f.get("liquidation", 0))
                lot["n_fills"] += 1
            lot["qty_open"] -= take
            remaining -= take
            if lot["qty_open"] <= tol:
                lots.pop()
                if not lot["phantom"]:
                    out.append(lot)

        # --- increase: new lot, or merge into the most recent one
        if inc > 0:
            direction = "long" if delta > 0 else "short"
            known = [l for l in lots if not l["phantom"]]
            has_pos = len(lots) > 0 and red == 0
            against = 0
            if has_pos and known:
                avg = sum(l["cost"] / l["qty_total"] * l["qty_open"] for l in known) / sum(l["qty_open"] for l in known)
                against = int(f["px"] < avg) if direction == "long" else int(f["px"] > avg)
            last = lots[-1] if lots else None
            if (last is not None and not last["phantom"] and last["direction"] == direction
                    and last["closed_qty"] == 0 and f["time"] - last["entry_time"] <= merge_ms
                    and last["entry_time"] > last_red_time):
                last["qty_total"] += inc
                last["qty_open"] += inc
                last["cost"] += inc * f["px"]
                last["fees"] += fee_inc
                last["n_fills"] += 1
            else:
                lots.append(new_lot(direction, f["time"], inc, f["px"], fee_inc, int(has_pos), against))
        pos = pos0 + delta

    res = []
    for t in out:
        entry_px = t["cost"] / t["qty_total"]
        notional = t["qty_total"] * entry_px
        res.append({
            "direction": t["direction"], "entry_time": t["entry_time"], "exit_time": t["exit_time"],
            "entry_px": entry_px, "exit_px": t["proceeds"] / t["closed_qty"], "max_size": t["qty_total"],
            "entry_notional": notional, "pnl": t["pnl"], "fees": t["fees"],
            "ret": (t["pnl"] - t["fees"]) / notional if notional > 0 else 0.0,
            "n_fills": t["n_fills"], "n_adds": t["add"], "n_adds_against": t["against"], "liquidated": t["liq"]})
    return res


def rebuild_trades(con, addresses=None):
    cfg = config.load()
    merge_ms = cfg["trades"]["entry_merge_minutes"] * 60_000
    hip3 = cfg["markets"]["include_hip3"]
    from .binance import allowed_coins
    allowed = allowed_coins(con, cfg)   # None = no Binance filter available
    if addresses is None:
        addresses = [r["address"] for r in con.execute("SELECT DISTINCT address FROM fills")]
    n_trades = 0
    for addr in addresses:
        rows = [dict(r) for r in con.execute(
            "SELECT * FROM fills WHERE address=? ORDER BY coin, time, tid", (addr,))]
        by_coin = {}
        for r in rows:
            if (hip3 or not is_hip3(r["coin"])) and (allowed is None or r["coin"] in allowed):
                by_coin.setdefault(r["coin"], []).append(r)
        con.execute("DELETE FROM trades WHERE address=?", (addr,))
        ins = []
        for coin, fl in by_coin.items():
            used = set()
            for t in reconstruct(fl, merge_ms):
                while t["entry_time"] in used:  # keep (address, coin, entry_time) unique
                    t["entry_time"] += 1
                used.add(t["entry_time"])
                ins.append((addr, coin, t["direction"], t["entry_time"], t["exit_time"], t["entry_px"],
                            t["exit_px"], t["max_size"], t["entry_notional"], t["pnl"], t["fees"], t["ret"],
                            t["n_fills"], t["n_adds"], t["n_adds_against"], t["liquidated"]))
        con.executemany("""INSERT OR REPLACE INTO trades(address,coin,direction,entry_time,exit_time,entry_px,
                           exit_px,max_size,entry_notional,pnl,fees,ret,n_fills,n_adds,n_adds_against,liquidated)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", ins)
        con.commit()   # one short transaction per trader, so live work never waits long for the database
        n_trades += len(ins)
    con.execute("DELETE FROM trade_features WHERE trade_id NOT IN (SELECT id FROM trades)")
    con.commit()
    return {"traders": len(addresses), "trades": n_trades}
