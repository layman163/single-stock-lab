"""Deterministic, offline checks for stocklab's intraday accounting adapter."""

import csv
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import intraday as engine
from stocklab.market import Bar, FIELDS
from stocklab.research import SCENARIOS


FRI = "2024-05-31"
MON = "2024-06-03"
TUE = "2024-06-04"
BASE = SCENARIOS["base"]


def day(d, price=100, **extra):
    return Bar(d, price, price, price, price, 1000, 1, 0, "", False, price, 1)._replace(**extra)


def row(d, clock, opening, closing=None):
    op = Decimal(str(opening))
    close = op if closing is None else Decimal(str(closing))
    return (d + " " + clock, op, max(op, close), min(op, close), close, 1000)


def run_rules(raw, daily, names, offset=0, config=BASE):
    labels = [r[0] for r in raw[offset:]]
    bars = engine.make_bars(raw, daily, {})
    return engine.compare(bars, offset, daily, (), names, 10000, config, labels)


class IntradayTests(unittest.TestCase):
    def test_next_open_only_prior_close_caps_quantity(self):
        raw = [row(FRI, "09:30", 95, 100), row(FRI, "09:35", 80, 81), row(FRI, "09:40", 85, 91)]
        books, results = run_rules(raw, [day(FRI)], ["hold"])
        (fill,) = books["hold"].fills
        # At most 99 shares including fees at the $100 signal close, even after a gap down.
        self.assertEqual((fill.signal, fill.day), (raw[0][0], raw[1][0]))
        self.assertEqual((fill.price, fill.units, fill.fee), (80, 99, 396))
        self.assertEqual(results["hold"]["terminal_base"], 11085.04)
        self.assertIsNone(results["hold"]["cagr"])
        self.assertEqual([m.day for m in books["hold"].path], [r[0] for r in raw])

    def test_settlement_is_next_session_not_next_bar(self):
        # Spend all $100.05. The $99.95 sale cannot fund a Friday re-entry.
        tape = [
            day(FRI),
            day(FRI),
            day(FRI),
            day(FRI, 80),
            day(FRI, 80),
            day(MON, 80),
            day(MON, 80),
        ]
        ledger = engine.replay(tape, [1, -1, 1, 1, 1, 1, 0], "check", 10005, BASE)
        self.assertEqual([(f.day, f.units) for f in ledger.fills], [(1, 1), (2, -1), (6, 1)])
        self.assertEqual([(m.cash, m.locked) for m in ledger.path[2:5]], [(0, 9995)] * 3)
        # Funds settle at Monday's open, after the prior close's sizing decision.
        self.assertEqual((ledger.path[5].cash, ledger.path[5].locked), (9995, 0))
        self.assertEqual((ledger.path[6].shares, ledger.path[6].cash), (1, 1991))

    def test_two_sales_same_session_settle_together(self):
        tape = [day(FRI)] * 5 + [day(MON)] * 2
        book = engine.replay(tape, [1, 0.5, -1, 0, 0, 0, 0], "check", 40020, BASE)
        self.assertEqual([f.units for f in book.fills], [4, -2, -2])
        self.assertEqual(book.path[4].locked, 39980)
        self.assertEqual((book.path[5].cash, book.path[5].locked), (39980, 0))

    def test_split_dividend_and_payment_only_once(self):
        daily = [day(FRI), day(MON, 49, split=2, dividend=1, pay=TUE), day(TUE, 49)]
        raw = [
            row(d, t, p)
            for d, p in [(FRI, 100), (MON, 49), (TUE, 49)]
            for t in ("09:30", "09:35", "09:40")
        ]
        bars = engine.make_bars(raw, daily, {})
        self.assertEqual(
            [
                (i, b.split, b.dividend, b.pay)
                for i, b in enumerate(bars)
                if b.split != 1 or b.dividend
            ],
            [(3, 2, 1, TUE)],
        )
        self.assertTrue(all(b.tr == 100 for b in bars))
        ledger = engine.replay(bars, [1] * len(bars), "hold", 10005, BASE)
        self.assertEqual([m.shares for m in ledger.path], [0, 1, 1] + [2] * 6)
        self.assertEqual([m.pending_div for m in ledger.path], [0] * 3 + [200] * 3 + [0] * 3)
        self.assertEqual([m.cash for m in ledger.path[3:]], [0, 0, 0, 200, 200, 200])
        self.assertEqual((ledger.earned, ledger.paid), (200, 200))

    def test_combined_delay_cost_dividend_cut_and_true_signal_time(self):
        raw = [
            row(FRI, "09:30", 100),
            row(FRI, "09:35", 100),
            row(FRI, "09:40", 90),
            row(MON, "09:30", 89),
            row(MON, "09:35", 89),
        ]
        daily = [day(FRI, 90), day(MON, 89, dividend=1, pay=MON)]
        books, metrics = run_rules(raw, daily, ["hold"], config=SCENARIOS["combined"])
        (fill,) = books["hold"].fills
        self.assertEqual((fill.signal, fill.day, fill.price), (raw[0][0], raw[2][0], 90))
        self.assertEqual((fill.units, fill.fee), (99, 2228))
        self.assertEqual(metrics["hold"]["dividend_usd"], 69.30)
        self.assertEqual(books["hold"].paid, 6930)

    def test_overnight_interest_uses_calendar_days_once(self):
        tape = [day(FRI)] * 4 + [day(MON)] * 5
        book = engine.replay(tape, [0] * len(tape), "check", 1000000, SCENARIOS["cash"])
        self.assertEqual([mark.cash for mark in book.path], [1000000] * 4 + [1000243] * 5)
        self.assertEqual(book.interest, 243)

    def test_monthly_target_at_final_month_end_bar(self):
        raw = [
            row(FRI, "15:50", 90),
            row(FRI, "15:55", 100),
            row(MON, "09:30", 80),
            row(MON, "09:35", 82),
            row(TUE, "09:30", 83),
        ]
        daily = [day(FRI, month_end=True), day(MON, 82), day(TUE, 83)]
        bars = engine.make_bars(raw, daily, {})
        self.assertEqual([b.month_end for b in bars], [False, True, False, False, False])
        books, _ = run_rules(raw, daily, ["w75"])
        (fill,) = books["w75"].fills
        self.assertEqual(
            (fill.signal, fill.day, fill.price, fill.units), (raw[1][0], raw[2][0], 80, 75)
        )

    def test_technical_signals_count_bars_and_respect_warmup_boundary(self):
        first = datetime.fromisoformat(FRI + " 09:30")
        raw = [
            row(FRI, (first + timedelta(minutes=i)).strftime("%H:%M"), 100 + i) for i in range(202)
        ]
        daily = [day(FRI, 301)]
        books, _ = run_rules(raw, daily, ["ma200", "cross"])
        for name, lookback in [("ma200", 200), ("cross", 60)]:
            (fill,) = books[name].fills
            self.assertEqual((fill.signal, fill.day), (raw[lookback - 1][0], raw[lookback][0]))
        books, _ = run_rules(raw, daily, ["ma200"], offset=200)
        (fill,) = books["ma200"].fills
        self.assertEqual((fill.signal, fill.day), (raw[200][0], raw[201][0]))
        self.assertEqual(books["ma200"].path[0].shares, 0)
        self.assertEqual(len(books["ma200"].path), 2)

    def test_drawdown_includes_midday_drop_even_if_close_recovers(self):
        raw = [row(FRI, "09:30", 100), row(FRI, "09:35", 100, 50), row(FRI, "09:40", 50, 100)]
        _, metrics = run_rules(raw, [day(FRI)], ["hold"])
        self.assertEqual(metrics["hold"]["min_base"], 5045.05)
        self.assertAlmostEqual(metrics["hold"]["dd"], 5045.05 / 10000 - 1)
        self.assertEqual(metrics["hold"]["dd_start"], raw[0][0])
        self.assertEqual(metrics["hold"]["dd_end"], raw[1][0])

    def test_cycle_timestamps_and_open_leg_profit_reconcile_with_summary(self):
        raw = [
            row(FRI, t, v)
            for t, v in zip(
                ["09:30", "09:35", "09:40", "09:45", "09:50"],
                [100, 101, 102, 99, 100],
                strict=True,
            )
        ]
        bars = engine.make_bars(raw, [day(FRI)], {})
        labels = [r[0] for r in raw]
        params = {"core": dict(mode="bars", interval=1, samples=2, core_weight=50)}
        books, results = engine.compare(
            bars,
            0,
            (),
            (),
            ["core"],
            10000,
            BASE,
            labels,
            params=params,
            slots=78,
        )
        book, stats = books["core"], results["core"]
        passive, closed = book.cycles
        self.assertEqual((passive.opened, passive.closed), (labels[1], ""))
        self.assertEqual((closed.opened, closed.closed), (labels[2], labels[4]))
        self.assertEqual(stats["open_pnl_usd"], passive.pnl / 100)
        self.assertEqual(stats["closed_pnl_usd"], closed.pnl / 100)
        self.assertEqual((stats["open_cycles"], stats["rounds"]), (1, 1))
        book.verify()

    def test_single_session_context_uses_strict_market_reader(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            with path.open("w", newline="", encoding="utf-8") as stream:
                csv.writer(stream).writerows(
                    [
                        FIELDS,
                        ["TEST", FRI, 100, 100, 100, 100, 1000, 1, 0, ""],
                    ]
                )
            (bar,) = engine._daily_context(path, FRI, FRI)
            self.assertEqual((bar.day, bar.tr), (FRI, 100))
            with self.assertRaises(ValueError):
                engine._daily_context(path, MON, MON)

    def test_run_exports_warmup_and_uses_final_intraday_close(self):
        raw = [
            row(FRI, "15:55", 100),
            row(MON, "09:30", 101),
            row(MON, "09:35", 102),
            row(MON, "09:40", 103, 104.11),
        ]
        quote = {"currency": "USD", "symbol": "TEST", "provider": "Alpaca SIP", "notes": []}
        request = dict(timeframe="5Min", start=MON, end=MON, rules=["hold", "ma200"])
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            out = folder / "report"
            with (folder / "prices.csv").open("w", newline="", encoding="utf-8") as stream:
                csv.writer(stream).writerows(
                    [
                        FIELDS,
                        ["TEST", FRI, 100, 100, 100, 100, 1000, 1, 0, ""],
                        ["TEST", MON, 101, 105, 100, 104.16, 1000, 1, 0, ""],
                    ]
                )
            with patch.object(
                engine.minute_store, "load", return_value=(raw, "Alpaca SIP", "", "offline", True)
            ):
                meta = engine.run(request, quote, [FRI, MON], folder, out)
            self.assertEqual(
                (meta["bar_count"], meta["session_count"], meta["warmup_bars"]), (3, 1, 1)
            )
            self.assertEqual((meta["first_bar"], meta["last_bar"]), (raw[1][0], raw[3][0]))
            self.assertEqual(meta["quote"]["close"], 104.11)
            self.assertEqual(meta["results"]["ma200"]["orders"], 0)
            with (out / "bars.csv").open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([r["warmup"] for r in rows], ["1", "0", "0", "0"])
            with (out / "fills.csv").open(encoding="utf-8-sig", newline="") as stream:
                (fill,) = csv.DictReader(stream)
            self.assertEqual((fill["signal"], fill["day"]), (raw[1][0], raw[2][0]))
            with (out / "cycles.csv").open(encoding="utf-8-sig", newline="") as stream:
                (cycle,) = csv.DictReader(stream)
            self.assertEqual((cycle["opened"], cycle["closed"]), (raw[2][0], ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
