"""Wallet nicknames, used everywhere a wallet is shown (dashboard, alerts, Claude).
Order: your nickname > Hyperliquid leaderboard name > short address."""
from .db import now_ms


def short(addr):
    return f"{addr[:6]}…{addr[-4:]}" if addr else ""


def fmt_px(p):
    """A price for alert texts: 2 decimals above 100, 4 above 1, else 6 significant digits."""
    return f"{p:,.2f}" if p >= 100 else (f"{p:,.4f}" if p >= 1 else f"{p:.6g}")


def all_names(con):
    """{address: nickname} including labels from followed wallets (nicknames win)."""
    out = {r[0]: r[1] for r in con.execute("SELECT address, label FROM watchlist WHERE label IS NOT NULL AND label!=''")}
    out.update({r[0]: r[1] for r in con.execute("SELECT address, name FROM nicknames WHERE name!=''")})
    out.update({r[0]: label(con, r[0]) for r in con.execute("SELECT DISTINCT address FROM opportunities WHERE address LIKE 'pattern:%'")})
    return out


def label(con, addr):
    a = (addr or "").lower()
    if a.startswith("pattern:"):
        return "volume setup: " + a[8:].replace("_", " ")
    r = con.execute("SELECT name FROM nicknames WHERE address=? AND name!=''", (a,)).fetchone()
    if r:
        return r[0]
    r = con.execute("SELECT label FROM watchlist WHERE address=? AND label IS NOT NULL AND label!=''", (a,)).fetchone()
    if r:
        return r[0]
    r = con.execute("SELECT display_name FROM traders WHERE address=? AND display_name IS NOT NULL AND display_name!=''", (a,)).fetchone()
    return r[0] if r else short(a)


def set_name(con, addr, name):
    a = (addr or "").lower().strip()
    if not (a.startswith("0x") and len(a) == 42):
        raise ValueError("That isn't a full wallet address (0x followed by 40 characters).")
    name = " ".join((name or "").split())[:40]
    if name:
        con.execute("INSERT OR REPLACE INTO nicknames VALUES(?,?,?)", (a, name, now_ms()))
    else:
        con.execute("DELETE FROM nicknames WHERE address=?", (a,))
    con.execute("UPDATE watchlist SET label=? WHERE address=?", (name or None, a))
    con.commit()
    return {"address": a, "nickname": name or None}
