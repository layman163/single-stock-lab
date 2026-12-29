"""Reconcile cash flows by leg, including positions still open at the cutoff."""

import csv
import json
import unittest
from decimal import localcontext
from io import StringIO
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from stocklab.cli import main
from stocklab.ledger import combine, replay
from stocklab.market import Bar
from stocklab.research import annual_return, summarize


def bar(n, price=10, *, split=1, dividend=0.0, pay=""):
    return Bar(f"2024-06-{n:02}", price, price, price, price, 1, split, dividend, pay, False, 1, 1)


class CycleTests(unittest.TestCase):
    def test_cross_platform_annualization(self):
        # A 365-day validation window differed across Windows and Linux using float pow.
        with localcontext() as ctx:
            ctx.prec = 6
            self.assertEqual(annual_return(1_000_000, 1_012_792, 365), 0.01280055295861213)
        self.assertIsNone(annual_return(100, 125, 364))
        self.assertEqual(annual_return(100, 100, 365), 0)
        self.assertEqual(annual_return(100, 0, 366), -1)

    def test_all_closed_rounds_win_but_account_loses(self):
        tape = [bar(3), bar(4), bar(5, 12), bar(6, 12), bar(7, 12), bar(10, 3)]
        account = replay(tape, [1, -1, 0, 1, 0, 0], "example", 0, 10_000, 0)
        m = summarize(account)
        self.assertEqual((m["closed_wins"], m["rounds"], m["open_losses"]), (1, 1, 1))
        self.assertEqual((m["closed_pnl_usd"], m["open_pnl_usd"]), (20, -90))
        self.assertEqual(m["terminal_usd"], 30)
        self.assertEqual((m["dd_start"], m["dd_end"]), (tape[4].day, tape[5].day))
        self.assertEqual(m["longest_underwater_sessions"], 1)
        self.assertEqual(m["dd"], -0.75)
        self.assertEqual(account.cycles[0].closed, tape[2].day)
        self.assertEqual(account.cycles[1].closed, "")
        self.assertEqual(account.cycles[1].shares, 10)

    def test_partial_sales_and_ex_date_accrual(self):
        tape = [
            bar(3),
            bar(4),
            bar(5, 5, split=2),
            bar(6, 4, dividend=1.0, pay="2024-06-11"),
            bar(7, 3),
            bar(10, 3),
            bar(11, 3),
        ]
        states = [1, 0.5, -1, 0, 1, 0, 0]
        ac = replay(tape[:3], states, "example", 0, 10_000, 0)
        self.assertEqual(
            (ac.cycles[0].shares, ac.cycles[0].net, ac.cycles[0].exposure), (10, -5000, 5000)
        )
        self.assertEqual(ac.cycles[0].pnl, 0)
        before_pay = replay(tape[:4], states, "example", 0, 10_000, 0)
        self.assertEqual(before_pay.cycles[0].pnl, 0)
        self.assertEqual(before_pay.path[-1].pending_div, 1000)
        ac = replay(tape, states, "example", 0, 10_000, 0)
        self.assertEqual([c.dividend for c in ac.cycles], [1000, 0])
        self.assertEqual([c.pnl for c in ac.cycles], [0, 0])
        self.assertEqual(ac.paid, 1000)
        self.assertEqual(summarize(ac)["closed_wins"], 0)

    def test_two_legs_and_interest_are_separate(self):
        tape = [bar(3), bar(4), bar(5, 9), bar(6, 8)]
        a = replay(tape, [1, 0, 0, 0], "hold", 5, 100_000, 3)
        b = replay(tape, [1, -1, 0, 0], "month", 5, 100_000, 3)
        ac = combine(a, b)
        self.assertGreater(ac.interest, 0)
        m = summarize(ac)
        self.assertEqual((m["open_cycles"], m["closed_losses"]), (1, 1))
        self.assertEqual(
            sum(c.pnl for c in ac.cycles) + ac.interest, ac.path[-1].equity - ac.initial
        )
        self.assertEqual(sum(c.fees for c in ac.cycles), sum(f.fee for f in ac.fills))
        self.assertEqual(set(c.leg for c in ac.cycles), {"hold", "month"})
        self.assertAlmostEqual(
            m["turnover"],
            sum(abs(f.units) * f.price * 100 for f in ac.fills)
            / (sum(x.equity for x in ac.path) / len(tape)),
        )
        ac._combined = (a.cycles[0],)
        with self.assertRaisesRegex(ArithmeticError, "cycles"):
            ac.verify()

    def test_no_position_and_subcent_marks(self):
        tape = [bar(3), bar(4), bar(5, 0.001), bar(6, 1)]
        flat = replay(tape, [0] * 4, "flat", 0, 1000, 0)
        self.assertEqual(flat.cycles, ())
        self.assertIsNone(summarize(flat)["dd_start"])
        self.assertEqual(summarize(flat)["turnover"], 0)
        held = replay(tape, [1] * 4, "held", 0, 1000, 0)
        self.assertEqual(summarize(held)["dd"], -1)
        self.assertIsNone(summarize(held)["sr"])

    def test_exported_cycles_reconcile_for_every_rule(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            out = Path(tmp) / "books"
            main(["demo", "--rules", "all", "--scenario", "cash", "--out", str(out)])
            result = json.loads((out / "summary.json").read_text(encoding="utf8"))
            with (out / "cycles.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            for rule, metrics in result["results"].items():
                cycles = [r for r in rows if r["rule"] == rule]
                self.assertEqual(len(cycles), metrics["open_cycles"] + metrics["rounds"])
                self.assertAlmostEqual(
                    result["initial_usd"]
                    + sum(int(c["pnl"]) for c in cycles) / 100
                    + metrics["interest_usd"],
                    metrics["terminal_usd"],
                )
