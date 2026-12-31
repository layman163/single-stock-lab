"""Offline controls for the two evaluation engines' shared scoring inputs."""

from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
import sys
from threading import Event
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluation as ev
import evaluation_v2 as v2
from stocklab.market import Bar


def bar(i, price=99.9):
    day = date(2024, 1, 1) + timedelta(days=i)
    return Bar(day.isoformat(), price, price, price, price, 1000, 1, 0, "", False, price, 1)


def make_plan(*strategies, version=1):
    public = {"native": [{"id": k, "title": k} for k in ("w75", "market")]}
    request = dict(
        source="demo",
        start="2021-01-04",
        split="2023-01-01",
        end="2024-12-31",
        rolling=False,
        strategies=[dict(engine="native", id=k, params=p) for k, p in strategies],
    )
    plan = ev.validate(request, snapshot=(public, {}))
    if version == 2:
        plan.update(v2=True, weights=v2.WEIGHTS)
    return plan


def run(plan, frozen=None):
    report = ev.compute(plan, Event(), lambda *_: None, frozen=frozen)
    return v2.score(report) if plan.get("v2") else report


class EvaluationQuality(unittest.TestCase):
    def test_index_clock_and_nested_index_match_in_all_scenarios(self):
        for version in (1, 2):
            for schedule in [dict(mode="calendar"), dict(mode="bars", interval=10)]:
                with self.subTest(version=version, schedule=schedule):
                    market = dict(samples=4, **schedule)
                    # One of two votes is a flat stock position, so voting reduces
                    # to the standalone index decision throughout this fixture.
                    combo = dict(
                        name="指数投票",
                        method="any",
                        members=[
                            dict(rule="market", params=market),
                            dict(rule="rsi", params=dict(period=5, buy=0, sell=1)),
                        ],
                    )
                    plan = make_plan(("market", market), ("combo1", combo), version=version)
                    demo = ev.load_data(plan, "DEMO", True)
                    flat = tuple(
                        b._replace(
                            op=100, high=100, low=100, close=100, tr=100, split=1, dividend=0
                        )
                        for b in demo[0]
                    )
                    report = run(plan, {"DEMO": (flat, *demo[1:])})
                    self.assertTrue(all(r["status"] == "ok" for r in report["rows"]))
                    self.assertTrue(all(s["eligible"] for s in report["summaries"]))
                    self.assertEqual(report["methodology"]["coverage"]["min_sessions"], 60)
                    books = {
                        (row["id"], row["window"], row["scenario"]): row["metrics"]
                        for row in report["rows"]
                    }
                    self.assertEqual(len(books), 18)
                    for key, value in books.items():
                        if key[0] == "market":
                            self.assertEqual(value, books["combo1", *key[1:]])

    def test_interior_gap_guard_allows_two_calendar_weeks(self):
        for gap in (0, 10, 14, 15, 670):
            tape = [bar(i) for i in range(30)] + [bar(i + gap) for i in range(30, 60)]
            args = (tape, tape[0].day, tape[-1].day)
            if gap <= 14:
                ev.check_window(*args)
            else:
                with self.assertRaisesRegex(ev.CoverageError, f"{gap} 个自然日"):
                    ev.check_window(*args)

    def test_invalid_coverage_is_not_ranked_or_silently_bridged(self):
        plan = make_plan(("w75", {}))
        bars, *rest = ev.load_data(plan, "DEMO", False)
        gap = [b for b in bars if not b.day.startswith("2023-05")]
        report = run(plan, {"DEMO": (gap, *rest)})
        self.assertFalse(report["summaries"][0]["eligible"])
        for row in report["rows"]:
            if row["window"] == "research":
                self.assertEqual(row["status"], "ok")
            else:
                self.assertIn("样本不足", row["error"])
                self.assertNotIn("excess", row)

    def test_missing_reference_only_invalidates_dependent_rules_in_v1(self):
        plan = make_plan(("market", dict(mode="bars", interval=5)), ("w75", {}))
        bars, ref, *rest = ev.load_data(plan, "DEMO", True)
        missing = bars[100].day
        ref = [b for b in ref if b.day != missing]
        report = run(plan, {"DEMO": (bars, ref, *rest)})
        first, last = report["summaries"]
        self.assertEqual((first["id"], first["eligible"]), ("w75", True))
        self.assertEqual((last["id"], last["eligible"]), ("market", False))
        self.assertIn(missing, report["rows"][0]["error"])

    def test_no_baseline_trade_at_higher_fee_blocks_both_scores(self):
        # One share costs 99.95 after base fees and 100.15 under stress.
        for version in (1, 2):
            plan = make_plan(("w75", dict(mode="bars", interval=1)), version=version)
            bars = [bar(i) for i in range(120)]
            periods = ev.windows(bars[0].day, bars[60].day, bars[-1].day, False)
            plan.update(capital=100, periods=periods)
            report = run(plan, {"DEMO": (bars, (), "", {})})
            for row in report["rows"]:
                if row["scenario"] == "cost":
                    self.assertEqual(row["baseline"]["fills"], 0)
                    self.assertIn("基准", row["error"])
                    self.assertNotIn("excess", row)
                else:
                    self.assertEqual(row["status"], "ok")
                    self.assertGreater(row["metrics"]["fills"], 0)
            summary = report["summaries"][0]
            self.assertEqual(summary["invalid_baselines"], 3)
            self.assertFalse(summary["eligible"])
            self.assertIsNone(summary["cost_delta"])
            self.assertIsNone(summary["score"])

    def test_rolling_and_stress_diagnostics_do_not_change_reliability(self):
        plan = make_plan(("w75", {}), version=2)
        strategy = plan["strategies"][0]
        report = ev.compute(plan, Event(), lambda *_: None)
        rows = report["rows"]
        for row in rows:
            if row["window"] == "research" and row["scenario"] == "base":
                row["metrics"].update(fills=0, rejected=3)
            else:
                if row["window"] == "full" or row["scenario"] != "base":
                    row["metrics"]["rejected"] = 20
        base = ev.summarize(rows, strategy)
        # Two non-overlapping windows. One has fills and the other has three rejections.
        self.assertEqual(base["dimensions"]["reliability"], 47)
        rolling = [deepcopy(r) for r in rows if r["window"] == "full"]
        for r in rolling:
            r["window"] = "roll1"
            r["metrics"].update(fills=0, rejected=500)
        augmented = ev.summarize(rows + rolling, strategy)
        self.assertEqual(base["dimensions"], augmented["dimensions"])
        self.assertEqual(base["score"], augmented["score"])
        report.update(rows=rows + rolling, summaries=[augmented])
        result = v2.score(report)["summaries"][0]
        self.assertEqual(result["dimensions"]["reliability"], 47)
        self.assertEqual(result["rolling_count"], 1)
        self.assertEqual(
            result["reliability_sample"], {"completed": 2, "no_fill": 1, "rejected": 3}
        )
