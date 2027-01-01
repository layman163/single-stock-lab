"""Synthetic public fixtures only. No saved user code or provider access."""

import json
import sys
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluation as ev
import evaluation_v2 as v2
import strategy_hub as hub

from stocklab.market import FIELDS
from tools.web.tests.test_evaluation_quality import bar, make_plan, run


class Parity(unittest.TestCase):
    @unittest.skipUnless(ev.studio.local_available(), "requires isolated Linux worker")
    def test_equal_orders_and_fees(self):
        bars = tuple(bar(i, 100) for i in range(120))
        prices = (
            ",".join(FIELDS)
            + "\n"
            + "".join(f"DEMO,{b.day},100,100,100,100,1000,1,0,\n" for b in bars)
        )
        for cash in (10000, 100000):
            code = f"""import backtrader as bt
class Buy(bt.Strategy):
    def next(self):
        if len(self) == 1:
            self.buy(size={cash // 1000})
"""
            plan = ev.validate(
                {
                    "source": "demo",
                    "start": bars[0].day,
                    "split": bars[60].day,
                    "end": bars[-1].day,
                    "rolling": False,
                    "capital": cash,
                    "strategies": [
                        {
                            "engine": "native",
                            "id": "w50",
                            "params": {"weight": 10, "mode": "bars", "interval": 1},
                        },
                        {
                            "engine": "studio",
                            "id": "saved:buy",
                            "title": "A",
                            "entry": "Buy",
                            "code": code,
                        },
                    ],
                },
                snapshot=({"native": [{"id": "w50", "title": "Z"}], "studio": True}, {}),
            )
            plan.update(v2=True, weights=v2.WEIGHTS)
            report = run(plan, {"DEMO": (bars, (), prices, {})})
            self.assertFalse([r.get("error") for r in report["rows"] if r["status"] != "ok"])
            a, b = report["summaries"]
            self.assertEqual([a["engine"], b["engine"]], ["studio", "native"])
            self.assertTrue(a["eligible"] and b["eligible"])
            self.assertEqual(a["score"], b["score"])
            self.assertIsNone(a["delay_delta"])
            for window, *_ in plan["periods"]:
                for scenario, rate in (("base", 0.0005), ("cost", 0.0025)):
                    pair = [
                        r
                        for r in report["rows"]
                        if r["window"] == window and r["scenario"] == scenario
                    ]
                    self.assertEqual(len(pair), 2)
                    self.assertEqual(pair[0]["baseline"], pair[1]["baseline"])
                    if window == "full" and scenario == "base":
                        left, right = [r["metrics"]["diagnostics"] for r in pair]
                        self.assertEqual(left.keys(), right.keys())
                        for key, x in left.items():
                            y = right[key]
                            self.assertEqual((x["n"], x["reason"]), (y["n"], y["reason"]), key)
                            if x["value"] is not None:
                                self.assertAlmostEqual(x["value"], y["value"], msg=key)
                    for r in pair:
                        self.assertEqual(r["metrics"]["fills"], 1)
                        self.assertAlmostEqual(r["ret"], -0.1 * rate)
                        if window == "full" and scenario == "base":
                            self.assertEqual(r["metrics"]["prefix_audit"], "consistent")

    def test_lag_diagnostic_and_required_prefix(self):
        plan = make_plan(("w75", {}))
        report = run(plan)
        strategy = plan["strategies"][0]
        normal = report["summaries"][0]
        self.assertTrue(normal["eligible"])
        rows = deepcopy(report["rows"])
        for r in rows:
            if r["scenario"] == "lag":
                r.update(status="error")
        failed = ev.summarize(rows, strategy)
        self.assertEqual(failed["diagnostic_errors"], 3)
        self.assertEqual(failed["score"], normal["score"])
        required = [r for r in rows if r["scenario"] != "lag"]
        self.assertEqual(ev.summarize(required, strategy, 9, required=6)["score"], normal["score"])
        self.assertFalse(ev.summarize(required[:-1], strategy, 9, required=6)["eligible"])
        trace = ev.native_trace

        def changed(*args, **kwargs):
            equity, fills, turnover = trace(*args, **kwargs)
            if not kwargs.get("warmup", True):
                equity[1] += 1
            return equity, fills, turnover

        with patch.object(ev, "native_trace", changed):
            invalid = run(plan)["summaries"][0]
        self.assertFalse(invalid["eligible"])
        self.assertEqual(invalid["prefix_failures"], 1)

    def test_legacy_job_read_only(self):
        with TemporaryDirectory() as root, closing(hub.open_db(root, "fixture")) as db:
            config = {
                "version": "2.1",
                "runtime": hub.native_hash_cached(),
                "inputVersion": hub.hub_inputs.VERSION,
            }
            summary = {"uid": "native:w75", "score": 99.73}
            data = json.dumps({"summaries": [summary]})
            with db:
                db.execute(
                    "INSERT INTO jobs(id,config,state) VALUES('old',?,'paused')",
                    (json.dumps(config),),
                )
                db.execute(
                    "INSERT INTO tasks VALUES('old',0,'native:w75',1,'hash',?,?)",
                    (data, json.dumps(summary)),
                )

            def call(action):
                return hub.dispatch(
                    root, "fixture", {"action": action, "id": "old", "uid": summary["uid"]}
                )

            self.assertFalse(call("status")["compatible"])
            self.assertEqual(call("detail"), json.loads(data))
            with self.assertRaisesRegex(ValueError, "仅可查看"):
                call("resume")
            config["version"] = "2.2"
            with db:
                db.execute("UPDATE jobs SET config=?", (json.dumps(config),))
            self.assertTrue(call("status")["unifiedRanking"])
            self.assertFalse(call("status")["compatible"])
            with self.assertRaisesRegex(ValueError, "仅可查看"):
                call("resume")
            self.assertEqual(db.execute("SELECT result FROM tasks").fetchone()[0], data)

    @unittest.skipUnless(ev.studio.local_available(), "requires isolated Linux worker")
    def test_cash_dividend_and_split_gap(self):
        # Both place a single 49-unit buy. Studio's unit is the final share.
        code = """import backtrader as bt
class Buy(bt.Strategy):
    def next(self):
        if len(self)==1:
            self.buy(size=49)
"""
        native = {"id": "w50", "params": {"weight": 49, "mode": "bars", "interval": 120}}
        isolated = {"code": code, "entry": "Buy", "modules": {}, "params": {}}
        plan = {"capital": 10000, "stake": 1}
        compare, handle = ev.intraday.compare, ev.studio.handle
        captured = {}

        def record_books(*args, **kwargs):
            books, results = compare(*args, **kwargs)
            captured["book"] = books["w50"]
            return books, results

        def record_worker(*args, **kwargs):
            captured["worker"] = handle(*args, **kwargs)
            return captured["worker"]

        for event in ("plain", "dividend", "split_gap"):
            with self.subTest(event=event), TemporaryDirectory() as root:
                split = event == "split_gap"
                dividend = event == "dividend"
                prices = ",".join(FIELDS) + "\n"
                for i in range(60):
                    day = bar(i).day
                    p = 60 if split and i >= 30 else 100
                    ratio = 2 if split and i == 30 else 1
                    div = int(dividend and i == 30)
                    prices += (
                        f"DEMO,{day},{p},{p},{p},{p},1000,{ratio},{div},{day if div else ''}\n"
                    )
                path = Path(root) / "prices.csv"
                path.write_text(prices)
                _, bars = ev.read_market(path)
                with (
                    patch.object(ev.intraday, "compare", record_books),
                    patch.object(ev.studio, "handle", record_worker),
                ):
                    n, control = ev.native_case(native, plan, bars, (), "base")
                    s, reference = ev.studio_case(isolated, plan, prices, bars, "base")
                self.assertEqual(control, reference)
                book, worker = captured["book"], captured["worker"]
                self.assertEqual(len(book.fills), 1)
                self.assertEqual(len(worker["fills"]), 1)
                self.assertEqual((book.fills[0].units, book.fills[0].fee), (49, 245))
                self.assertEqual(book.shares, 98 if split else 49)
                self.assertEqual(book.cash, 509755 + 4900 * dividend)
                self.assertEqual(book.path[-1].equity, 999755 + 4900 * dividend + 98000 * split)
                _, qty, price, fee = worker["fills"][0][:4]
                self.assertEqual((qty, price), (49, 50 if split else 100))
                self.assertAlmostEqual(fee, 1.225 if split else 2.45)
                # Studio exposes fills and equity, reconstruct residual cash independently.
                residual = 10000 - qty * price - fee
                self.assertAlmostEqual(residual, 7548.775 if split else 5097.55)
                self.assertAlmostEqual(worker["equity"][-1], residual + qty * p)
                hold = 11985.025 if split else 9995.05
                self.assertAlmostEqual(worker["baseline"][-1], hold)
                self.assertAlmostEqual(control["ret"], hold / 10000 - 1)
                self.assertAlmostEqual(
                    n["ret"] - control["ret"], (book.path[-1].equity / 100 - hold) / 10000
                )
                self.assertAlmostEqual(
                    s["ret"] - reference["ret"], (residual + qty * p - hold) / 10000
                )
                if dividend:
                    self.assertAlmostEqual(n["ret"] - s["ret"], 0.0049)
                    self.assertAlmostEqual((n["ret"] - 0.0099) - s["ret"], -0.005)
