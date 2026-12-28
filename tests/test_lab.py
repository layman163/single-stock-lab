"""Offline regression tests using only synthetic prices. Run via unittest discover."""

import contextlib
import csv
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from stocklab.cli import main
from stocklab.demo import generate
from stocklab.ledger import Ledger, afford, quote, replay
from stocklab.market import Bar, FIELDS, read_market, windows
from stocklab.research import SCENARIOS, Study, summarize
from stocklab.rules import RULES, custom_signals, signals


def bar(day, price=10, *, op=None, split=1, dividend=0, pay="", lag=1):
    op = op or price
    return Bar(
        day, op, max(op, price), min(op, price), price, 100, split, dividend, pay, False, price, lag
    )


class LedgerTests(unittest.TestCase):
    def test_fee_rounds_half_cent_up(self):
        self.assertEqual(quote(1, 10, 5), (1000, 1))
        self.assertEqual(afford(1000, 10, 5), 0)
        self.assertEqual(afford(1001, 10, 5), 1)

    def test_no_same_close_and_no_upsizing_on_gap(self):
        rows = [bar("2024-06-03"), bar("2024-06-04", 20, op=8), bar("2024-06-05", 14)]
        ledger = replay(rows, [1, -1, 1], "test", 0, 10_000, 0)
        self.assertEqual(
            [(f.signal, f.day, f.units, f.price) for f in ledger.fills],
            [("2024-06-03", "2024-06-04", 10, 8), ("2024-06-04", "2024-06-05", -10, 14)],
        )
        self.assertEqual(ledger.path[-1].locked, 14_000)
        self.assertEqual(ledger.path[-1].cash, 2_000)
        self.assertEqual(ledger.path[-1].equity, 16_000)
        self.assertIsNone(summarize(ledger)["cagr"])

    def test_gap_up_cannot_create_debt(self):
        tape = [bar("2024-06-03"), bar("2024-06-04", 20)]
        ledger = replay(tape, [1, 0], "test", 0, 10_000, 0)
        self.assertEqual((ledger.cash, ledger.shares), (0, 5))

    def test_split_and_paid_later(self):
        tape = [
            bar("2024-06-03"),
            bar("2024-06-04"),
            bar("2024-06-05", 5, split=2),
            bar("2024-06-06", 4, dividend=1, pay="2024-06-08"),
            bar("2024-06-07", 4),
            bar("2024-06-10", 4),
        ]
        result = replay(tape, [1, 0, 0, -1, 0, 0], "test", 0, 10_000, 0)
        self.assertEqual(result.path[2].shares, 20)
        self.assertEqual(result.path[4].pending_div, 2000)
        self.assertEqual(result.path[5].cash, 10_000)
        self.assertEqual({m.equity for m in result.path}, {10_000})
        self.assertEqual(result.paid, result.earned)

    def test_zero_maintains_and_float_one_rebalances(self):
        tape = [bar(f"2024-06-0{i}") for i in range(3, 8)]
        result = replay(tape, [0.5, 1, 0, 1.0, 0], "test", 0, 10_000, 0)
        self.assertEqual([m.shares for m in result.path], [0, 5, 5, 5, 10])

    def test_future_sell_proceeds_are_unavailable_at_signal_time(self):
        tape = [bar(f"2024-06-0{i}") for i in range(3, 8)]
        result = replay(tape, [1, -1, 1, 1, 1], "test", 0, 10_000, 0)
        self.assertEqual([f.day for f in result.fills], ["2024-06-04", "2024-06-05", "2024-06-07"])

    def test_bad_fee_is_detected(self):
        account = Ledger(10_000, "2024-06-03", "example", 5)
        with self.assertRaises(ArithmeticError):
            account.trade(1, bar("2024-06-04"), 1, 10, 0)


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.samples = Path(tmp.name) / "demo"
        generate(cls.samples)
        cls.symbol, cls.bars = read_market(cls.samples / "DEMO.csv")
        cls.benchmark = read_market(cls.samples / "INDEX.csv")[1]
        cls.study = Study(cls.symbol, cls.bars, cls.benchmark)
        cls.start = "2021-12-31"

    def test_demo_snapshot_and_independent_capital(self):
        books = self.study.compare(RULES, start=self.start)
        self.assertEqual(len(books), 18)
        self.assertEqual({b.initial for b in books.values()}, {1_000_000})
        self.assertEqual(summarize(books["hold"])["terminal_base"], 10970.65)
        self.assertEqual(summarize(books["ma200"])["terminal_base"], 8781.85)
        self.assertEqual(summarize(books["ma200"])["orders"], 18)
        self.assertEqual(len(books["stage"].fills), 12)
        self.assertGreaterEqual(
            books["stage"].initial + sum(f.net for f in books["stage"].fills), 0
        )
        self.assertTrue(all(b.path[0].shares == 0 for b in books.values()))

    def test_fixed_exchange_rate_only_affects_report_currency(self):
        other = Study(self.symbol, self.bars, initial_base=20_000, fx=2)
        a = self.study.compare(["hold"])["hold"]
        b = other.compare(["hold"])["hold"]
        self.assertEqual(a.path, b.path)
        self.assertAlmostEqual(
            summarize(a)["terminal_base"] * 2, summarize(b, other.initial_base)["terminal_base"]
        )

    def test_scenarios_are_independent(self):
        results = {
            s: self.study.compare(["hold"], start=self.start, scenario=s)["hold"] for s in SCENARIOS
        }
        self.assertLess(results["base"].fills[0].fee, results["cost"].fills[0].fee)
        self.assertLess(results["base"].fills[0].day, results["lag"].fills[0].day)
        self.assertGreater(results["base"].earned, results["div"].earned)
        self.assertGreater(results["cash"].interest, 0)
        self.assertEqual(results["base"].interest, 0)

    def test_month_end_and_rolling(self):
        self.assertFalse(self.bars[-1].month_end)
        pairs = list(windows(self.bars, 12, self.start))
        self.assertEqual(len(pairs), 24)
        self.assertEqual(pairs[0], ("2021-12-31", "2022-12-30"))
        self.assertEqual(pairs[-1], ("2023-11-30", "2024-11-29"))

    def test_rules_use_prefixes(self):
        for rule in set(RULES) - {"market", "core"}:
            with self.subTest(rule=rule):
                self.assertEqual(signals(self.bars, rule)[:408], signals(self.bars[:408], rule))

    def test_market_needs_aligned_benchmark(self):
        with self.assertRaisesRegex(ValueError, "missing a session"):
            Study(self.symbol, self.bars, self.benchmark[1:]).compare(["market"])
        with self.assertRaisesRegex(ValueError, "separate benchmark"):
            Study(self.symbol, self.bars).compare(["market"])

    def test_invalid_custom_signals(self):
        for value in (False, True, 0.0, 2, -0.1, float("nan"), None):

            class Bad:
                def on_close(self, bar):
                    return value

            with self.subTest(value=value), self.assertRaises(ValueError):
                custom_signals(Bad, self.bars)

    def test_csv_rejects_broken_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "one.csv"
            first = ["DEMO", "2022-01-03", 10, 10, 10, 10, 100, 1, 0, ""]
            for col, value in [
                (0, "OTHER"),
                (1, "2022-01-03"),
                (2, 50),
                (3, "nan"),
                (7, 0),
                (8, 3),
                (9, "2022-01-02"),
            ]:
                row = first.copy()
                row[1] = "2022-01-04"
                row[col] = value
                with path.open("w", newline="") as f:
                    csv.writer(f).writerows([FIELDS, first, row])
                with self.subTest(col=col), self.assertRaises(ValueError):
                    read_market(path)

    def test_csv_adjusts_signal_prices_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            with path.open("w", newline="") as f:
                csv.writer(f).writerows(
                    [
                        FIELDS,
                        ["TEST", "2024-06-03", 10, 10, 10, 10, 1, 1, 0, ""],
                        ["TEST", "2024-06-04", 5, 5, 5, 5, 1, 2, 0, ""],
                        ["TEST", "2024-06-05", 4, 4, 4, 4, 1, 1, 1, "2024-06-06"],
                    ]
                )
            self.assertEqual([b.tr for b in read_market(path)[1]], [100, 100, 100])

    def test_cli_output_and_non_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(StringIO()) as log:
            path = Path(tmp) / "new"
            args = [
                "demo",
                "--rules",
                "ma200",
                "--custom",
                str(Path(__file__).resolve().parents[1] / "examples/ma200.py"),
                "--out",
                str(path),
                "--json",
                "--rolling",
                "12",
            ]
            self.assertEqual(main(args), 0)
            report = json.loads(log.getvalue())
            self.assertEqual(report["results"]["ma200"], report["results"]["custom"])
            self.assertEqual(report["windows_per_rule"], 24)
            self.assertEqual(json.loads((path / "summary.json").read_text(encoding="utf8")), report)
            with (path / "rolling.csv").open(encoding="utf-8-sig") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 72)
            self.assertTrue((path / "signal.py.txt").is_file())
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(args)
            self.assertEqual(json.loads((path / "summary.json").read_text(encoding="utf8")), report)


if __name__ == "__main__":
    unittest.main()
