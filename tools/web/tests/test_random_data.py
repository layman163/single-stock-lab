from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import marketdata
import server


class RandomWebTests(unittest.TestCase):
    def test_real_entrypoint_with_no_network(self):
        with TemporaryDirectory() as tmp, patch.object(server,"RUNS",Path(tmp)/"runs"), \
             patch.object(marketdata,"history",side_effect=AssertionError("unexpected vendor query")), \
             patch.object(marketdata,"read_url",side_effect=AssertionError("unexpected network query")):
            request=dict(ticker="randmu2d1",timeframe="1Day",years=0,rules=["hold","ma200","market"])
            result=server.run(request)
            again=server.run(request)
            m=result["meta"]
            self.assertEqual(m["symbol"],"RANDMU2D1")
            self.assertTrue(m["quote"]["synthetic"])
            self.assertEqual(m["benchmark"],"RANDINDEX")
            self.assertEqual(result["chart"]["candles"][0],[100,100,100,100])
            self.assertEqual(result["curves"],again["curves"])
            self.assertEqual(result["market_sources"],{})
            self.assertEqual(m["inputs_sha256"],again["meta"]["inputs_sha256"])
            self.assertGreater(m["results"]["hold"]["orders"],0)
            self.assertEqual(len(result["sessions"]),len(result["dates"]))
            subset=server.run(dict(request,start="2022-01-01",end="2022-12-31"))
            offset=result["dates"].index(subset["dates"][0])
            self.assertEqual(subset["chart"]["candles"],result["chart"]["candles"][offset:offset+len(subset["dates"])])

    def test_reject_intraday_real_lookup_and_bad_symbol(self):
        with self.assertRaisesRegex(marketdata.QuoteError,"仅支持日线"):
            marketdata.load(dict(ticker="RANDMU2D1",timeframe="5Min"))
        with self.assertRaises(marketdata.QuoteError):
            marketdata.normalize("RANDMU2D1")
        with self.assertRaises(marketdata.QuoteError):
            marketdata.load(dict(ticker="RANDMU2D100"))
