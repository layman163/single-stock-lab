"""Round six compiler boundaries and direct, independent signal and OCO replays."""

import sys
import unittest
from itertools import pairwise
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import oss_catalog
from import_pine_archive import extract
from pine_functions import functions
from verify_causal_ports import market, run, studio

BASE = """//@version=5
strategy("test")
{}
if x>0
    strategy.entry("A",strategy.long)
if x<0
    strategy.close("A")"""


class ClosedGraph(unittest.TestCase):
    def test_local_bindings(self):
        source = """smooth(src,n) =>
    first = ta.ema(src,n)
    ta.ema(first,n)
x=smooth(close,3)-smooth(open,7)"""
        self.assertEqual(
            functions(BASE.format(source)),
            functions(BASE.format("x=ema(ema(close,3),3)-ema(ema(open,7),7)")),
        )

    def test_tuple_order(self):
        a = functions(BASE.format("[first,_,last]=ta.bb(close,20,2)\nx=first-last"))
        b = functions(BASE.format("x=sma(close,20)-(sma(close,20)-2*stdev(close,20))"))
        self.assertEqual(a, b)

    def test_reject_hidden_effects(self):
        for fragment in [
            "f(y)=>f(y)\nx=f(close)",
            "f(y)=>y[-1]\nx=f(close)",
            "f(y)=>request.security(y)\nx=f(close)",
            'f(y)=>strategy.close("A")\nx=f(close)',
            "f(y)=>\n    y:=y+1\n    y\nx=f(close)",
            "f(y)=>\n    z=y\n    z\nx=f(close)+z",
            "x=__import__('os')",
            "[x,y]=ta.macd(close,12,26,9)",
            "x=hma(close,7)",
            "x=_plus(2)",
            'x=close\nstrategy.exit("exit",stop=low,limit=high)',
        ]:
            with self.subTest(fragment=fragment), self.assertRaises((ValueError, SyntaxError)):
                functions(BASE.format(fragment))

    def test_attribution(self):
        page = 'Author: A\n//  Mozilla  Public  License  2.0\n//  ©  A\n//@version=5\nstrategy.entry("x",strategy.long)\nExpand (4 lines)'
        self.assertIn("// © A", extract(page))
        for bad in (page.replace("©  A", "©  B"), page + page, page + "trailing"):
            with self.assertRaises(ValueError):
                extract(bad)


@unittest.skipUnless(studio.local_available(), "Requires isolated Studio")
class Signals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["entry"]: r for r in oss_catalog.load()["entries"]}
        cls.data = market("trend", 768)
        cls.bars = [
            list(map(float, line.split(",")[2:7])) for line in cls.data["prices"].splitlines()[1:]
        ]

    def compare(self, name, signals):
        side = 0
        expected = []
        for i, target in signals:
            if target != side and i + 1 < len(self.bars):
                expected.append((i + 1, target - side, self.bars[i + 1][0]))
                side = target
        actual = run(self.rows[name], self.data)["fills"]
        self.assertGreater(len(expected), 2)
        self.assertEqual([tuple(x[:3]) for x in actual], expected)

    def test_smoothing_function_calls(self):
        # Independent list computation, no adapter nodes shared with the compiler.
        def ema(values, n):
            out = []
            seed = []
            for v in values:
                if v is None:
                    out.append(None)
                    continue
                if len(seed) < n:
                    seed.append(v)
                    out.append(sum(seed) / n if len(seed) == n else None)
                else:
                    out.append(out[-1] + 2 * (v - out[-1]) / (n + 1))
            return out

        def combine(a, b, op):
            return [None if x is None or y is None else op(x, y) for x, y in zip(a, b, strict=True)]

        def turns(spread, exit_side):
            for i, (a, b) in enumerate(pairwise(spread), 1):
                if a is None or b is None:
                    continue
                if a <= 0 < b:
                    yield i, 1
                if a >= 0 > b:
                    yield i, exit_side

        closes = [b[3] for b in self.bars]
        t3 = closes
        for _ in range(3):
            first = ema(t3, 5)
            t3 = combine(first, ema(first, 5), lambda x, y: 1.7 * x - 0.7 * y)
        self.compare(
            "Pine_Archive_T3Lag", turns(combine(t3, [None, None] + t3[:-2], lambda x, y: x - y), -1)
        )
        deltas = [b - a for a, b in pairwise(closes)]
        signed = ema(ema([None] + deltas, 12), 9)
        absolute = ema(ema([None] + list(map(abs, deltas)), 12), 9)
        tsi = combine(signed, absolute, lambda x, y: 100 * x / y)
        self.compare("Pine_FMZ_DoubleTsi", turns(combine(tsi, ema(tsi, 12), lambda x, y: x - y), 0))

    def test_directional_volume(self):
        n = 21
        bars = self.bars
        ranges = []
        dx = []
        adx = 0.0
        signals = []
        for i in range(1, len(bars)):
            _, hi, lo, _, vol = bars[i]
            _, h, l, c, _ = bars[i - 1]
            up, down = hi - h, l - lo
            step = [
                max(hi, c) - min(lo, c),
                up if up > max(down, 0) else 0,
                down if down > max(up, 0) else 0,
            ]
            ranges.append(step)
            if i < n:
                continue
            if i == n:
                sums = list(map(sum, zip(*ranges, strict=True)))
            else:
                sums = [prev - prev / n + v for prev, v in zip(sums, step, strict=True)]
            _, p, m = sums
            dx.append(100 * abs(p - m) / (p + m or 1))
            if len(dx) < n:
                continue
            adx = sum(dx) / n if len(dx) == n else adx + (dx[-1] - adx) / n
            if adx > 26 and p != m and vol > 1.8 * sum(b[4] for b in bars[i - 19 : i + 1]) / 20:
                signals.append((i, 1 if p > m else -1))
        self.compare("Pine_FMZ_DirectionalVolume", signals)

    def test_percent_rank(self):
        prices = [b[3] for b in self.bars]
        ranks = [
            sum(v <= prices[i] for v in prices[i - 10 : i]) * 10 for i in range(10, len(prices))
        ]
        signals = []
        for i, (prev, now) in enumerate(pairwise(ranks), 11):
            if prev <= 80 < now or prev >= 20 > now:
                signals.append((i, 1 if now > 80 else -1))
        self.compare("Pine_FMZ_RankSwing", signals)

    def test_frozen_levels_and_first_eligible_bar(self):
        atr = []
        for i, (_, h, l, c, _) in enumerate(self.bars):
            prev = self.bars[i - 1][3] if i else c
            tr = max(prev, h) - min(prev, l)
            atr.append(tr if not i else (atr[-1] * min(i, 13) + tr) / min(i + 1, 14))
        for name, side in (("FrozenAtr", 1), ("MacdCover", -1)):
            result = run(self.rows["Pine_FMZ_" + name], self.data)
            fills = result["fills"]
            self.assertGreater(len(fills), 3)
            for entry, exit_ in zip(fills[::2], fills[1::2], strict=False):
                day, qty, price, _, kind = entry
                self.assertEqual((qty * side > 0, kind), (True, "Market"))
                if side == 1:
                    stop, profit = price - 3 * atr[day - 1], price + 2 * atr[day - 1]
                else:
                    stop, profit = price * 1.03, price * 0.94
                for j in range(day + 1, len(self.bars)):
                    op, h, l, *_ = self.bars[j]
                    adverse, favorable = (l, h) if side == 1 else (h, l)
                    if side * (op - profit) >= 0:
                        expected = (op, "Limit")
                    elif side * (adverse - stop) <= 0:
                        expected = (op if side * (op - stop) <= 0 else stop, "Stop")
                    elif side * (favorable - profit) >= 0:
                        expected = (profit, "Limit")
                    else:
                        continue
                    break
                else:
                    self.fail("No eligible fill")
                self.assertEqual((exit_[0], exit_[1], exit_[4]), (j, -qty, expected[1]))
                self.assertAlmostEqual(exit_[2], expected[0], places=7)
            self.assertEqual(result["cancelled"], len(fills) // 2)
