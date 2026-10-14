import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from edgelab import listings  # noqa: E402

BINANCE = {"BTC": "BTCUSDT (TRADING)", "ETH": "ETHUSDT (TRADING)"}
HL = {"BTC": "perp", "ETH": "perp"}


class ListingsTest(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.con.execute("CREATE TABLE journal(id INTEGER PRIMARY KEY, ts INTEGER, kind TEXT, title TEXT, body TEXT, tags TEXT)")
        self.cfg = {"api_url": "unused", "listings": {"alerts": True}}

    def run_check(self, binance, hl, cfg=None):
        fakes = {"binance": lambda c: binance, "hyperliquid": lambda c: hl}
        with mock.patch.dict(listings.VENUES, fakes), mock.patch("edgelab.listings._alert") as alert:
            result = listings.check(self.con, cfg or self.cfg)
        return result, alert

    def test_first_run_records_the_current_list_without_alerting(self):
        result, alert = self.run_check(BINANCE, HL)
        self.assertTrue(result["binance"]["seeded"])
        alert.assert_not_called()

    def test_new_coin_alerts_once_then_stays_quiet(self):
        self.run_check(BINANCE, HL)
        new = {**BINANCE, "NEW": "NEWUSDT (PENDING_TRADING)"}
        result, alert = self.run_check(new, HL)
        self.assertEqual(result["binance"]["new"], ["NEW"])
        alert.assert_called_once()
        self.assertEqual(alert.call_args[0][0], "binance")
        result, alert = self.run_check(new, HL)
        self.assertEqual(result["binance"]["new"], [])
        alert.assert_not_called()

    def test_hyperliquid_listing_is_detected_separately(self):
        self.run_check(BINANCE, HL)
        result, alert = self.run_check(BINANCE, {**HL, "SOL": "perp"})
        self.assertEqual(result["hyperliquid"]["new"], ["SOL"])
        self.assertEqual(result["binance"]["new"], [])
        alert.assert_called_once()

    def test_a_venue_that_fails_is_skipped_and_others_still_run(self):
        self.run_check(BINANCE, HL)
        def boom(cfg):
            raise RuntimeError("HTTP 451")
        with mock.patch.dict(listings.VENUES, {"binance": boom, "hyperliquid": lambda c: {**HL, "XRP": "perp"}}), \
                mock.patch("edgelab.listings._alert") as alert:
            result = listings.check(self.con, self.cfg)
        self.assertIn("error", result["binance"])
        self.assertEqual(result["hyperliquid"]["new"], ["XRP"])
        alert.assert_called_once()

    def test_alerts_can_be_switched_off_but_are_still_recorded(self):
        self.run_check(BINANCE, HL)
        off = {"api_url": "unused", "listings": {"alerts": False}}
        _, alert = self.run_check({**BINANCE, "NEW": "NEWUSDT (TRADING)"}, HL, cfg=off)
        alert.assert_not_called()
        rows = self.con.execute("SELECT coin FROM listing_events").fetchall()
        self.assertEqual(rows, [("NEW",)])


if __name__ == "__main__":
    unittest.main()
