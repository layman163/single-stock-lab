"""Daily order contract tests with hand-computed prices and fill dates."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import oss_catalog
from pine_stateful import parse
from verify_causal_ports import market, run, studio


class BoundaryTests(unittest.TestCase):
    def test_reject_unsupported_orders_and_time(self):
        for line in (
            "x = timestamp(2015,1,1,9,30)",
            'x = time("15")',
            "x = close[-1]",
            "x = request.security(close)",
            'strategy.exit("A",stop=low)',
            'if strategy.position_size > 0\n    strategy.exit(id="x",stop=low,limit=high)',
            "a = 0\na := a[1]\na := 0",
        ):
            source = (
                '//@version=5\nstrategy("x")\nif close>open\n    strategy.entry("A",strategy.long)\n'
                + line
                + '\nif close<open\n    strategy.close("A")'
            )
            with self.subTest(line=line), self.assertRaises((SyntaxError, ValueError)):
                parse(source)


@unittest.skipUnless(studio.local_available(), "Requires isolated Studio")
class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["entry"]: r for r in oss_catalog.load()["entries"]}

    def test_oco_after_fill_gaps_and_both_touched(self):
        # Signal day TR 5 after fourteen ranges of 2 gives 2.2 at the fill.
        # The fill day's high/low crosses BOTH levels before protection exists.
        for bar, expected, kind in [
            ((96, 100, 95, 96), 98.2, "Limit"),
            ((100, 101, 95, 96), 100, "Limit"),
            ((100, 101, 90, 96), 100, "Limit"),
            ((90, 101, 89, 96), 90, "Stop"),
            ((96, 97, 90, 96), 91.6, "Stop"),
            ((90, 97, 89, 96), 90, "Stop"),
            ((96, 100, 90, 96), 91.6, "Stop"),
        ]:
            with self.subTest(bar=bar):
                data = market("cycle", 64)
                lines = data["prices"].splitlines()
                bars = (
                    [(100, 101, 99, 100)] * 20
                    + [(100, 100, 95, 96), (96, 110, 80, 96), bar]
                    + [(96, 110, 80, 96)] * 41
                )
                for i, b in enumerate(bars, 1):
                    lines[i] = ",".join(
                        [*lines[i].split(",")[:2], *map(str, b), "10000", "1", "0", ""]
                    )
                data["prices"] = "\n".join(lines)
                result = run(self.rows["Pine_FMZ_DipBracket"], data)
                self.assertEqual(
                    [(f[0], f[1], f[2], f[4]) for f in result["fills"]],
                    [(21, 1, 96, "Market"), (22, -1, expected, kind)],
                )
                self.assertEqual(result["cancelled"], 1)

    def test_layer_cap_and_flatten(self):
        fills = run(self.rows["Pine_FMZ_StochLayers"], market("cycle", 768))["fills"]
        held = 0
        self.assertIn(-3, [f[1] for f in fills])
        for f in fills:
            self.assertIn(f[1], (1, -held))
            held += f[1]
            self.assertTrue(0 <= held <= 3)

    def test_date_and_quantity(self):
        row = self.rows["Pine_FMZ_TimedFast"]
        data = market("cycle", 257)
        fills = run(row, data)["fills"]
        self.assertTrue(fills)
        self.assertEqual({abs(f[1]) for f in fills}, {10})
        data["prices"] = data["prices"].replace("2018-", "2007-")
        self.assertFalse(run(row, data)["fills"])

    def test_no_backdated_pivot(self):
        data = market("shock", 513)
        prices = [
            list(map(float, line.split(",")[2:6])) for line in data["prices"].splitlines()[1:]
        ]
        low = high = None
        held = 0
        expected = []
        for i, (_, _, _, price) in enumerate(prices[:-1]):
            oldlow, oldhigh = low, high
            if i >= 55:
                center = prices[i - 5][3]
                window = [x[3] for x in prices[i - 55 : i + 1]]
                if center == max(window):
                    high = prices[i - 5][1]
                if center == min(window):
                    low = prices[i - 5][2]
            target = held
            if oldlow is not None and prices[i - 1][3] <= oldlow and price > low:
                target = 1
            if oldhigh is not None and prices[i - 1][3] >= oldhigh and price < high:
                target = -1
            if target != held:
                expected.append((i + 1, target - held))
                held = target
        self.assertTrue(expected)
        fills = run(self.rows["Pine_FMZ_QuickPivot"], data)["fills"]
        self.assertEqual([(f[0], f[1]) for f in fills], expected)

    def test_recursive_channel_against_direct_recurrence(self):
        data = market("cycle", 513)
        prices = [float(line.split(",")[5]) for line in data["prices"].splitlines()[1:]]
        upper = lower = prices[0]
        down = up = ema = None
        held = 0
        expected = []
        for i in range(1, len(prices) - 1):
            p = prices[i]
            width = (upper - lower) / 100
            new_hi = max(upper, p) - width
            new_lo = min(lower, p) + width
            if lower < prices[i - 1] and new_lo > p:
                up = i
            if upper < prices[i - 1] and new_hi > p:
                down = i
            upper, lower = new_hi, new_lo
            if i == 19:
                ema = sum(prices[:20]) / 20
            elif i > 19:
                ema += (p - ema) * 2 / 21
            if None in (ema, up, down):
                continue
            target = held
            if down >= up and p < ema:
                target = 1
            if down < up and p > ema:
                target = -1
            if target != held:
                expected.append((i + 1, target - held))
                held = target
        self.assertGreater(len(expected), 5)
        fills = run(self.rows["Pine_FMZ_GChannel"], data)["fills"]
        self.assertEqual([(f[0], f[1]) for f in fills], expected)
