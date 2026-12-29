"""Offline integration checks for server.run, the daily worker and exported ledgers."""

from datetime import date, timedelta
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
from strategy_params import SCHEMA
from stocklab.demo import generate
from stocklab.market import FIELDS, read_market
from stocklab.research import SCENARIOS, Study, summarize
from stocklab.rules import RULES


def prices(symbol, closes):
    """Small fictional CSV with a confirmed month end between rows 6 and 7."""
    rows = [",".join(FIELDS)]
    for i, px in enumerate(closes):
        day = date(2024, 1, 25) + timedelta(days=i)
        rows.append(f"{symbol},{day},{px},{px},{px},{px},10000,1,0,")
    return "\n".join(rows)


def trades(result, rule):
    return [f for f in result["fills"] if f["rule"] == rule]


class ParameterIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.runs = self.root / "reports"
        self.enterContext(patch.object(server, "RUNS", self.runs))
        self.enterContext(
            patch.object(
                server.marketdata, "load", side_effect=AssertionError("unexpected quote fetch")
            )
        )

    def check_reference(self, demo):
        source = self.root / "fixtures"
        generate(source)
        symbol, bars = read_market(source / "DEMO.csv")
        _, benchmark = read_market(source / "INDEX.csv")
        args = dict(prices=None, rules=["all"])
        if demo:
            # Exercise the same start date as the original demo command.
            start, end, capital, scenario = "2021-12-31", bars[-1].day, 10_000, "base"
        else:
            start, end, capital, scenario = bars[287].day, bars[-97].day, 34_567, "combined"
            args.update(
                prices=(source / "DEMO.csv").read_text(encoding="utf8"),
                benchmark=(source / "INDEX.csv").read_text(encoding="utf8"),
                start=start,
                end=end,
                capital=capital,
                scenario=scenario,
            )
        study = Study(symbol, bars, benchmark, initial_base=capital)
        expected = study.compare(RULES, start=start, end=end, scenario=scenario)
        result = server.run(args)
        meta = result["meta"]
        self.assertIs(meta["demo"], demo)
        self.assertEqual((meta["start"], meta["end"], meta["benchmark"]), (start, end, "INDEX"))
        self.assertEqual(set(meta["strategy_params"]), set(SCHEMA))
        self.assertEqual(set(meta["results"]), set(SCHEMA))
        self.assertTrue(set(RULES).issubset(meta["results"]))
        self.assertEqual(result["dates"], [m.day for m in expected["hold"].path])
        index = {day: i for i, day in enumerate(result["dates"])}
        delay = SCENARIOS[scenario].extra_delay
        for rule, book in expected.items():
            with self.subTest(rule=rule):
                self.assertEqual(meta["results"][rule], summarize(book, capital))
                self.assertEqual(result["curves"][rule], [m.equity / 100 for m in book.path])
                fills = []
                for fill in book.fills:
                    # Study records the previous close in its ledger. The web UI
                    # reports the actual decision date even in delayed scenarios.
                    signal = result["dates"][index[fill.signal] - delay]
                    fills.append(
                        dict(
                            rule=rule,
                            signal=signal,
                            day=fill.day,
                            units=fill.units,
                            price=fill.price,
                            fee=fill.fee / 100,
                            net=fill.net / 100,
                            leg=fill.leg,
                        )
                    )
                self.assertEqual(trades(result, rule), fills)

    def test_all_default_demo_rules_match_study(self):
        self.check_reference(demo=True)

    def test_all_default_csv_rules_match_study_with_costs_delay_and_dividend_cut(self):
        self.check_reference(demo=False)

    def test_independent_clocks_position_budgets_and_report(self):
        custom = {
            "hold": dict(allocation=40),
            "stage": dict(mode="bars", interval=3, steps=4),
            "core": dict(mode="bars", interval=2, core_weight=30, samples=2),
            "w50": dict(mode="calendar", weight=20),
            "w75": dict(mode="bars", interval=6, weight=55),
            "market": dict(mode="bars", interval=2, samples=3),
        }
        result = server.run(
            dict(
                prices=prices("STOCK", [99] * 12),
                benchmark=prices("INDEX", range(100, 112)),
                rules=list(custom),
                strategy_params=custom,
            )
        )
        dates = result["dates"]
        meta = result["meta"]
        self.assertEqual(meta["strategy_params"], custom)
        self.assertEqual((meta["strategy_mode"], meta["rebalance_bars"]), ("mixed", None))
        report = self.runs / result["id"] / "summary.json"
        self.assertEqual(json.loads(report.read_text(encoding="utf8")), meta)

        def executions(rule):
            return [
                (dates.index(f["signal"]), dates.index(f["day"]), f["units"])
                for f in trades(result, rule)
            ]

        self.assertEqual(executions("hold"), [(0, 1, 40)])
        # A flat stock never triggers core's trend leg. Its passive leg
        # must use its own 30% budget, independently of the standalone hold.
        self.assertEqual(executions("core"), [(0, 1, 30)])
        self.assertEqual(trades(result, "core")[0]["leg"], "hold")
        self.assertEqual(executions("stage"), [(i, i + 1, 25) for i in (0, 3, 6, 9)])
        self.assertEqual(executions("w50"), [(6, 7, 20)])
        self.assertEqual(executions("w75"), [(0, 1, 56)])
        # The benchmark rises while the stock is flat, so only the benchmark
        # can trigger the entry after three observations spaced two bars apart.
        self.assertEqual(executions("market"), [(4, 5, 100)])

    def test_changes_to_one_rule_do_not_leak_to_linked_or_unrelated_rules(self):
        rules = ["hold", "core", "month", "stage", "vol", "trendvol", "ma200", "rsi"]
        original = server.run(dict(rules=rules))
        edits = {
            "hold": dict(allocation=35),
            "month": dict(mode="bars", interval=8, samples=4),
            "vol": dict(vol_window=12, cap=35),
            "ma200": dict(period=12),
        }
        changed = server.run(dict(rules=rules, strategy_params=edits))
        for rule in rules:
            with self.subTest(rule=rule):
                check = self.assertNotEqual if rule in edits else self.assertEqual
                check(trades(original, rule), trades(changed, rule))
                check(original["curves"][rule], changed["curves"][rule])
                check(original["meta"]["results"][rule], changed["meta"]["results"][rule])
        # Replaying the exported settings must be deterministic.
        repeated = server.run(dict(rules=rules, strategy_params=changed["meta"]["strategy_params"]))
        self.assertEqual(changed["curves"], repeated["curves"])
        self.assertEqual(changed["fills"], repeated["fills"])

    def test_csv_benchmark_required_distinct_and_aligned(self):
        args = dict(prices=prices("STOCK", [99] * 12), rules=["market"])
        for mode in ("bars", "calendar"):
            args["strategy_params"] = {"market": dict(mode=mode)}
            for benchmark, detail in (
                (None, "单独的基准 CSV"),
                (args["prices"], "不同的基准"),
                (prices("INDEX", range(11, 22)), "缺少交易日"),
            ):
                with self.subTest(mode=mode, detail=detail):
                    with self.assertRaisesRegex(server.Invalid, detail):
                        server.run(dict(args, benchmark=benchmark))
        self.assertEqual(list(self.runs.iterdir()), [])

    def test_invalid_parameters_rejected_before_market_access_or_output(self):
        for rule, edits in (
            ("hold", {"allocation": 0}),
            ("stage", {"steps": 61}),
            ("core", {"core_weight": 100}),
            ("ma200", {"period": True}),
            ("cross", {"fast": 60}),
            ("w50", {"mode": "bars", "interval": 0}),
            ("rsi", {"buy": 51}),
            ("band", {"multiplier": 1.23}),
        ):
            with self.subTest(rule=rule), self.assertRaisesRegex(server.Invalid, rule):
                server.run(dict(ticker="DEMO", rules=[rule], strategy_params={rule: edits}))
        self.assertFalse(self.runs.exists())


if __name__ == "__main__":
    unittest.main()
