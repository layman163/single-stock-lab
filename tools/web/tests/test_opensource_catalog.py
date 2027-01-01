"""Tests for the public provenance catalog and real sandbox integration."""
import ast
from collections import Counter
from http.client import HTTPConnection
import json
import shutil
import subprocess
from pathlib import Path
import sys
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
import studio
import oss_catalog

CATALOG = Path(__file__).resolve().parents[1] / "static" / "opensource-strategies.json"
DATA = oss_catalog.load(CATALOG.parent)


class CatalogTests(unittest.TestCase):
    def check_demo_fills(self, row, result):
        if row["id"] == "99d6c54687edb6a3":
            # Round 35 archived completed orders only. The broker also
            # covered this short before rejecting the new long leg.
            self.assertEqual(row["fills"], 308)
            self.assertEqual(len(result["fills"]), 309)
            self.assertEqual(result["rows"][824][0], "2024-04-15")
            self.assertEqual([f for f in result["fills"] if f[0] == 824],
                             [[824, 625, 68.61, 21.440625, "Market"]])
            self.assertEqual(result["rejected"], 160)
            self.assertEqual(result["shortBars"], 452)
            self.assertEqual(result["equity"][-1], 39464.2266)
        else:
            self.assertEqual(len(result["fills"]), row["fills"])

    @unittest.skipUnless(studio.available(), "requires the isolated Studio runtime")
    def test_qsp_historical_count_and_current_partial_cover(self):
        row = next(r for r in DATA["entries"] if r["id"] == "99d6c54687edb6a3")
        self.assertEqual(row["entry"], "QSP_ts_momentum")
        self.assertIn("308/160", row["note"])
        result = studio.handle(dict(DATA["verification"], action="run",
            code=row["code"], entry=row["entry"], params=row["params"]))
        self.check_demo_fills(row, result)

    def test_inventory_and_provenance(self):
        rows = DATA["entries"]
        self.assertEqual(DATA["schema"], 1)
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        counts = Counter(r["status"] for r in rows)
        self.assertEqual(DATA["summary"], dict(total=len(rows),
                         validated=counts["validated"], noTrades=counts["no_trades"],
                         excluded=counts["excluded"]))
        base_counts = {"Backtrader": 73, "Freqtrade": 41, "LEAN": 5,
                       "Freqtrade 社区": 21, "Jesse": 11, "PyAlgoTrade": 6,
                       "quant-trading": 12, "Backtrader 社区": 2,
                       "cn-trader": 1, "Hikyuu": 5}
        actual = Counter(r["framework"] for r in rows)
        for framework, count in base_counts.items():
            self.assertGreaterEqual(actual[framework], count)
        self.assertGreaterEqual(DATA["scannedFiles"], 86)
        self.assertGreaterEqual(len(DATA["sources"]), 12)
        for r in rows:
            with self.subTest(entry=r["entry"], path=r["path"]):
                self.assertRegex(r["id"], r"^[0-9a-f]{16}$")
                self.assertNotIn("lookahead_bias", r["path"])
                self.assertTrue(r["reason"])
                self.assertTrue(r["note"])
                self.assertIn(r["license"], {"GPL-3.0-only", "GPL-3.0-or-later", "Apache-2.0", "MIT", "MPL-2.0"})
                matches = [s for s in DATA["sources"] if
                           r["sourceUrl"] == s["repository"] + "/blob/" + s["commit"] + "/" + r["path"]]
                self.assertEqual(len(matches), 1)
                width = 64 if r["framework"] == "KevyQuant" else 40
                self.assertRegex(matches[0]["commit"], rf"^[0-9a-f]{{{width}}}$")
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

    def test_duplicate_sources_keep_ids_but_share_rule(self):
        entries = {r["id"]: r for r in DATA["entries"]}
        a, b = (entries[k] for k in ("b64ec597530c8ecb", "61ae17106dc51034"))
        self.assertNotEqual(a["sourceUrl"], b["sourceUrl"])
        self.assertEqual(a["params"], b["params"])
        self.assertEqual([a["fills"], b["fills"]], [145, 145])
        self.assertEqual(oss_catalog.distinct([a, b]), dict(total=1, validated=1, noTrades=0))

    @unittest.skipUnless(studio.available(), "requires isolated Studio")
    def test_shard_selection_through_workbench(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
            thread = Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                host = "127.0.0.1:%d" % httpd.server_port
                conn = HTTPConnection(host, timeout=40)
                conn.request("GET", "/opensource-strategies.json?v=oss-shards-1")
                data = json.loads(conn.getresponse().read())
                for chunk in data["chunks"]:
                    first = json.loads((CATALOG.parent/chunk["file"]).read_text())["entries"][0]
                    row = next(r for r in data["entries"] if r["id"] == first["id"])
                    request = dict(data["verification"], action="run", code=row["code"],
                                   entry=row["entry"], params=row["params"])
                    conn.request("POST", "/api/studio", json.dumps(request), {
                        "Content-Type": "application/json", "Origin": "http://"+host,
                        "X-StockLab-Studio": "1"})
                    response = conn.getresponse()
                    result = json.loads(response.read())
                    self.assertEqual(response.status, 200, result.get("error"))
                    self.check_demo_fills(row, result)
                    self.assertEqual(len(result["rows"]), row["bars"])
                conn.close()
            finally:
                httpd.shutdown()
                thread.join()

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

    @unittest.skipUnless(shutil.which("node"), "requires Node.js for the catalog UI check")
    def test_catalog_ui_is_read_only_without_studio(self):
        source = r"""
// Exercise the actual rendering and capability gating without needing a browser.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const root = process.argv[1];
const source = fs.readFileSync(path.join(root, 'app.js'), 'utf8');
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
function element() {
  return {
    children: [], textContent: '', hidden: false,
    append(child) { this.children.push(child); },
    replaceChildren() { this.children = []; },
    classList: { toggle() {} },
    querySelector() { return element(); }
  };
}
const dom = Object.fromEntries([
  'cards', 'libraryContext', 'categories', 'search', 'library', 'pythonHint',
  'opensourceHint', 'nameHeading', 'summaryHeading'
].map(id => [id, element()]));
dom.search.value = '';
const context = {
  document: {createElement: element}, $: id => dom[id], icon: () => '',
  editor: {watch: false}, studioSignals: null, studioLink: () => '/studio?test',
  openSourceCatalog: data, openSourceLoading: null,
  pythonCategory: 'Python', category: '开源策略', catalog: [], rules: {}
};
vm.createContext(context);
vm.runInContext(source.slice(source.indexOf('const openSourceCategory='), source.indexOf('function updateCount()')), context);
context.drawCards();
assert.equal(dom.cards.children.length, data.summary.total);
assert(dom.cards.children.every(row => row.href.startsWith('https://github.com/') && row.rel === 'noopener noreferrer'));
assert(!dom.categories.innerHTML.includes('Python'));
assert(dom.categories.innerHTML.includes('开源策略'));
context.studioSignals = {};
context.drawCards();
assert.equal(dom.cards.children.filter(row => row.href === '/studio?test').length, data.summary.validated + data.summary.noTrades);
assert.equal(dom.cards.children.filter(row => row.href.startsWith('https://github.com/')).length, data.summary.excluded);"""
        subprocess.run(
            [shutil.which("node"), "-e", source, str(CATALOG.parent)],
            check=True, timeout=20, input=json.dumps(DATA), text=True, encoding="utf8",
        )

    @unittest.skipUnless(studio.available(), "requires the original safe studio runtime")
    def test_representative_strategies_run_in_actual_sandbox(self):
        for framework in ("Backtrader", "Freqtrade", "LEAN", "Freqtrade 社区", "Jesse", "PyAlgoTrade", "quant-trading", "Backtrader 社区", "cn-trader", "Hikyuu", "Pine", "ta4j", "vn.py", "Gekko", "quantstrat", "ai_quant_trade", "py-trade-signal", "trading-utils", "Gekko-Strategies", "Fary Huo", "maverick-mcp", "AI-Strategies-StockMarket", "quant-100", "minibt", "AmpyFin", "solo-quant", "Hypothiq", "Bitrush", "Benchmarking", "Wasabi", "Finbot", "AlgoT", "ThirdCandle", "FiboRange", "RanMACD", "KevyQuant", "MSB", "Anson", "SoloSource", "Regime", "OptionsLab", "Sma3", "JustMACD", "Terminal", "StockForge", "DailyTA", "Quantdom", "Eterna", "EwmaVT", "QuantTools", "SysStrat", "QuantApp", "StratPy", "Falsify", "TGTBT", "WRG", "Monagan", "HuyQuant", "Voleti", "Xiao", "XiaoResearch", "XiaoDaily", "Ozsoy", "QSP", "QuantiHack", "Saraid", "HackDaily", "Rohith", "Gowda", "Finlib", "OrchDaily", "FinlibDaily", "StocksX", "StocksXDaily", "StocksXRules", "QuantSim", "StocksXSignal", "MingCe", "LiangDaily", "LabTargets", "Ludoon", "LabGuards", "LudoonCalendar", "LabFlow", "GordeWeights", "BLLResearch", "TrendLab", "CrazyAlgo", "WCClassic", "WCSignals", "BTWeb", "TradeBotDaily", "Duckling", "TradeBotResearch", "NexusDaily", "AcademyDaily", "HimDaily", "Dolinska", "Emmadi", "RavenDaily", "LiuDaily", "TradeLab", "QuantVol", "NiftyCash", "QRDaily", "StockDaily", "SwingOffline", "StocksXRecords", "LiangDailyRecords", "LudoonRecords", "LiangTargets", "LudoonSignals", "StocksXClasses", "StocksXMore", "ViprasolTargets", "XiaoSignals", "MingCeFinal", "OzsoyFinal", "QSPFinal", "ViprasolTargetsFinal"):
            row = next(r for r in DATA["entries"] if r["framework"] == framework
                       and r["status"] == "validated")
            with self.subTest(framework=framework, entry=row["entry"]):
                inspected = studio.handle({"action": "inspect", "code": row["code"]})
                self.assertIn(row["entry"], {x["name"] for x in inspected["classes"]})
                result = studio.handle(dict(DATA["verification"], action="run",
                    code=row["code"], entry=row["entry"], params=row["params"]))
                self.check_demo_fills(row, result)
                self.assertEqual(len(result["rows"]), row["bars"])

    @unittest.skipUnless(studio.available(), "requires the isolated Studio runtime")
    def test_optimized_strategy_catalog_regression(self):
        for entry in ("FT_TDSequentialStrategy", "FT_StochRSITEMA", "FT_VWAP", "FT_BinHV27"):
            row = next(r for r in DATA["entries"] if r["entry"] == entry)
            with self.subTest(entry=entry):
                result = studio.handle(dict(DATA["verification"], action="run",
                    code=row["code"], entry=entry, params=row["params"]))
                self.check_demo_fills(row, result)
                self.assertEqual(len(result["rows"]), row["bars"])


if __name__ == "__main__":
    unittest.main()