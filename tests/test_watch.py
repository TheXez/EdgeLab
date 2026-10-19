import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from edgelab import watch  # noqa: E402

RSS = """<?xml version="1.0"?><rss><channel>
<item><title>Original post</title><link>https://www.trumpstruth.org/statuses/2</link><guid>https://www.trumpstruth.org/statuses/2</guid>
<description>&lt;p&gt;Great news for the crypto industry &amp;amp; America&lt;/p&gt;</description></item>
<item><title>Original post</title><link>https://www.trumpstruth.org/statuses/1</link><guid>https://www.trumpstruth.org/statuses/1</guid>
<description>&lt;p&gt;Lovely weather in Scotland today&lt;/p&gt;</description></item>
</channel></rss>"""

CFG = {"watch": {"enabled": True, "alerts": True, "alerts_per_hour": 10,
                 "keywords": ["trump", "elon", "musk", "doge"],
                 "crypto_terms": ["crypto", "coin", "token", "bitcoin", "btc", "solana", "memecoin"]}}


class TruthTest(unittest.TestCase):
    def test_crypto_words_and_tickers_match(self):
        self.assertEqual(watch.truth_matches("Buy the new coin today", CFG["watch"]["crypto_terms"]), ["coin"])
        self.assertIn("$TRUMP", watch.truth_matches("Long $TRUMP now", []))

    def test_unrelated_post_does_not_match(self):
        self.assertEqual(watch.truth_matches("Lovely weather in Scotland", CFG["watch"]["crypto_terms"]), [])

    def test_word_boundaries_avoid_false_hits(self):
        # 'sol' inside 'solution' must not count as Solana
        self.assertEqual(watch.truth_matches("a solution for everyone", ["sol"]), [])
        evm = "0x" + "ab12" * 10
        self.assertIn(evm, watch.truth_matches(f"Check out {evm} today", []))
        mint = "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN"
        self.assertIn(mint, watch.truth_matches(f"Official: {mint}", []))

    def test_feed_parsing_unescapes_html(self):
        posts = watch.parse_truth_feed(RSS)
        self.assertEqual(len(posts), 2)
        guid, url, text = posts[0]
        self.assertEqual(guid, "https://www.trumpstruth.org/statuses/2")
        self.assertEqual(text, "Great news for the crypto industry & America")


class PumpTest(unittest.TestCase):
    def test_keyword_in_name_or_symbol(self):
        self.assertEqual(watch.launch_matches("Trump Coin", "TRMP", CFG["watch"]["keywords"]), ["trump"])
        self.assertEqual(watch.launch_matches("Elon Doge", "EDOGE", CFG["watch"]["keywords"]), ["elon", "doge"])

    def test_no_match(self):
        self.assertEqual(watch.launch_matches("Cat Hat", "CAT", CFG["watch"]["keywords"]), [])


class CheckTruthTest(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.con.execute("CREATE TABLE journal(id INTEGER PRIMARY KEY, ts INTEGER, kind TEXT, title TEXT, body TEXT, tags TEXT)")
        watch._alerts_sent.clear()

    def fetch(self, xml):
        resp = mock.Mock(text=xml, content=xml.encode("utf-8"))
        resp.raise_for_status = lambda: None
        return mock.patch("edgelab.watch.requests.get", return_value=resp)

    def test_first_run_is_silent(self):
        with self.fetch(RSS), mock.patch("edgelab.watch._alert") as alert:
            out = watch.check_truth(self.con, CFG)
        self.assertTrue(out["seeded"])
        alert.assert_not_called()

    def test_only_new_crypto_posts_alert(self):
        with self.fetch(RSS):
            watch.check_truth(self.con, CFG)
        newer = RSS.replace("</channel>", """<item><title>x</title><link>https://www.trumpstruth.org/statuses/3</link>
<guid>https://www.trumpstruth.org/statuses/3</guid><description>&lt;p&gt;Bitcoin is going up&lt;/p&gt;</description></item></channel>""")
        with self.fetch(newer), mock.patch("edgelab.watch._alert") as alert:
            out = watch.check_truth(self.con, CFG)
        self.assertEqual(out["new"], 1)
        self.assertEqual(out["alerted"], 1)
        alert.assert_called_once()
        self.assertIn("Bitcoin", alert.call_args[0][1])

    def test_alerts_are_capped_per_hour(self):
        cfg = {"watch": {**CFG["watch"], "alerts_per_hour": 2}}
        items = "".join(f"<item><guid>g{i}</guid><link>l{i}</link><description>crypto {i}</description></item>" for i in range(5))
        with self.fetch("<rss><channel>" + "<item><guid>seed</guid><link>s</link><description>x</description></item>" + "</channel></rss>"):
            watch.check_truth(self.con, cfg)
        with self.fetch(f"<rss><channel>{items}</channel></rss>"), mock.patch("edgelab.watch._alert") as alert:
            out = watch.check_truth(self.con, cfg)
        self.assertEqual(alert.call_count, 2)
        self.assertEqual(out["alerted"], 2)

    def test_disabled_stream_returns_without_connecting(self):
        import asyncio

        class NeverStop:
            def is_set(self):
                return False

        with mock.patch("websockets.connect") as connect:
            asyncio.run(watch.pump_stream({"watch": {**CFG["watch"], "enabled": False}}, NeverStop()))
        connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
