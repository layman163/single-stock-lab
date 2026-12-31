"""Tests for the public provenance catalog and real sandbox integration."""
import ast
from collections import Counter
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
import studio

CATALOG = Path(__file__).resolve().parents[1] / "static" / "opensource-strategies.json"
DATA = json.loads(CATALOG.read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    def test_inventory_and_provenance(self):
        rows = DATA["entries"]
        self.assertEqual(DATA["schema"], 1)
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        counts = Counter(r["status"] for r in rows)
        self.assertEqual(DATA["summary"], dict(total=len(rows),
                         validated=counts["validated"], noTrades=counts["no_trades"],
                         excluded=counts["excluded"]))
        self.assertEqual(Counter(r["framework"] for r in rows),
                         {"Backtrader": 73, "Freqtrade": 41, "LEAN": 5,
                          "Freqtrade 社区": 21, "Jesse": 11, "PyAlgoTrade": 6,
                          "quant-trading": 12, "Backtrader 社区": 2,
                          "cn-trader": 1, "Hikyuu": 5})
        self.assertEqual(DATA["scannedFiles"], 86)
        self.assertEqual(len(DATA["sources"]), 12)
        for r in rows:
            with self.subTest(entry=r["entry"], path=r["path"]):
                self.assertRegex(r["id"], r"^[0-9a-f]{16}$")
                self.assertNotIn("lookahead_bias", r["path"])
                self.assertTrue(r["reason"])
                self.assertTrue(r["note"])
                self.assertIn(r["license"], {"GPL-3.0-only", "GPL-3.0-or-later", "Apache-2.0", "MIT"})
                matches = [s for s in DATA["sources"] if
                           r["sourceUrl"] == s["repository"] + "/blob/" + s["commit"] + "/" + r["path"]]
                self.assertEqual(len(matches), 1)
                self.assertRegex(matches[0]["commit"], r"^[0-9a-f]{40}$")
                if r["status"] == "excluded":
                    self.assertNotIn("code", r)
                    continue
                self.assertIn(r["status"], {"validated", "no_trades"})
                self.assertIn(r["sourceUrl"], r["code"])
                self.assertIn("SPDX-License-Identifier:", r["code"])
                self.assertIn(r["entry"], {n.name for n in ast.parse(r["code"]).body
                                           if isinstance(n, ast.ClassDef)})
                self.assertEqual(r["status"] == "validated", r["fills"] > 0)
                self.assertGreater(r["bars"], 0)
                self.assertIsInstance(r["params"], dict)
        self.assertGreaterEqual(counts["validated"], 100)

    def test_catalog_is_served_as_json(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
            thread = Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                conn = HTTPConnection("127.0.0.1", httpd.server_port, timeout=10)
                conn.request("GET", "/opensource-strategies.json")
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                self.assertIn("application/json", response.getheader("Content-Type"))
                self.assertEqual(json.loads(response.read()), DATA)
                conn.close()
            finally:
                httpd.shutdown()
                thread.join()

    @unittest.skipUnless(studio.available(), "requires the original safe studio runtime")
    def test_representative_strategies_run_in_actual_sandbox(self):
        for framework in ("Backtrader", "Freqtrade", "LEAN", "Freqtrade 社区", "Jesse", "PyAlgoTrade", "quant-trading", "Backtrader 社区", "cn-trader", "Hikyuu"):
            row = next(r for r in DATA["entries"] if r["framework"] == framework
                       and r["status"] == "validated")
            with self.subTest(framework=framework, entry=row["entry"]):
                inspected = studio.handle({"action": "inspect", "code": row["code"]})
                self.assertIn(row["entry"], {x["name"] for x in inspected["classes"]})
                result = studio.handle(dict(DATA["verification"], action="run",
                    code=row["code"], entry=row["entry"], params=row["params"]))
                self.assertEqual(len(result["fills"]), row["fills"])
                self.assertEqual(len(result["rows"]), row["bars"])


if __name__ == "__main__":
    unittest.main()