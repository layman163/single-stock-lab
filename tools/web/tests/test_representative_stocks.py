"""Verify the reference catalog without using market data providers."""
import json
from http.client import HTTPConnection
from pathlib import Path
import sys
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server

CATALOG = server.STATIC / "representative-stocks.json"


class RepresentativeStockTests(unittest.TestCase):
    def test_reference_metadata_and_stock_list(self):
        doc = json.loads(CATALOG.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["reference"]["provider"], "Alpaca SIP")
        self.assertEqual(doc["reference"]["frequency"], "1Day")
        self.assertEqual(doc["reference"]["sessions"], 1509)
        self.assertEqual((doc["reference"]["start"], doc["reference"]["end"]),
                         ("2018-01-02", "2023-12-29"))
        # Transcribed reference numbers, not calculations or live quotes.
        expected = {
            "NVDA": (51.4, -66.3), "LMT": (25.7, -36.7), "LLY": (29.7, -22.5),
            "AAL": (58.3, -84.1), "MSFT": (30.1, -37.2), "NEM": (33.4, -57.7),
            "PG": (20.4, -23.8), "TSLA": (63.7, -73.6), "OXY": (61.1, -88.4),
            "GME": (135.9, -88.3),
        }
        self.assertEqual(len(doc["stocks"]), 10)
        self.assertEqual([r["symbol"] for r in doc["stocks"]], list(expected))
        for row in doc["stocks"]:
            self.assertEqual((row["annual_volatility_pct"], row["max_drawdown_pct"]),
                             expected[row["symbol"]])
            self.assertTrue(row["name"] and row["characteristic"] and row["strategy_types"])
            self.assertEqual(set(row), {
                "symbol", "name", "characteristic", "annual_volatility_pct",
                "max_drawdown_pct", "strategy_types",
            })

    def test_assets_and_entrypoints(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http:
            thread = Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                conn = HTTPConnection("127.0.0.1", http.server_port, timeout=5)
                for path, mime in [
                    ("/representative-stocks.json", "application/json"),
                    ("/representative-stocks.js", "application/javascript"),
                    ("/representative-stocks.css", "text/css"),
                    ("/", "text/html"), ("/studio", "text/html"),
                ]:
                    with self.subTest(path=path):
                        conn.request("GET", path)
                        response = conn.getresponse()
                        body = response.read()
                        self.assertEqual(response.status, 200)
                        self.assertIn(mime, response.getheader("Content-Type"))
                        if path == "/representative-stocks.json":
                            self.assertEqual(json.loads(body), json.loads(CATALOG.read_text("utf-8")))
                        elif path in ("/", "/studio"):
                            self.assertIn(b'representativeStocksButton', body)
                            self.assertIn(b'/representative-stocks.js', body)
                conn.close()
            finally:
                http.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
