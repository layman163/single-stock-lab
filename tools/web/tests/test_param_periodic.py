"""Independent calendar and regular-bar strategy parameter checks."""

import math
from pathlib import Path
import statistics
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bar_rules
from stocklab.market import Bar
from stocklab.rules import signals


DEFAULT = {
    "w50": dict(weight=50),
    "w75": dict(weight=75),
    "w90": dict(weight=90),
    "stage": dict(steps=12),
    "month": dict(samples=10),
    "market": dict(samples=10),
    "core": dict(samples=10, core_weight=50),
    "mom": dict(steps=12),
    "vol": dict(vol_window=63, target=20, cap=100),
    "trendvol": dict(vol_window=63, target=20, cap=100, samples=10),
}


def series(prices, spacing):
    return [
        Bar(str(i), v, v, v, v, 1, 1, 0, "", (i + 1) % spacing == 0, v, 1)
        for i, v in enumerate(prices)
    ]


def schedule(name, interval, slots=1, **values):
    p = dict(DEFAULT[name], mode="bars", interval=interval, **values)
    return bar_rules.cadence(name, p, slots)


class PeriodicParams(unittest.TestCase):
    def test_calendar_defaults_exact_with_and_without_anchor(self):
        bars = series([100 + math.sin(i / 17) * 8 for i in range(500)], 21)
        for name, fields in DEFAULT.items():
            p = dict(fields, mode="calendar")
            self.assertIsNone(bar_rules.cadence(name, p, 78))
            native = "month" if name in ("core", "market") else name
            for anchored in (False, True):
                with self.subTest(name=name, anchored=anchored):
                    self.assertEqual(
                        bar_rules.calendar_signals(bars, name, p, anchored),
                        signals(bars, native, anchored),
                    )

    def test_defaults_reproduce_bars(self):
        prices = [100 + math.cos(i / 33) * 4 for i in range(457)]
        labels = list(range(len(prices)))
        original = bar_rules.Cadence(21, 78)
        for name in DEFAULT:
            args = (prices, 26, labels[26:], list(zip(labels, prices)))
            self.assertEqual(
                schedule(name, 21, 78).signals(name, *args),
                original.signals("month" if name == "core" else name, *args),
                name,
            )

    def test_isolated_settings_and_independent_schedules(self):
        prices, labels = [100.0] * 8, list(range(8))
        left = schedule("w50", 2, weight=100)
        right = schedule("w90", 3, weight=31)
        result = left.signals("w50", prices, 0, labels)
        self.assertEqual(result, [1.0, 0, 1.0, 0, 1.0, 0, 1.0, 0])
        self.assertIs(type(result[0]), float)
        self.assertEqual(right.signals("w90", prices, 0, labels), [0.31, 0, 0, 0.31, 0, 0, 0.31, 0])
        stage = schedule("stage", 2, steps=2)
        self.assertEqual(stage.signals("stage", prices, 2, labels[2:]), [1, 0, 1, 0, 0, 0])
        bars = series(prices, 2)
        weights = bar_rules.calendar_signals(bars, "w75", dict(mode="calendar", weight=66))
        self.assertEqual(weights, [0, 0.66] * 4)
        # Prior month ends can be warmup. Only the ledger knows where stage starts.
        stages = bar_rules.calendar_signals(bars, "stage", dict(mode="calendar", steps=2))
        self.assertEqual(stages, [0, 1] * 4)

    def test_custom_trend_and_momentum_windows(self):
        prices = [100.0, 101.0, 90.0, 99.0, 99.0, 120.0, 118.0]
        labels = list(range(len(prices)))
        for name in ("month", "market", "core"):
            c = schedule(name, 2, samples=2)
            self.assertEqual(c.needed(name), 2)
            self.assertEqual(
                c.signals(name, prices, 0, labels, list(zip(labels, prices))),
                [0, 0, -1, 0, 1, 0, 1],
            )
            p = dict(DEFAULT[name], mode="calendar", samples=2)
            self.assertEqual(
                bar_rules.calendar_signals(series(prices, 2), name, p), [0, 0, 0, -1, 0, 1, 0]
            )
        mom = schedule("mom", 2, steps=2)
        self.assertEqual(mom.needed("mom"), 4)
        self.assertEqual(mom.signals("mom", prices, 0, labels), [0, 0, 0, 0, -1, 0, 1])
        self.assertEqual(
            bar_rules.calendar_signals(series(prices, 2), "mom", dict(mode="calendar", steps=2)),
            [0, 0, 0, 0, 0, 1, 0],
        )

    def test_short_vol_window_annualization_and_cap(self):
        prices = [100.0, 90.0, 100.0, 110.0, 120.0, 105.0]
        returns = [b / a - 1 for a, b in zip(prices, prices[1:])]
        for name in ("vol", "trendvol"):
            c = schedule(name, 1, slots=7, vol_window=2, target=12, cap=35, samples=2)
            self.assertEqual(c.needed(name), 2)
            actual = c.signals(name, prices, 0, range(len(prices)))
            self.assertEqual(actual[:2], [0, 0])
            self.assertAlmostEqual(
                actual[2], 0.12 / (statistics.stdev(returns[:2]) * math.sqrt(252 * 7))
            )
            self.assertEqual(actual[3], 0.35)
            if name == "trendvol":
                self.assertEqual(actual[5], -1)
            p = dict(mode="calendar", vol_window=2, target=12, cap=35, samples=2)
            daily = bar_rules.calendar_signals(series(prices, 1), name, p)
            self.assertAlmostEqual(
                daily[2], 0.12 / (statistics.stdev(returns[:2]) * math.sqrt(252))
            )
            self.assertEqual(daily[3], 0.35)
            if name == "trendvol":
                self.assertEqual(daily[5], -1)
        flat = schedule("vol", 1, vol_window=2, cap=44)
        self.assertEqual(flat.signals("vol", [5.0] * 3, 0, range(3)), [0, 0, 0.44])


if __name__ == "__main__":
    unittest.main()
