"""Run:  python -m unittest discover tests -v"""
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_tmp = tempfile.mkdtemp()
os.environ["EDGELAB_DB"] = os.path.join(_tmp, "test.db")

from edgelab import config, ingest, trades, tracker  # noqa: E402
from edgelab.daemon import FlowBuffer  # noqa: E402
from edgelab.db import checkpoint, connect, db_path  # noqa: E402


def F(t, side, sz, start, px, pnl=0.0, fee=0.0, liq=0):
    return {"time": t, "side": side, "sz": sz, "start_position": start, "px": px,
            "closed_pnl": pnl, "fee": fee, "liquidation": liq}


MIN = 60_000


class TestReconstruct(unittest.TestCase):
    def test_simple_long(self):
        t = trades.reconstruct([F(1, "B", 1, 0, 100), F(2, "A", 1, 1, 110, pnl=10, fee=0.1)])
        self.assertEqual(len(t), 1)
        self.assertEqual(t[0]["direction"], "long")
        self.assertAlmostEqual(t[0]["ret"], (10 - 0.1) / 100)

    def test_fragments_merge_into_one_entry(self):
        fl = [F(0, "B", 1, 0, 100), F(3 * MIN, "B", 1, 1, 102), F(60 * MIN, "A", 2, 2, 110)]
        t = trades.reconstruct(fl)
        self.assertEqual(len(t), 1)
        self.assertAlmostEqual(t[0]["entry_px"], 101)
        self.assertAlmostEqual(t[0]["pnl"], 18)

    def test_lifo_add_against(self):
        fl = [F(0, "B", 1, 0, 100), F(30 * MIN, "B", 1, 1, 90),      # separate add, into a loser
              F(60 * MIN, "A", 1, 2, 100), F(90 * MIN, "A", 1, 1, 105)]
        t = sorted(trades.reconstruct(fl), key=lambda x: x["entry_time"])
        self.assertEqual(len(t), 2)
        self.assertEqual(t[1]["n_adds_against"], 1)
        self.assertAlmostEqual(t[1]["pnl"], 10)   # LIFO: the dip buy is closed first, at 100
        self.assertAlmostEqual(t[0]["pnl"], 5)
        self.assertAlmostEqual(sum(x["pnl"] for x in t), 15)

    def test_trading_around_core(self):
        # core position from before our history (phantom), then dip-buy / bounce-sell cycles
        fl = [F(0, "B", 5, 10, 100), F(60 * MIN, "A", 5, 15, 110),
              F(120 * MIN, "B", 5, 10, 105), F(180 * MIN, "A", 5, 15, 103)]
        t = trades.reconstruct(fl)
        self.assertEqual(len(t), 2)
        self.assertAlmostEqual(t[0]["pnl"], 50)
        self.assertAlmostEqual(t[1]["pnl"], -10)

    def test_flip_long_to_short(self):
        fl = [F(0, "B", 1, 0, 100), F(60 * MIN, "A", 3, 1, 110, pnl=10), F(120 * MIN, "B", 2, -2, 100, pnl=20)]
        t = trades.reconstruct(fl)
        self.assertEqual([x["direction"] for x in t], ["long", "short"])
        self.assertAlmostEqual(t[1]["max_size"], 2)
        self.assertAlmostEqual(t[1]["pnl"], 20)

    def test_history_starts_mid_position(self):
        fl = [F(1, "A", 1, 2, 100, pnl=3), F(2, "A", 1, 1, 100, pnl=3),  # unseen open: ignore
              F(3, "A", 1, 0, 100), F(4, "B", 1, -1, 90, pnl=10)]
        t = trades.reconstruct(fl)
        self.assertEqual(len(t), 1)
        self.assertEqual(t[0]["direction"], "short")

    def test_gap_in_history_resyncs(self):
        # fills missing between the 2nd and 3rd fill (position jumps 1 -> 4)
        fl = [F(0, "B", 1, 0, 100), F(60 * MIN, "B", 0, 1, 100),
              F(120 * MIN, "A", 4, 4, 120), F(180 * MIN, "B", 1, 0, 120), F(240 * MIN, "A", 1, 1, 125)]
        t = trades.reconstruct(fl)
        self.assertEqual(len(t), 1)             # the gapped lot is discarded, not mis-priced
        self.assertAlmostEqual(t[0]["pnl"], 5)

    def test_open_position_not_counted(self):
        self.assertEqual(trades.reconstruct([F(1, "B", 1, 0, 100)]), [])

    def test_continuity_breaks(self):
        fl = [{"coin": "BTC", "time": 1, "tid": 1, "side": "B", "sz": 1, "start_position": 0},
              {"coin": "BTC", "time": 2, "tid": 2, "side": "B", "sz": 1, "start_position": 1},
              {"coin": "BTC", "time": 3, "tid": 3, "side": "A", "sz": 1, "start_position": 5}]
        self.assertEqual(ingest.continuity_breaks(fl), 1)


class TestAlerts(unittest.TestCase):
    def test_describe_fills(self):
        from edgelab.tracker import describe_fills
        f = lambda side, sz, start, px, pnl=0: {"side": side, "sz": sz, "startPosition": start, "px": px, "closedPnl": pnl}
        self.assertEqual(describe_fills([f("B", 1, 0, 100), f("B", 1, 1, 102)])[:2], ("opened", "LONG"))
        self.assertEqual(describe_fills([f("A", 2, 2, 110)])[:2], ("closed", "LONG"))
        self.assertEqual(describe_fills([f("A", 3, 1, 110)])[:2], ("flipped to", "SHORT"))
        self.assertEqual(describe_fills([f("B", 1, -3, 90)])[:2], ("reduced", "SHORT"))
        self.assertEqual(describe_fills([f("A", 1, -3, 90)])[:2], ("added to", "SHORT"))

    def test_binance_mapping(self):
        from edgelab.binance import to_binance
        m = {"BTC": "BTCUSDT", "1000PEPE": "1000PEPEUSDT"}
        self.assertEqual(to_binance("kPEPE", m), "1000PEPEUSDT")
        self.assertIsNone(to_binance("xyz:TSLA", m))
        self.assertIsNone(to_binance("FARTCOIN", m))


class MockClient:
    """Responses shaped like the real Hyperliquid API."""
    def leaderboard(self):
        return [{"ethAddress": "0xAAA", "accountValue": "50000", "displayName": "a",
                 "windowPerformances": [["month", {"pnl": "9000", "roi": "0.3", "vlm": "2000000"}]]},
                {"ethAddress": "0xBBB", "accountValue": "500", "displayName": "tiny",
                 "windowPerformances": [["month", {"pnl": "900", "roi": "3.0", "vlm": "9000000"}]]}]

    def user_fills_by_time(self, user, start, end=None):
        return [{"coin": "BTC", "px": "100", "sz": "1", "side": "B", "time": 1000, "startPosition": "0",
                 "dir": "Open Long", "closedPnl": "0", "hash": "0x1", "oid": 1, "crossed": True, "fee": "0.03",
                 "tid": 11, "feeToken": "USDC"},
                {"coin": "BTC", "px": "110", "sz": "1", "side": "A", "time": 2000, "startPosition": "1",
                 "dir": "Close Long", "closedPnl": "10", "hash": "0x2", "oid": 2, "crossed": True, "fee": "0.03",
                 "tid": 12, "feeToken": "USDC"},
                {"coin": "@107", "px": "1", "sz": "1", "side": "B", "time": 3000, "startPosition": "0",
                 "dir": "Buy", "closedPnl": "0", "hash": "0x3", "oid": 3, "fee": "0", "tid": 13}]

    def candles(self, coin, interval, s, e):
        return [{"t": s, "T": s + 1, "s": coin, "i": interval, "o": "1", "c": "2", "h": "3", "l": "0.5",
                 "v": "10", "n": 5}]

    def funding_history(self, coin, s, e=None):
        return [{"coin": coin, "fundingRate": "0.0000125", "premium": "0.0001", "time": s + 5}]

    def meta_and_ctxs(self):
        return [{"universe": [{"name": "BTC"}, {"name": "DOGE"}]},
                [{"markPx": "100", "oraclePx": "100", "funding": "0.00001", "openInterest": "5000",
                  "dayNtlVlm": "1e9", "premium": "0"},
                 {"markPx": "0.1", "oraclePx": "0.1", "funding": "0", "openInterest": "1", "dayNtlVlm": "1",
                  "premium": "0"}]]


class TestIngest(unittest.TestCase):
    def setUp(self):
        self.con = connect()
        self.cfg = config.load()
        self.c = MockClient()

    def test_leaderboard_filters_small_accounts(self):
        ingest.refresh_leaderboard(self.con, self.c, self.cfg)
        addrs = [r[0] for r in self.con.execute("SELECT address FROM traders")]
        self.assertIn("0xaaa", addrs)
        self.assertNotIn("0xbbb", addrs)

    def test_backfill_skips_spot_and_dedups(self):
        ingest.backfill(self.con, self.c, self.cfg, addresses=["0xAAA"])
        ingest.backfill(self.con, self.c, self.cfg, addresses=["0xAAA"])
        n = self.con.execute("SELECT COUNT(*) FROM fills WHERE address='0xaaa'").fetchone()[0]
        self.assertEqual(n, 2)
        trades.rebuild_trades(self.con, ["0xaaa"])
        r = self.con.execute("SELECT ret FROM trades WHERE address='0xaaa'").fetchone()[0]
        self.assertAlmostEqual(r, (10 - 0.06) / 100)

    def test_market_and_snapshot(self):
        ingest.refresh_market(self.con, self.c, self.cfg, ["BTC"])
        ingest.snapshot_ctx(self.con, self.c, self.cfg)
        self.assertGreater(self.con.execute("SELECT COUNT(*) FROM candles").fetchone()[0], 0)
        self.assertGreater(self.con.execute("SELECT COUNT(*) FROM funding").fetchone()[0], 0)
        coins = [r[0] for r in self.con.execute("SELECT coin FROM asset_ctx")]
        self.assertIn("BTC", coins)
        self.assertNotIn("DOGE", coins)  # untracked coins aren't stored


class TestFlow(unittest.TestCase):
    def test_flow_and_wallets(self):
        con = connect()
        b = FlowBuffer()
        for side in ("B", "A", "B"):
            b.add({"coin": "ETH", "side": side, "px": "2000", "sz": "10", "time": 120_000, "tid": 1,
                   "hash": "0x", "users": ["0xBuyer", "0xSeller"]})
        b.flush(con)
        b.add({"coin": "ETH", "side": "B", "px": "2000", "sz": "10", "time": 125_000, "tid": 2,
               "hash": "0x", "users": ["0xBuyer", "0xSeller"]})
        b.flush(con)
        row = con.execute("SELECT buy_ntl, sell_ntl, n FROM flow_1m WHERE coin='ETH'").fetchone()
        self.assertEqual(tuple(row), (60000.0, 20000.0, 4))
        w = con.execute("SELECT notional FROM seen_wallets WHERE address='0xbuyer'").fetchone()[0]
        self.assertEqual(w, 80000.0)
        # the stream also builds live 1m candles: both flushes land in the same minute (open kept, volume summed)
        b.add({"coin": "ETH", "side": "B", "px": "2010", "sz": "1", "time": 150_000, "tid": 3, "hash": "0x", "users": []})
        b.flush(con)
        c = con.execute("SELECT o,h,l,c,v FROM candles WHERE coin='ETH' AND interval='1m' AND t=120000").fetchone()
        self.assertEqual(tuple(c), (2000.0, 2010.0, 2000.0, 2010.0, 41.0))
        con.execute("DELETE FROM candles WHERE coin='ETH'")
        con.commit()


class TestWal(unittest.TestCase):
    def test_checkpoint_waits_for_old_reader_then_truncates(self):
        con = connect()
        reader = connect(readonly=True)
        reader.execute("BEGIN")
        reader.execute("SELECT COUNT(*) FROM kv").fetchone()     # reader pinned to the current snapshot
        con.execute("INSERT OR REPLACE INTO kv(k,v) VALUES('wal_test','1')")
        con.commit()                                              # newer than the reader's snapshot
        self.assertFalse(checkpoint(timeout=0.2))                 # reset blocked while the reader is open
        reader.execute("COMMIT")
        reader.close()
        self.assertTrue(checkpoint(timeout=5))
        self.assertEqual(os.path.getsize(str(db_path()) + "-wal"), 0)

    def test_position_api_calls_never_hold_the_write_lock(self):
        con = connect()
        other = sqlite3.connect(db_path(), timeout=0)             # any write that needs the lock fails at once

        class SlowClient:
            def clearinghouse_state(self_, addr):
                other.execute("INSERT OR REPLACE INTO kv(k,v) VALUES('during_api', ?)", (addr,))
                other.commit()
                return {"assetPositions": [], "marginSummary": {"accountValue": "5"}}

        tracker.poll_positions(con, SlowClient(), ["0xaaa", "0xbbb"])
        other.close()
        n = con.execute("SELECT COUNT(*) FROM account_state WHERE address IN ('0xaaa','0xbbb')").fetchone()[0]
        self.assertEqual(n, 2)


class TestCopyGrading(unittest.TestCase):
    def test_graded_from_alert_price_and_gate_pauses_losing_side(self):
        import json
        from edgelab.opportunities import copy_gate, copy_pct, track_record
        con = connect()
        con.execute("DELETE FROM opportunities")
        # trader made +1% (100 -> 101) but EdgeLab only saw it at 101: the copier lost the fees
        for i in range(5):
            con.execute("INSERT INTO opportunities(ts,address,coin,side,entry_px,score,details,status,pushed,closed_ts,"
                        "exit_px,result_pct) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (i, "0xa", "BTC", "LONG", 100.0, 80, json.dumps({"alert_px": 101.0}), "closed", 1, i + 1, 101.0, 1.0))
        con.commit()
        self.addCleanup(con.close)
        r = con.execute("SELECT * FROM opportunities LIMIT 1").fetchone()
        self.assertAlmostEqual(copy_pct(r), -0.10)
        self.assertLess(copy_gate(con, "LONG")[1], 0)
        self.assertIsNone(copy_gate(con, "SHORT"))  # too few to judge: don't block
        rec = track_record(con)
        self.assertEqual(rec["paused"], ["LONG"])
        self.assertAlmostEqual(rec["alerted"]["trader_avg_pct"], 1.0)

    def test_paper_trade_closes_with_the_trader(self):
        import json
        from edgelab.opportunities import close, paper_record, take
        con = connect()
        self.addCleanup(con.close)
        con.execute("DELETE FROM opportunities")
        con.execute("DELETE FROM paper_trades")
        con.execute("INSERT INTO opportunities(ts,address,coin,side,entry_px,score,details,status,pushed) VALUES(?,?,?,?,?,?,?,?,?)",
                    (1, "0xb", "ETH", "SHORT", 100.0, 70, json.dumps({"plan": {"stop_px": 105.0}}), "open", 0))
        con.commit()
        oid = con.execute("SELECT id FROM opportunities").fetchone()[0]
        t = take(con, oid, "looked oversold")
        self.assertEqual(t["entry_px"], 100.0)            # no live price in tests: the trader's entry
        with self.assertRaises(ValueError):
            take(con, oid)                                  # not twice
        close(con, config.load(), "0xb", "ETH", 98.0)      # the trader closes: so does the paper trade
        p = paper_record(con)
        self.assertEqual((p["closed"], p["items"][0]["status"]), (1, "closed"))
        self.assertAlmostEqual(p["items"][0]["result_pct"], 2.0 - 0.10)
        ctx = p["items"][0]["context"]
        self.assertEqual((ctx["kind"], ctx["plan"]["stop_px"]), ("copy", 105.0))   # the whole picture is saved with it
        self.assertIsNone(p["insights"])                                          # too few closed trades to compare
        for res, score in ((1.5, 90), (0.8, 80), (-1.0, 60), (-0.5, 70)):
            con.execute("INSERT INTO paper_trades(ts,opp_id,coin,side,entry_px,status,result_pct,context) VALUES(1,0,'X','LONG',1,'closed',?,?)",
                        (res, json.dumps({"score": score, "kind": "setup"})))
        con.commit()
        ins = paper_record(con)["insights"]
        sc = next(m for m in ins["measures"] if m["measure"] == "Score when taken")
        self.assertEqual((ins["winners"], ins["losers"], sc["winners"], sc["losers"]), (3, 2, 80.0, 65.0))


class TestVolume(unittest.TestCase):
    def test_capitulation_setup_is_found_live_and_closes_at_hold(self):
        import json
        from edgelab import volume
        from edgelab.db import now_ms
        con = connect()
        self.addCleanup(con.close)
        cfg = config.load()
        now = now_ms() // volume.BAR * volume.BAR
        n, px = 300, 100.0
        rows = []
        for i in range(n):            # flat and quiet, then a 4h slide ending in a high-volume down candle
            t = now - (n - i) * volume.BAR
            o = px
            px = px * (0.995 if i >= n - 16 else 1 + (0.0004 if i % 2 else -0.0004))
            rows.append(("TST", "15m", t, o, max(o, px) * 1.001, min(o, px) * 0.999, px, 20.0 if i == n - 1 else 1.0))
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)", rows)
        con.execute("DELETE FROM opportunities")
        con.execute("DELETE FROM volume_signals")
        params = {"ratio": 3.0, "hold": 16, "stop": 5.0, "z": 1.5}
        con.execute("INSERT OR REPLACE INTO volume_patterns VALUES(?,?,?,?,?,?,?)",
                    ("capitulation_bounce", "LONG", 16, "d", "active", now,
                     json.dumps({"params": params, "history": {"all": {"n": 40, "win_rate": .6, "mean_pct": .5}}, "live": {"n": 2}})))
        con.commit()
        b = volume.bars(con, "TST")
        self.assertGreater(b["ratio"].iloc[-1], 10)
        self.assertLess(b["z4h"].iloc[-1], -1.5)
        r = volume.scan(con, cfg, now=now)
        self.assertIn(("TST", "capitulation_bounce"), r["signals"])       # every matching family is recorded...
        self.assertIn(("TST", "breakdown_short"), r["signals"])           # ...even one with no status yet
        self.assertEqual(r["alerts"], [("TST", "capitulation_bounce")])    # ...but only the active one alerts
        self.assertEqual(volume.scan(con, cfg, now=now)["signals"], [])    # same candle: not twice
        o = con.execute("SELECT * FROM opportunities WHERE address='pattern:capitulation_bounce'").fetchone()
        # capitulation bounce didn't hold up over 2 years: shown at 45, never alerted
        self.assertEqual((o["side"], o["status"], o["pushed"], o["score"]), ("LONG", "open", 0, 45))
        self.assertEqual(volume.close_due(con, cfg, now=now + volume.BAR), 0)        # hold not over, no stop
        self.assertEqual(volume.close_due(con, cfg, now=now + 17 * volume.BAR), 2)   # both signals at their hold
        self.assertEqual(con.execute("SELECT status FROM opportunities WHERE id=?", (o["id"],)).fetchone()[0], "closed")
        self.assertEqual(volume.live_record(con, "capitulation_bounce", params)["n"], 1)
        bt = volume.backtest(con, "capitulation_bounce", {"z": 1.5})
        self.assertEqual(bt["params"]["z"], 1.5)
        self.assertEqual(volume.compound(con, "capitulation_bounce", {"z": 1.5})["weeks"], 0)   # too few trades: says so
        self.assertIn("insufficient", {p["status"] for p in volume.mine(con, cfg)["patterns"]})
        # chart timeframes: 3m candles are built from 1m ones (first open, max high, min low, last close, summed volume)
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)",
                        [("TST", "1m", now - 6 * 60_000 + i * 60_000, 10 + i, 11 + i, 9 + i, 10.5 + i, 1.0) for i in range(6)])
        con.commit()
        c3 = volume.chart(con, "TST", 1, "3m")["candles"]
        self.assertEqual(len(c3), 2)
        self.assertEqual((c3[0][1], c3[0][2], c3[0][3], c3[0][4], c3[0][5]), (10, 13, 9, 12.5, 3.0))
        self.assertEqual(volume.chart(con, "TST", 1, "15m")["bar_ms"], volume.BAR)
        # the forming 15m bar is built from live 1m candles newer than the last stored 15m candle
        last15 = con.execute("SELECT MAX(t) FROM candles WHERE coin='TST' AND interval='15m'").fetchone()[0]
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)",
                        [("TST", "1m", last15 + volume.BAR + i * 60_000, 50 + i, 51 + i, 49 + i, 50.5 + i, 2.0) for i in range(3)])
        con.commit()
        c15 = volume.chart(con, "TST", 1, "15m")["candles"]
        self.assertEqual(c15[-1][0], last15 + volume.BAR)
        self.assertEqual((c15[-1][1], c15[-1][2], c15[-1][4], c15[-1][5]), (50, 53, 52.5, 6.0))
        self.assertEqual(len(volume.chart(con, "TST", 1, "15m", since=last15)["candles"]), 2)   # polling: last stored + forming
        con.execute("DELETE FROM candles WHERE coin='TST'")
        con.execute("DELETE FROM volume_signals")
        con.commit()


class TestSignals(unittest.TestCase):
    def test_features_regime_confluence_feed_and_grades(self):
        import json
        import time
        from edgelab import signals, volume
        from edgelab.db import kv_set, now_ms
        con = connect()
        self.addCleanup(con.close)
        now = now_ms() // volume.BAR * volume.BAR
        ts = [now - (200 - i) * volume.BAR for i in range(200)]
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)",
                        [("SIG", "15m", t, 100, 101, 99, 100.5, 1.0) for t in ts]
                        + [("SIG", "bn15m", t, 100, 101, 99, 100.0, 1.0) for t in ts]                  # Binance 0.5% lower
                        + [("BTC", "15m", t, 1, 1, 1, 100 * 1.001 ** i, 1.0) for i, t in enumerate(ts)])  # BTC trending up
        con.executemany("INSERT OR REPLACE INTO oi_hist VALUES(?,?,?)", [("SIG", t, 1000 * 1.01 ** i) for i, t in enumerate(ts)])
        con.commit()
        b = volume.bars(con, "SIG")
        self.assertAlmostEqual(b["gap"].iloc[-1], 0.5, places=6)
        self.assertAlmostEqual(b["oi_ch"].iloc[-1], (1.01 ** 4 - 1) * 100, places=6)   # OI over the hour before the candle
        self.assertEqual(b["regime"].iloc[-1], "up")
        self.assertEqual(volume.regime_now(con)["regime"], "up")
        self.assertEqual(volume.regime_stats(con, [(-0.01, 0, ts[-1], "SIG")] * 20)["up"]["blocked"], True)  # loses there: off
        # live evidence: every source agrees with a long (network checks stubbed)
        kv_set(con, "markets", {"at": time.time(), "coins": [{"coin": "SIG", "px": 100.5, "oi_ch1h": 2.0, "ch1h": 0.5,
                                                               "funding_apr": -20, "buy_share_5m": 70}]})
        old = signals._book, signals._binance_mark
        signals._book, signals._binance_mark = (lambda c: (300.0, 100.0)), (lambda con, c: 100.0)
        self.addCleanup(lambda: setattr(signals, "_book", old[0]) or setattr(signals, "_binance_mark", old[1]))
        cf = signals.confluence(con, "SIG", "LONG")
        self.assertEqual((cf["net"], cf["agree"], cf["against"]), (5, 5, 0))
        self.assertEqual(signals.confluence(con, "SIG", "SHORT")["net"], -5)
        # the feed: plan, leverage, expiry and evidence for an open setup signal
        d = {"pattern": "capitulation_bounce", "alert_px": 100.0, "exit_ts": now + 4 * 3_600_000, "factors": cf, "regime": "up",
             "plan": {"stop_px": 95.0, "target_px": 102.0, "stop_pct_from_now": 5.0, "target_pct_from_now": 2.0}}
        con.execute("DELETE FROM opportunities")
        con.execute("INSERT INTO opportunities(ts,address,coin,side,entry_px,score,tier,reasons,details,status,pushed) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (now, "pattern:capitulation_bounce", "SIG", "LONG", 100.0, 100, "pattern", "[]", json.dumps(d), "open", 1))
        con.execute("DELETE FROM volume_signals")
        for ret, net in ((1.0, 3), (2.0, 2), (-1.0, 0)):
            con.execute("INSERT INTO volume_signals(pattern,coin,side,status,ret_pct,factors) VALUES('x','SIG','LONG','closed',?,?)",
                        (ret, json.dumps({"net": net, "factors": [{"k": "oi", "v": 1 if net else -1, "text": ""}]})))
        con.commit()
        f = signals.feed(con)
        it = f["items"][0]
        self.assertEqual((it["coin"], it["top"], it["lev"], it["expires"], it["factors"]["net"]), ("SIG", True, 10, d["exit_ts"], 5))
        self.assertEqual(f["regime"]["regime"], "up")
        g = {x["bucket"]: x for x in f["grades"]["by_net"]}
        self.assertEqual((g["2+ more agree"]["n"], g["2+ more agree"]["avg_pct"], g["against or none"]["n"]), (2, 1.5, 1))
        oi = next(x for x in f["grades"]["factors"] if x["k"] == "oi")
        self.assertEqual((oi["agree"]["n"], oi["against"]["avg_pct"]), (2, -1.0))
        for q in ("DELETE FROM candles WHERE coin IN ('SIG','BTC')", "DELETE FROM oi_hist", "DELETE FROM opportunities",
                  "DELETE FROM volume_signals", "DELETE FROM kv WHERE k='markets'"):
            con.execute(q)
        con.commit()
        volume._REG = {}


class TestCopyScore(unittest.TestCase):
    def test_score_follows_the_traders_recent_copy_record(self):
        from edgelab.db import now_ms
        from edgelab.opportunities import copy_record, score_opportunity
        con = connect()
        self.addCleanup(con.close)
        con.execute("DELETE FROM trades WHERE address IN ('0xgood','0xbad')")
        n = now_ms()
        for i in range(30):   # good: 70% winners of +3%, 6h holds; bad: losers
            con.execute("INSERT INTO trades(address,coin,direction,entry_time,exit_time,ret,entry_notional) VALUES(?,?,?,?,?,?,1000)",
                        ("0xgood", "ETH", "long", n - (i + 2) * 86_400_000, n - (i + 2) * 86_400_000 + 6 * 3_600_000, .03 if i % 10 < 7 else -.01))
            con.execute("INSERT INTO trades(address,coin,direction,entry_time,exit_time,ret,entry_notional) VALUES(?,?,?,?,?,?,1000)",
                        ("0xbad", "ETH", "long", n - (i + 2) * 86_400_000, n - (i + 2) * 86_400_000 + 600_000, -.01))
        con.commit()
        self.assertEqual(copy_record(con, "0xgood")["n"], 30)
        cfg = config.load()
        good = score_opportunity(con, cfg, "0xgood", "ETH", "LONG", 100.0, 1000.0, 100.2)
        bad = score_opportunity(con, cfg, "0xbad", "ETH", "LONG", 100.0, 1000.0, 100.2)
        self.assertEqual((good["score"], bad["score"]), (90, 0))   # 50 +30 record +10 hold; 50 -30 record -25 hold
        late = score_opportunity(con, cfg, "0xgood", "ETH", "LONG", 100.0, 1000.0, 102.0)
        self.assertEqual((late["score"], late["late"]), (70, True))
        con.execute("DELETE FROM trades WHERE address IN ('0xgood','0xbad')")
        con.commit()


class TestELSignals(unittest.TestCase):
    def test_consensus_short_fires_once_and_basket_picks_sides(self):
        from edgelab import binance, el_signals, signals
        from edgelab.db import kv_set, now_ms
        con = connect()
        self.addCleanup(con.close)
        n = now_ms()
        for q in ("DELETE FROM positions", "DELETE FROM opportunities", "DELETE FROM volume_signals", "DELETE FROM trades WHERE address LIKE '0xp%'",
                  "DELETE FROM kv WHERE k IN ('consensus_prev','funding_fade_day')"):
            con.execute(q)
        for k in range(3):   # three proven traders: 30 trades in 60 days, 70% won
            for i in range(30):
                con.execute("INSERT INTO trades(address,coin,direction,entry_time,exit_time,ret,entry_notional) VALUES(?,?,?,?,?,?,1000)",
                            (f"0xp{k}", "ETH", "long", n - (i + 2) * 86_400_000, n - (i + 2) * 86_400_000 + 6 * 3_600_000, .03 if i % 10 < 7 else -.01))
            con.execute("INSERT INTO positions VALUES(?,?,?,?,?,?,?,?,?,?)", (f"0xp{k}", "ZZZ", -1.0, 10, 10, 10, 0, 5, None, n))
        con.execute("INSERT OR REPLACE INTO candles VALUES('ZZZ','1m',?,10,10,10,10,1)", (n // 60_000 * 60_000,))
        con.commit()

        def cleanup():   # runs even if an assertion fails, so later tests never see this test's rows
            for q in ("DELETE FROM positions", "DELETE FROM opportunities", "DELETE FROM volume_signals", "DELETE FROM trades WHERE address LIKE '0xp%'",
                      "DELETE FROM candles WHERE coin='ZZZ' OR coin LIKE 'C%'", "DELETE FROM binance_symbols WHERE base LIKE 'C%'"):
                con.execute(q)
            con.commit()
            from edgelab import db
            db._TTL.clear()
        self.addCleanup(cleanup)
        self.assertEqual(el_signals.consensus(con, config.load()), ["ZZZ"])
        self.assertEqual(el_signals.consensus(con, config.load()), [])          # still 3 short: not a new crossing
        o = con.execute("SELECT score, pushed, side FROM opportunities WHERE address='pattern:consensus_short'").fetchone()
        self.assertEqual(tuple(o), (70, 0, "SHORT"))                             # testing: shown, not alerted
        # funding fade: 40+ liquid coins, the most negative funding goes long
        coins = [f"C{i}" for i in range(45)]
        con.executemany("INSERT OR REPLACE INTO binance_symbols VALUES(?,?,0)", [(c, c + "USDT") for c in coins])
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,1,1,1,1,1)",
                        [(c, "15m", n // 900_000 * 900_000) for c in coins] + [(c, "1m", n // 60_000 * 60_000) for c in coins])   # a fresh price
        con.commit()
        def fake(path, **kw):
            if path.endswith("ticker/24hr"):
                return [{"symbol": c + "USDT", "quoteVolume": "1000000"} for c in coins]
            return [{"fundingRate": str((int(kw["symbol"][1:-4]) - 22) / 10000)}]
        old = binance._get
        binance._get = fake
        self.addCleanup(lambda: setattr(binance, "_get", old))
        kv_set(con, "funding_fade_day", -1)
        legs = el_signals.funding_fade(con, config.load(), every_days=1)
        self.assertEqual(len(legs), 40)
        self.assertIn(("C0", "LONG"), legs)
        self.assertIn(("C44", "SHORT"), legs)
        f = signals.feed(con)
        self.assertEqual(len(f["basket"]["legs"]), 40)                        # one panel, not 40 cards
        self.assertFalse(any(x["name"].startswith("funding fade") for x in f["items"]))


class TestKronosSign(unittest.TestCase):
    def test_recorded_forecast_is_graded_not_scored(self):
        import json
        from edgelab import kronos_sign, signals
        con = connect()
        self.addCleanup(con.close)
        con.execute("DELETE FROM opportunities")
        for i, (agree, exit_px) in enumerate(((True, 102.0), (True, 101.0), (False, 99.0))):
            con.execute("INSERT INTO opportunities(ts,address,coin,side,entry_px,score,details,status,pushed,exit_px) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (i, "0xk", "ETH", "LONG", 100.0, 70, json.dumps({"alert_px": 100.0, "kronos": {"pred_4h_pct": 0.5, "agree": agree}}),
                         "closed", 0, exit_px))
        con.commit()
        g = next(f for f in signals.grades(con)["factors"] if f["k"] == "kronos")
        self.assertEqual((g["agree"]["n"], g["against"]["n"], g["agree"]["avg_pct"]), (2, 1, 1.4))   # copy % after 0.1% fees
        self.assertIsNone(kronos_sign.record_async(1, "ETH", "LONG", {}))   # outside the running engine: does nothing
        con.execute("DELETE FROM opportunities")
        con.commit()


class TestScreen(unittest.TestCase):
    def test_screen_matches_now_and_backtests_the_rule(self):
        from edgelab import volume
        from edgelab.db import now_ms
        con = connect()
        self.addCleanup(con.close)
        now = now_ms() // volume.BAR * volume.BAR
        n, px, rows = 700, 100.0, []
        for i in range(n):            # a quiet drift; every 50 bars a 16-bar slide ending in a 20x-volume candle (last candle included)
            t, o = now - (n - i) * volume.BAR, px
            slide = (n - 1 - i) % 50 < 16
            px = px * (0.996 if slide else 1 + (0.0004 if i % 2 else -0.0004))
            rows.append(("SCR", "15m", t, o, max(o, px) * 1.001, min(o, px) * 0.999, px, 20.0 if (n - 1 - i) % 50 == 0 else 1.0))
        con.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)", rows)
        con.commit()
        self.addCleanup(lambda: (con.execute("DELETE FROM candles WHERE coin='SCR'"), con.commit()))
        b = volume.bars(con, "SCR")
        self.assertLess(b["rsi"].iloc[-1], 30)
        r = volume.screen(con, {"rsi": ("<", 30), "ratio": [">=", "3"]}, "LONG", hold=8, stop=5, target=2)
        self.assertEqual([m["coin"] for m in r["matches_now"]], ["SCR"])
        self.assertLess(r["matches_now"][0]["rsi"], 30)
        self.assertEqual(r["side"], "LONG")
        self.assertEqual(r["params"], {"ratio": 0.0, "hold": 8, "stop": 5.0, "target": 2.0})
        self.assertIn(r["all"]["n"], (12, 13))                  # one trade per spike; the last spike has no future bars
        for k in ("win_rate", "mean_pct", "p_day"):
            self.assertIn(k, r["all"])
        self.assertEqual(r["discovery"]["n"] + r["holdout"]["n"], r["all"]["n"])
        self.assertIn("optimistic", r["caveat"])
        self.assertEqual(volume.screen(con, {"brk": ("==", "up"), "quiet": (">", "true")}, "SHORT")["matches_now"], [])
        with self.assertRaises(ValueError):
            volume.screen(con, {"nope": (">", 1)})
        ch = volume.chart(con, "SCR", days=1)
        self.assertIn(len(ch["candles"]), (95, 96))   # the boundary candle depends on the clock
        self.assertEqual(ch["signals"], [])


class TestCopyRet(unittest.TestCase):
    def test_priced_n_minutes_late_and_null_without_1m_coverage(self):
        from edgelab.features import label_copy_ret
        con = connect()
        self.addCleanup(con.close)
        M = 60_000
        # price = 100 + minute index, minutes 0..59
        con.executemany("INSERT OR REPLACE INTO candles VALUES('ZZZ','1m',?,?,?,?,?,1)",
                        [(i * M, 100.0 + i, 0, 0, 0) for i in range(60)])
        ids = []
        for entry, exit_, d in ((10 * M, 30 * M, "long"), (10 * M, 30 * M, "short"), (50 * M, 59 * M, "long")):
            cur = con.execute("INSERT INTO trades(address,coin,direction,entry_time,exit_time) VALUES(?,'ZZZ',?,?,?)",
                              (f"0xz{len(ids)}", d, entry, exit_))
            ids.append(cur.lastrowid)
            con.execute("INSERT INTO trade_features(trade_id) VALUES(?)", (cur.lastrowid,))
        con.commit()
        self.assertEqual(label_copy_ret(con, 2), 2)
        got = [con.execute("SELECT copy_ret FROM trade_features WHERE trade_id=?", (i,)).fetchone()[0] for i in ids]
        # in at the minute-12 open (112), out at the minute-32 open (132), minus 0.10% fees
        self.assertAlmostEqual(got[0], 132 / 112 - 1 - 0.001)
        self.assertAlmostEqual(got[1], -(132 / 112 - 1) - 0.001)
        self.assertIsNone(got[2])   # exit + 2m is past the last stored candle


class TestGraph(unittest.TestCase):
    def test_market_flow_and_spikes(self):
        import time
        from edgelab import daemon
        from edgelab.dashboard import flow_view
        m = daemon.MarketState()
        m.coins = ["BTC", "ETH", "PONS"]
        now = int(time.time() * 1000) // 60_000 * 60_000 + 30_000   # mid-minute, so "ago" stays inside its bucket
        t = lambda coin, side, px, sz, ago_s: m.on_trade({"coin": coin, "side": side, "px": str(px), "sz": str(sz), "time": now - ago_s * 1000})
        t("BTC", "B", 100, 3, 10); t("BTC", "A", 100, 1, 20)     # this 5m window: +300 bought, 100 sold
        t("BTC", "A", 100, 5, 7 * 60)                             # the 5m window before it
        t("ETH", "A", 10, 10, 30)
        for i in range(1, 61):                                    # PONS: a steady $1,000 a minute for an hour...
            t("PONS", "B", 1, 1000, i * 60)
        meta = {"universe": [{"name": "BTC"}, {"name": "ETH"}, {"name": "PONS"}]}
        ctx = lambda oi: [{"markPx": "100", "prevDayPx": "80", "funding": "0.0001", "openInterest": str(oi), "dayNtlVlm": "1440000"},
                          {"markPx": "10", "prevDayPx": "10", "funding": "0", "openInterest": "1", "dayNtlVlm": "50"},
                          {"markPx": "1", "prevDayPx": "1", "funding": "0", "openInterest": "1", "dayNtlVlm": "0"}]
        m.set_ctx(meta, ctx(10)); m.set_ctx(meta, ctx(11))
        f = {c["coin"]: c for c in m.flow(5, now)}
        self.assertEqual((f["BTC"]["buy"], f["BTC"]["sell"], f["BTC"]["vol"], f["BTC"]["pvol"]), (300, 100, 400, 500))
        self.assertEqual(f["BTC"]["net_pct"], 50.0)
        self.assertEqual(f["BTC"]["ch"], 0.0)
        self.assertEqual(f["BTC"]["oi_ch"], 10.0)
        self.assertEqual(f["BTC"]["funding_apr"], 87.6)
        self.assertEqual(f["ETH"]["net_pct"], -100.0)
        self.assertEqual(f["BTC"]["spike"], 0.4)        # little history: against the 24h average, $1,000 a minute
        self.assertIsNone(f["BTC"]["spiking_since"])
        self.assertEqual(f["PONS"]["spike"], 0.0)       # nothing this minute against its own $1,000 median
        t("PONS", "B", 1.02, 25000, 5)                  # ...then $25,500 in one minute
        f = {c["coin"]: c for c in m.flow(5, now)}
        self.assertEqual(f["PONS"]["spike"], 25.5)
        self.assertEqual(f["PONS"]["ch5m"], 2.0)
        self.assertIsNotNone(f["PONS"]["spiking_since"])
        self.assertEqual([e[1] for e in m.spike_log], ["PONS"])
        self.assertEqual(f["PONS"]["spike_peak"], 25.5)
        t("ETH", "B", 10, 10000, 5)                     # $100,000 in a minute but a $50 day: against the day it's huge
        f = {c["coin"]: c for c in m.flow(1, now)}
        self.assertIsNotNone(f["ETH"]["spiking_since"])
        self.assertEqual(f["PONS"]["spiking_since"], m.spike_log[0][0])   # still the same spike, not a new one
        # two minutes on: this minute is quiet (ratio 0) but the 5m pace still holds the spike, and the peak is kept
        f = {c["coin"]: c for c in m.flow(1, now + 2 * 60_000)}
        self.assertEqual((f["PONS"]["spike"], f["PONS"]["spike5"], f["PONS"]["spike_peak"]), (0.0, 5.5, 25.5))
        self.assertIsNotNone(f["PONS"]["spiking_since"])
        # six minutes on the spike has left the 5m pace too: over, and nothing spikes below the threshold again
        f = {c["coin"]: c for c in m.flow(1, now + 6 * 60_000)}
        self.assertIsNone(f["PONS"]["spiking_since"])
        self.assertIsNone(f["PONS"]["spike_peak"])
        self.assertEqual(len(m.spike_log), 2)
        # a spike that never calms down still ends after SPIKE_MAX_MIN (PONS at $25,500 a minute from minute 7 on)
        for i in range(7, 25):
            t("PONS", "B", 1, 25000, -i * 60 + 5)
        f = {c["coin"]: c for c in m.flow(1, now + 7 * 60_000)}
        self.assertEqual(f["PONS"]["spiking_since"], now + 7 * 60_000)
        f = {c["coin"]: c for c in m.flow(1, now + 21 * 60_000)}
        self.assertEqual(f["PONS"]["spiking_since"], now + 7 * 60_000)
        f = {c["coin"]: c for c in m.flow(1, now + 23 * 60_000)}
        self.assertIsNone(f["PONS"]["spiking_since"])
        con = connect()
        self.addCleanup(con.close)
        daemon.MARKET = m
        try:
            v = flow_view(con, "5m")
        finally:
            daemon.MARKET = None
        self.assertTrue(v["live"])
        self.assertEqual([c["coin"] for c in v["coins"]], ["BTC", "ETH", "PONS"])
        self.assertEqual(v["rotation"]["window"], "5m")
        self.assertFalse(flow_view(con, "1h")["live"])   # no live stream in this process

    def test_rotation_allocation(self):
        from edgelab.daemon import Rotation
        r = Rotation()
        M = 1000
        tr = lambda coin, buyer, seller, usd, m: r.on_trade({"coin": coin, "users": [buyer, seller]}, usd, m)
        # "0xm" is the other side of every trade: by the end it has traded 30+ times in a minute, so it is excluded as HFT too
        # wallet A sells $1,000 of BTC and buys $300 ETH + $300 SOL: $600 moved, split in proportion
        tr("BTC", "0xmaker", "0xA", 1000, M); tr("ETH", "0xA", "0xmaker2", 300, M); tr("SOL", "0xA", "0xmaker3", 300, M)
        v = r.compute("5m", M)
        edges = {(e["from"], e["to"]): (e["usd"], e["wallets"]) for e in v["edges"]}
        self.assertEqual(edges, {("BTC", "ETH"): (300, 1), ("BTC", "SOL"): (300, 1)})
        self.assertEqual(v["coins"]["BTC"], {"in": 0, "out": 600})     # never more than it bought elsewhere
        self.assertEqual(v["total"], 600)
        self.assertEqual(v["wallets"], 1)
        # wallet B sells $500 BTC, buys $1,000 ETH: only $500 can have come from BTC
        tr("BTC", "0xm", "0xB", 500, M); tr("ETH", "0xB", "0xm", 1000, M)
        v = r.compute("5m", M)
        self.assertEqual(v["coins"]["BTC"]["out"], 1100)
        self.assertEqual(v["coins"]["ETH"]["in"], 800)
        self.assertEqual(next(e for e in v["edges"] if e["to"] == "ETH")["wallets"], 2)
        # dust: a $50 buy is ignored; churn: a wallet that mostly buys and sells the same coin is a market maker
        tr("BTC", "0xm", "0xC", 1000, M); tr("DOGE", "0xC", "0xm", 50, M)
        tr("BTC", "0xm", "0xD", 5000, M); tr("BTC", "0xD", "0xm", 4800, M); tr("ETH", "0xD", "0xm", 150, M)
        # rate: a wallet with more than 20 trades a minute in a 1m window is HFT
        for i in range(25):
            tr("BTC", "0xm", "0xE", 100, M)
        tr("ETH", "0xE", "0xm", 2000, M)
        v = r.compute("1m", M)
        self.assertEqual(v["coins"]["BTC"]["out"], 1100)
        self.assertEqual(v["excluded"], 3)   # D (churn), E (rate) and the ever-present counterparty 0xm
        self.assertNotIn("DOGE", v["coins"])
        # window: trades before the window don't count; the history keeps one total per minute
        t5 = r.compute("5m", M)["total"]   # over 5 minutes E and 0xm are slow enough to count, so this is more than 1100
        self.assertGreater(t5, 1100)
        self.assertEqual(r.compute("5m", M + 5)["total"], 0)
        self.assertEqual(r.compute("5m", M + 4)["total"], t5)
        self.assertEqual(r.compute("5m", M + 4)["history"], [[M * 60_000, t5], [(M + 4) * 60_000, t5], [(M + 5) * 60_000, 0]])
        # pruning: buckets older than an hour go, idle wallets go, the wallet cap drops the least recent
        tr("BTC", "0xold", "0xZ", 100, M - 61)
        r.prune(M)
        self.assertNotIn("0xold", r.w)
        self.assertIn("0xa", r.w)
        r.MAX_WALLETS = 2
        tr("BTC", "0xnew1", "0xnew2", 100, M)
        self.assertEqual(set(r.w), {"0xnew1", "0xnew2"})
        self.assertEqual(r.view("bogus")["window"], "5m")


if __name__ == "__main__":
    unittest.main()
