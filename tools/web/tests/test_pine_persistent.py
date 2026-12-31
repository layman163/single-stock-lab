"""Independent checks for cross-day state, call-site storage and order timing."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import oss_catalog
from pine_persistent import persistent
from verify_causal_ports import market, run, studio

EXAMPLE = """//@version=5
strategy("state")
{}
if x>0
    strategy.entry("a",strategy.long)
if x<0
    strategy.close("a")"""


class GraphBoundaries(unittest.TestCase):
    def test_distinct_calls(self):
        _, _, states, *_ = persistent(
            EXAMPLE.format("""smooth(v) =>
    a = float(na)
    a := nz(a[1]) + v
    a
s = smooth(close)
t = smooth(low)
x = s-t""")
        )
        self.assertEqual(len(states), 2)
        for i, series in enumerate(states):
            self.assertEqual(series[1][1], ("previous", i))

    def test_state_boundaries(self):
        for body in (
            "varip int x=0",
            "var x = close",
            "var x=0\nx:=x[-1]",
            "var x=0\nx:=x[2]",
            "var x=0\nif close>open\n    x:=ta.ema(close,2)",
            "var x=0\nif close>open\n    x:=request.security(close)",
            "f(z)=>\n    x:=z\n    x\nx=f(close)",
            "f(z)=>\n    a=0\n    a:=strategy.close('a')\n    a\nx=f(close)",
            "var x=0\n_store(x,5)",
            "x=0\nif close>open\n    x:=__import__('os')",
            "var x=0\nx:=1\nstrategy.exit('e',stop=low,limit=high)",
        ):
            with self.subTest(body=body), self.assertRaises((ValueError, SyntaxError)):
                persistent(EXAMPLE.format(body))

    def test_sizing(self):
        for pct in [10, 25, 80]:
            source = EXAMPLE.format("x=close-open").replace(
                'strategy("state")',
                f'strategy("state", default_qty_type=strategy.percent_of_equity,default_qty_value={pct})',
            )
            self.assertEqual(persistent(source)[1], pct)
            with self.assertRaises(ValueError):
                persistent(source.replace(f"value={pct}", "value=101"))


@unittest.skipUnless(studio.local_available(), "Requires isolated Studio")
class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["entry"]: r for r in oss_catalog.load()["entries"]}
        cls.data = market("cycle", 768)
        cls.bars = [
            list(map(float, l.split(",")[2:7])) for l in cls.data["prices"].splitlines()[1:]
        ]
        cls.close = [b[3] for b in cls.bars]

    def compare(self, name, targets):
        prior = 0
        expected = []
        for i, side in enumerate(targets[:-1]):
            if side != prior:
                expected.append((i + 1, side - prior, self.bars[i + 1][0]))
                prior = side
        self.assertGreater(len(expected), 3)
        fills = run(self.rows["Pine_FMZ_" + name], self.data)["fills"]
        self.assertEqual([tuple(f[:3]) for f in fills], expected)

    def test_latch_set_use_reset(self):
        armed = False
        side = 0
        targets = []
        prev = None
        for i, c in enumerate(self.close):
            if i >= 19:
                fast = sum(self.close[i - 8 : i + 1]) / 9
                gap = fast - sum(self.close[i - 19 : i + 1]) / 20
                if prev is not None:
                    if prev <= 0 < gap:
                        armed = True
                    elif prev >= 0 > gap:
                        armed = False
                if armed and c > max(self.bars[i][0], fast):
                    side = 1
                    armed = False
                if c < fast:
                    side = 0
                prev = gap
            targets.append(side)
        self.compare("LatchCross", targets)

    def test_fill_based_clock(self):
        widths = [h - l for _, h, l, *_ in self.bars]
        targets = []
        side = age = 0
        for i, c in enumerate(self.close):
            next_side = side
            if i >= 19 and sum(widths[i - 4 : i + 1]) * 4 <= sum(widths[i - 19 : i + 1]):
                if c == max(self.close[i - 8 : i + 1]):
                    next_side = 1
                if i >= 49 and c == min(self.close[i - 49 : i + 1]):
                    next_side = -1
            if age >= 10 and side == next_side:
                next_side = 0
            age = 0 if not next_side else age + 1 if side == next_side else 1
            side = next_side
            targets.append(side)
        self.compare("QuietBreak", targets)

    def test_two_stage_kdj(self):
        close = self.close

        def rsi(n):
            gains = losses = 0
            values = [None]
            for i in range(1, len(close)):
                delta = close[i] - close[i - 1]
                if i > n:
                    gains *= 1 - 1 / n
                    losses *= 1 - 1 / n
                gains += max(0, delta)
                losses += max(0, -delta)
                values.append(100 * gains / (gains + losses) if i >= n else None)
            return values

        fast, mid, slow = map(rsi, (6, 12, 24))
        targets = [0] * 8
        k = d = side = 0
        for i in range(8, len(close)):
            window = self.bars[i - 8 : i + 1]
            hi = max(x[1] for x in window)
            lo = min(x[2] for x in window)
            prev = k - d
            k = (2 * k + 100 * (close[i] - lo) / (hi - lo)) / 3
            d = (2 * d + k) / 3
            up = i > 24 and fast[i - 1] <= slow[i - 1] and fast[i] > slow[i]
            down = i > 24 and fast[i - 1] >= slow[i - 1] and fast[i] < slow[i]
            if i >= 12 and (
                (prev <= 0 < k - d and (fast[i] > mid[i] or up)) or (up and fast[i] < 40)
            ):
                side = 1
            if i >= 12 and (
                (prev >= 0 > k - d and (fast[i] < mid[i] or down)) or (down and fast[i] > 60)
            ):
                side = -1
            targets.append(side)
        self.compare("KdjCalls", targets)

    def test_real_fraction_at_first_entry(self):
        for name, pct in [
            ("EqualBias", 25),
            ("AsymmetricSma", 30),
            ("TimedRsiTrend", 30),
            ("AlligatorState", 80),
            ("DipCounter", 10),
        ]:
            row = self.rows["Pine_FMZ_" + name]
            first = run(row, self.data)["fills"][0]
            self.assertEqual(
                abs(first[1]), int(100000 * pct / 100 / self.close[first[0] - 1]), name
            )
