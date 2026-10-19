"""SQLite storage. This database is the tool's long-term memory: raw data, derived
trades, scores, patterns (including retired ones), a journal, and a run log."""
import json
import os
import sqlite3
import time
from pathlib import Path

from .config import DATA_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS traders(
  address TEXT PRIMARY KEY, display_name TEXT, source TEXT, first_seen INTEGER,
  account_value REAL, lb_json TEXT, last_backfill INTEGER DEFAULT 0, priority REAL DEFAULT 0);

CREATE TABLE IF NOT EXISTS fills(
  address TEXT, tid INTEGER, oid INTEGER, coin TEXT, px REAL, sz REAL, side TEXT,
  time INTEGER, start_position REAL, dir TEXT, closed_pnl REAL, fee REAL,
  liquidation INTEGER DEFAULT 0, hash TEXT, PRIMARY KEY(address, tid, oid, time, side, sz, px));
CREATE INDEX IF NOT EXISTS ix_fills_ac ON fills(address, coin, time);

CREATE TABLE IF NOT EXISTS candles(
  coin TEXT, interval TEXT, t INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL,
  PRIMARY KEY(coin, interval, t));
CREATE TABLE IF NOT EXISTS funding(coin TEXT, t INTEGER, rate REAL, premium REAL, PRIMARY KEY(coin, t));
CREATE TABLE IF NOT EXISTS asset_ctx(
  coin TEXT, t INTEGER, mark REAL, oracle REAL, funding REAL, oi REAL, day_ntl_vlm REAL,
  premium REAL, PRIMARY KEY(coin, t));
CREATE TABLE IF NOT EXISTS flow_1m(coin TEXT, t INTEGER, buy_ntl REAL, sell_ntl REAL, n INTEGER, PRIMARY KEY(coin, t));
CREATE TABLE IF NOT EXISTS seen_wallets(address TEXT PRIMARY KEY, first_seen INTEGER, last_seen INTEGER, notional REAL, n INTEGER);

CREATE TABLE IF NOT EXISTS trades(
  id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT, coin TEXT, direction TEXT,
  entry_time INTEGER, exit_time INTEGER, entry_px REAL, exit_px REAL, max_size REAL,
  entry_notional REAL, pnl REAL, fees REAL, ret REAL, n_fills INTEGER, n_adds INTEGER,
  n_adds_against INTEGER, liquidated INTEGER, UNIQUE(address, coin, entry_time));
CREATE INDEX IF NOT EXISTS ix_trades_addr ON trades(address);
CREATE INDEX IF NOT EXISTS ix_trades_time ON trades(entry_time);

CREATE TABLE IF NOT EXISTS trade_features(
  trade_id INTEGER PRIMARY KEY, session TEXT, weekend TEXT, trend TEXT, vol_regime TEXT,
  move_24h TEXT, funding TEXT, range_pos TEXT, oi_trend TEXT, flow TEXT,
  mae REAL, hold_hours REAL, copy_ret REAL);

CREATE TABLE IF NOT EXISTS trader_scores(
  address TEXT PRIMARY KEY, updated INTEGER, tier TEXT, n_trades INTEGER, win_rate REAL,
  expectancy REAL, profit_factor REAL, p_value REAL, q_value REAL, metrics_json TEXT, reasons TEXT);

CREATE TABLE IF NOT EXISTS patterns(
  id TEXT PRIMARY KEY, direction TEXT, conditions TEXT, status TEXT, created INTEGER,
  updated INTEGER, validated_at INTEGER, disc_json TEXT, hold_json TEXT, fwd_json TEXT,
  n_trials INTEGER, score REAL, notes TEXT);

CREATE TABLE IF NOT EXISTS journal(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, kind TEXT, title TEXT, body TEXT, tags TEXT);
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, job TEXT, status TEXT, seconds REAL, detail TEXT);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);

CREATE TABLE IF NOT EXISTS binance_symbols(base TEXT PRIMARY KEY, symbol TEXT, updated INTEGER);
CREATE TABLE IF NOT EXISTS watchlist(address TEXT PRIMARY KEY, label TEXT, added INTEGER);
CREATE TABLE IF NOT EXISTS nicknames(address TEXT PRIMARY KEY, name TEXT, updated INTEGER);
-- traders EdgeLab chose to watch on its own (top of the ranking), refreshed after each scoring
CREATE TABLE IF NOT EXISTS autowatch(address TEXT PRIMARY KEY, rank INTEGER, tier TEXT, added INTEGER);
CREATE TABLE IF NOT EXISTS opportunities(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, address TEXT, coin TEXT, side TEXT,
  entry_px REAL, notional REAL, score INTEGER, tier TEXT, reasons TEXT, details TEXT,
  status TEXT, pushed INTEGER, closed_ts INTEGER, exit_px REAL, result_pct REAL);
CREATE INDEX IF NOT EXISTS ix_opp_status ON opportunities(status, coin, side);
-- positions you took by hand on paper ("Take this position"): entered at the price when you clicked, closed
-- when the trader (or the setup) closes, with a snapshot of why it looked good, so wins and losses can be mined later
CREATE TABLE IF NOT EXISTS paper_trades(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, opp_id INTEGER, address TEXT,
  coin TEXT, side TEXT, entry_px REAL, stop_px REAL, target_px REAL, context TEXT, note TEXT, status TEXT,
  closed_ts INTEGER, exit_px REAL, result_pct REAL);
-- knowledge base of volume-spike setups: every hypothesis and how it measured, winners and losers
CREATE TABLE IF NOT EXISTS volume_patterns(name TEXT PRIMARY KEY, side TEXT, hold_bars INTEGER, description TEXT,
  status TEXT, updated INTEGER, stats_json TEXT);
-- the forward test: every live match of every volume setup, closed at its stop or hold
CREATE TABLE IF NOT EXISTS volume_signals(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, pattern TEXT, params_json TEXT,
  coin TEXT, side TEXT, signal_t INTEGER, entry_px REAL, stop_px REAL, exit_ts INTEGER, status TEXT,
  exit_px REAL, ret_pct REAL, closed_ts INTEGER, opp_id INTEGER, target_px REAL);
CREATE INDEX IF NOT EXISTS ix_vsig ON volume_signals(pattern, status, coin);
CREATE INDEX IF NOT EXISTS ix_vsig_coin ON volume_signals(coin, signal_t);
CREATE INDEX IF NOT EXISTS ix_opp_closed ON opportunities(status, side, closed_ts);
-- Binance open interest history (USD, 15m), for the open-interest setups; Binance's own candles live in candles as 'bn15m'
CREATE TABLE IF NOT EXISTS oi_hist(coin TEXT, t INTEGER, oi REAL, PRIMARY KEY(coin, t));
CREATE TABLE IF NOT EXISTS positions(
  address TEXT, coin TEXT, szi REAL, entry_px REAL, mark_px REAL, value REAL, upnl REAL,
  leverage REAL, liq_px REAL, updated INTEGER, PRIMARY KEY(address, coin));
CREATE TABLE IF NOT EXISTS account_state(address TEXT PRIMARY KEY, account_value REAL, updated INTEGER);
-- events: kind = 'trade' (a followed trader traded) or 'system' (what EdgeLab did)
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, kind TEXT, address TEXT, coin TEXT,
  text TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS ix_events_kind ON events(kind, id);
"""


def db_path():
    return Path(os.environ.get("EDGELAB_DB", DATA_DIR / "edgelab.db"))


def _migrate(con):
    """v2: the old fills key (address, tid, oid) could collide for distinct fills (e.g. TWAP slices),
    silently dropping them and leaving gaps in position history. Widen the key, and queue wallets
    that had gaps for a fresh download so the missing fills come back."""
    row = con.execute("SELECT sql FROM sqlite_master WHERE name='fills'").fetchone()
    if not row or "time, side, sz, px" in row[0]:
        return
    gappy = [r[0] for r in con.execute("""WITH x AS (SELECT address, start_position,
              LAG(start_position + CASE WHEN side='B' THEN sz ELSE -sz END)
              OVER (PARTITION BY address, coin ORDER BY time, tid) e FROM fills)
              SELECT address FROM x GROUP BY address
              HAVING AVG(CASE WHEN e IS NOT NULL AND abs(start_position-e) > 1e-6*max(abs(start_position),1)
                         THEN 1.0 ELSE 0.0 END) > 0.005""")]
    con.executescript("""
      ALTER TABLE fills RENAME TO fills_v1;
      CREATE TABLE fills(
        address TEXT, tid INTEGER, oid INTEGER, coin TEXT, px REAL, sz REAL, side TEXT,
        time INTEGER, start_position REAL, dir TEXT, closed_pnl REAL, fee REAL,
        liquidation INTEGER DEFAULT 0, hash TEXT, PRIMARY KEY(address, tid, oid, time, side, sz, px));
      INSERT OR IGNORE INTO fills SELECT * FROM fills_v1;
      DROP TABLE fills_v1;
      DROP INDEX IF EXISTS ix_fills_ac;
      CREATE INDEX IF NOT EXISTS ix_fills_ac ON fills(address, coin, time);""")
    if gappy:
        con.executemany("UPDATE traders SET last_backfill=0 WHERE address=?", [(a,) for a in gappy])
    con.execute("INSERT OR REPLACE INTO kv(k,v) VALUES('migration_v2', ?)", (json.dumps({"redownload": len(gappy)}),))
    con.commit()


_READY = set()


def connect(path=None, readonly=False):
    p = Path(path or db_path())
    p.parent.mkdir(parents=True, exist_ok=True)
    if readonly:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=30)
    else:
        con = sqlite3.connect(p, timeout=60)
        con.execute("PRAGMA synchronous=NORMAL")
        if str(p) in _READY:   # schema, migrations and WAL mode are per database file: once per process is enough
            con.row_factory = sqlite3.Row
            return con
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA journal_size_limit=67108864")   # empty WAL file is cut back to 64 MB, not left at its peak
        con.executescript(SCHEMA)
        _migrate(con)
        if "copy_ret" not in {r[1] for r in con.execute("PRAGMA table_info(trade_features)")}:
            con.execute("ALTER TABLE trade_features ADD COLUMN copy_ret REAL")
            con.commit()
        cols = {r[1] for r in con.execute("PRAGMA table_info(volume_signals)")}
        for c, ty in (("target_px", "REAL"), ("factors", "TEXT")):   # factors: the live evidence when the signal fired
            if c not in cols:
                con.execute(f"ALTER TABLE volume_signals ADD COLUMN {c} {ty}")
                con.commit()
        _READY.add(str(p))
    con.row_factory = sqlite3.Row
    return con


def checkpoint(timeout=10):
    """TRUNCATE checkpoint: folds the WAL into edgelab.db and empties the WAL file. Readers still
    open after `timeout` seconds make it give up (returns False); the next scheduled run retries.
    Writers wait while it runs, so keep the timeout short."""
    con = sqlite3.connect(db_path(), timeout=timeout)
    try:
        con.execute("PRAGMA analysis_limit=1000")
        con.execute("PRAGMA optimize")   # refreshes planner statistics when they are stale; cheap with the limit
        return con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0
    finally:
        con.close()


_TTL = {}


def cached(key, seconds, fn):
    """fn() at most once per `seconds` per key (process-wide). For summaries that only change when a trade closes."""
    hit = _TTL.get(key)
    if hit and time.time() - hit[0] < seconds:
        return hit[1]
    v = fn()
    _TTL[key] = (time.time(), v)
    return v


def now_ms():
    return int(time.time() * 1000)


def journal(con, kind, title, body="", tags=""):
    if not isinstance(body, str):
        body = json.dumps(body, default=str, indent=1)
    con.execute("INSERT INTO journal(ts,kind,title,body,tags) VALUES(?,?,?,?,?)",
                (now_ms(), kind, title, body, tags))
    con.commit()


def log_run(con, job, status, seconds, detail=""):
    if not isinstance(detail, str):
        detail = json.dumps(detail, default=str)
    con.execute("INSERT INTO runs(ts,job,status,seconds,detail) VALUES(?,?,?,?,?)",
                (now_ms(), job, status, round(seconds, 2), detail))
    con.commit()


def kv_set(con, k, v):
    con.execute("INSERT OR REPLACE INTO kv(k,v) VALUES(?,?)", (k, json.dumps(v, default=str)))
    con.commit()


def kv_get(con, k, default=None):
    r = con.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return json.loads(r["v"]) if r else default


def event(con, kind, text, address=None, coin=None, data=None):
    con.execute("INSERT INTO events(ts,kind,address,coin,text,data) VALUES(?,?,?,?,?,?)",
                (now_ms(), kind, address, coin, text, json.dumps(data, default=str) if data else None))
    con.commit()
