"""Test fixed adverse ticks, next-open fills and independent daily balances."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pine_persistent import history_lines, persistent
from sidechair_research import compile_study, reconcile
from verify_causal_ports import market, run, studio

SOURCE = """//@version=6
strategy("Cost",initial_capital=100000,default_qty_type=strategy.percent_of_equity,default_qty_value=95,commission_type=strategy.commission.percent,commission_value=0.05,slippage=2)
if bar_index == 2
    strategy.entry("L",strategy.long)
if bar_index == 5
    strategy.close("L")
"""


class HistoryTests(unittest.TestCase):
    def test_only_independent_sums(self):
        body = [
            "x = 0.0",
            "y = 0.0",
            "for i = 0 to n - 1",
            "    x := x + amount[i]",
            "    y := y + volume[i]",
        ]
        self.assertEqual(history_lines(body), ["x = math.sum(amount,n)", "y = math.sum(volume,n)"])
        for bad in [
            body + ["    strategy.close('L')"],
            body[:-1] + ["    y := y + x[i]"],
            ["x = 1.0", *body[1:]],
        ]:
            with self.assertRaises(ValueError):
                history_lines(bad)

    def test_cost_boundaries(self):
        for t in [None, 0, -1, float("inf"), float("nan")]:
            with self.assertRaises(ValueError):
                compile_study(SOURCE, t)
        for replacement in [
            "slippage=1.5",
            "slippage=0",
            "slippage=1,process_orders_on_close=true",
            "slippage=1,calc_on_every_tick=true",
        ]:
            with self.assertRaises(ValueError):
                compile_study(SOURCE.replace("slippage=2", replacement), 0.01)
        for bad in [
            SOURCE.replace("strategy.long", "strategy.short"),
            SOURCE + 'strategy.exit("e",stop=99)',
            SOURCE.replace("bar_index", "hour"),
            SOURCE.replace("commission.percent", "commission.cash_per_order"),
        ]:
            with self.assertRaises(ValueError):
                compile_study(bad, 0.01)

    def test_occurrence(self):
        source = SOURCE.replace("bar_index == 2", "ta.valuewhen(close>open,low,1) > close")
        orders, *_ = persistent(source.replace(source.splitlines()[1], 'strategy("x")'))
        self.assertIn("('lag', ('valuewhen',", repr(orders))
        with self.assertRaises(ValueError):
            persistent(
                source.replace(source.splitlines()[1], 'strategy("x")').replace("low,1", "low,-1")
            )

    @unittest.skipUnless(studio.local_available(), "isolated worker required")
    def test_adverse_price_outside_range_and_control(self):
        data = market("cycle", 96)
        rows = data["prices"].splitlines()
        data["prices"] = "\n".join(
            [
                rows[0],
                *[
                    ",".join(
                        l.split(",")[:2]
                        + ["100", "100.001", "99.999", "100", "50000", "1", "0", ""]
                    )
                    for l in rows[1:]
                ],
            ]
        )
        for ticks in [1, 2, 10]:
            cost, _, code = compile_study(SOURCE.replace("slippage=2", f"slippage={ticks}"), 0.025)
            result = run({"entry": "PineAdapter", "code": code}, data)
            reconcile(cost, result, [(100, 100)] * 96)
            self.assertEqual(
                [f[:3] for f in result["fills"]],
                [[3, 950, 100 + ticks * 0.025], [6, -950, 100 - ticks * 0.025]],
            )
            result["fills"][0][2] = 100
            with self.assertRaisesRegex(ValueError, "Tick price"):
                reconcile(cost, result, [(100, 100)] * 96)
        control = """import backtrader as bt
class Control(bt.Strategy):
    def next(self):
        if len(self)==3:
            self.buy(size=1)
        if len(self)==6:
            self.sell(size=1)
"""
        result = run({"entry": "Control", "code": control}, data)
        self.assertEqual([f[2] for f in result["fills"]], [100, 100])
