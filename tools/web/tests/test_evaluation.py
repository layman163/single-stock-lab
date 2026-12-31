"""Offline coverage for the research evaluation matrix and local-only API."""
import json
import sys
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluation
import server
import studio


def request():
    return dict(source="demo", start="2021-01-04", split="2023-01-01", end="2024-12-31",
                rolling=False, capital=100000, strategies=[dict(engine="native", id="w75")])


def run(req=None):
    return evaluation.compute(evaluation.validate(req or request()), Event(), lambda *args: None)


class EvaluationTests(unittest.TestCase):
    def test_calendar_windows_and_date_boundary(self):
        windows = evaluation.windows("2020-02-29", "2022-01-01", "2024-12-31", True)
        self.assertEqual(windows[1][3], "2021-12-31")
        self.assertEqual(windows[2][2], "2022-01-01")
        self.assertEqual(windows[3][2:], ("2020-02-29", "2022-02-27"))
        self.assertEqual(len({x[0] for x in windows}), len(windows))

    def test_native_actual_replay_and_cost_baseline(self):
        req = request()
        req["strategies"] += [dict(engine="native", id="combo8"), dict(engine="native", id="market")]
        report = run(req)
        self.assertEqual(report["expected"], 27)
        self.assertEqual(len(report["rows"]), 27)
        self.assertTrue(all(r["status"] == "ok" for r in report["rows"]))
        results = report["summaries"]
        self.assertTrue(all(s["eligible"] for s in results))
        self.assertTrue(all(0 <= s["score"] <= 100 for s in results))
        self.assertEqual([s["score"] for s in results], sorted([s["score"] for s in results], reverse=True))
        rows = [r for r in report["rows"] if r["window"] == "full" and r["id"] == "w75"]
        self.assertEqual([r["scenario"] for r in rows], ["base", "cost", "lag"])
        self.assertLess(rows[1]["baseline"]["ret"], rows[0]["baseline"]["ret"])
        self.assertAlmostEqual(rows[0]["excess"], rows[0]["metrics"]["ret"]-rows[0]["baseline"]["ret"])
        self.assertEqual(report["plan"]["source"], "demo")
        self.assertEqual(len(report["provenance"]["DEMO"]["prices_sha256"]), 64)
        json.dumps(report, allow_nan=False)

    def test_multi_stock_load_once_each_and_missing_stock_not_ranked(self):
        req = request()
        req.update(source="ticker", symbols=["NVDA", "MSFT"])
        original = evaluation.load_data
        plan = evaluation.validate(req)
        def fake(p, symbol, ref):
            if symbol == "MSFT":
                raise evaluation.EvaluationError("missing")
            return original(dict(p, source="demo"), "DEMO", ref)
        with patch.object(evaluation, "load_data", side_effect=fake) as load:
            report = evaluation.compute(plan, Event(), lambda *args: None)
            self.assertEqual(load.call_count, 2)
        self.assertEqual(report["expected"], 18)
        self.assertEqual(report["summaries"][0]["errors"], 9)
        self.assertIsNone(report["summaries"][0]["score"])

    def test_short_holdout_fails_warmup_or_coverage(self):
        req = request()
        req["split"] = "2024-11-01"
        req["strategies"] = [dict(engine="native", id="ma200")]
        report = run(req)
        self.assertFalse(report["summaries"][0]["eligible"])
        self.assertTrue(any(r["status"]=="error" and r["window"]=="holdout" for r in report["rows"]))

    def test_native_parameters_are_frozen(self):
        req = request()
        req["strategies"] = [dict(engine="native", id="w75", params={"weight": 40})]
        report = run(req)
        self.assertEqual(report["plan"]["strategies"][0]["params"]["weight"], 40)
        req["strategies"][0]["params"]["weight"] = 999
        with self.assertRaises(ValueError):
            evaluation.validate(req)

    def test_catalog_unvalidated_and_duplicate_rejected(self):
        cat, _ = evaluation.catalog()
        self.assertEqual(len(cat["stocks"]), 10)
        self.assertTrue(cat["opensource"])
        req = request()
        req["strategies"] = [dict(engine="studio", id="not-valid")]
        with self.assertRaises(evaluation.EvaluationError):
            evaluation.validate(req)
        req["strategies"] = [dict(engine="native", id="w75")]*2
        with self.assertRaises(evaluation.EvaluationError):
            evaluation.validate(req)

    def test_no_fill_and_insolvency(self):
        report = run()
        plan = report["plan"]["strategies"][0]
        for row in report["rows"]:
            row["metrics"]["fills"] = 0
        result = evaluation.summarize(report["rows"], plan)
        self.assertIsNone(result["score"])
        metrics = evaluation.curve_metrics([100, 50, -1], 100, 1, 1)
        self.assertTrue(metrics["insolvent"])
        self.assertIsNone(metrics["sharpe"])
        self.assertLess(metrics["dd"], -1)

    def test_cancelled_never_ranked(self):
        stop = Event()
        def progress(*args):
            stop.set()
        report = evaluation.compute(evaluation.validate(request()), stop, progress)
        self.assertTrue(report["cancelled"])
        self.assertEqual(report["completed"], 1)
        self.assertTrue(all(s["score"] is None for s in report["summaries"]))

    def test_history_and_local_http_authorization(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(evaluation, "REPORTS", Path(folder)):
            jobs = evaluation.Jobs()
            with patch.object(evaluation, "JOBS", jobs):
                with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http:
                    thread = Thread(target=http.serve_forever, daemon=True)
                    thread.start()
                    try:
                        origin = f"http://127.0.0.1:{http.server_port}"
                        def post(req, headers):
                            conn = HTTPConnection("127.0.0.1", http.server_port, timeout=5)
                            conn.request("POST", "/api/evaluation", json.dumps(req),
                                         {"Content-Type": "application/json", **headers})
                            res=conn.getresponse()
                            result=res.status, json.loads(res.read())
                            conn.close()
                            return result
                        self.assertEqual(post({"action":"catalog"}, {"Origin":origin})[0],403)
                        hdr={"Origin":origin,"X-StockLab-Evaluation":"1"}
                        self.assertEqual(post({"action":"catalog"}, hdr)[0],200)
                        self.assertEqual(post({"action":"load","id":"../../outside"},hdr)[0],400)
                        self.assertEqual(post(dict(request(), action="start"),hdr)[0],200)
                        for _ in range(100):
                            status, state = post({"action":"status"},hdr)
                            if state["status"] != "running":
                                break
                            Event().wait(.05)
                        self.assertEqual(status,200)
                        self.assertEqual(state["status"],"complete")
                        listing=post({"action":"history"},hdr)[1]["reports"]
                        self.assertEqual(len(listing),1)
                        self.assertEqual(post({"action":"load","id":listing[0]["id"]},hdr)[1]["report"]["schema"],1)
                        conn=HTTPConnection("127.0.0.1",http.server_port,timeout=5)
                        conn.request("GET","/evaluation")
                        res=conn.getresponse()
                        self.assertEqual(res.status,200)
                        self.assertIn(b"/evaluation.js",res.read())
                        conn.close()
                    finally:
                        http.shutdown()
                        thread.join()

    @unittest.skipUnless(studio.available(), "requires isolated Studio")
    def test_studio_runs_with_same_cost_and_prefix_audit(self):
        req = request()
        req["strategies"] = [dict(engine="studio", id="saved:buy", title="Buy",
                                  entry="Buy", code="import backtrader as bt\nclass Buy(bt.Strategy):\n    def next(self):\n        if not self.position:\n            self.buy()\n")]
        report = run(req)
        self.assertEqual(len(report["rows"]), 6)
        self.assertTrue(all(row["status"] == "ok" for row in report["rows"]))
        self.assertEqual(report["rows"][0]["metrics"]["prefix_audit"],"consistent")
        self.assertEqual(report["summaries"][0]["prefix_failures"],0)
        self.assertTrue(report["summaries"][0]["eligible"])
        self.assertNotIn("code",report["plan"]["strategies"][0])
        self.assertIsNone(report["summaries"][0]["delay_delta"])
        self.assertLess(report["rows"][1]["baseline"]["ret"],report["rows"][0]["baseline"]["ret"])


if __name__ == "__main__":
    unittest.main()
