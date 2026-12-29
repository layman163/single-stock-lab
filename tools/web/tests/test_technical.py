"""Technical signals must preserve built-in defaults and use only observed closes."""

import math
from pathlib import Path
import sys
import unittest

from stocklab.market import Bar
from stocklab.rules import signals as original

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import technical


DEFAULTS = {
    "hold": (1, dict(allocation=100)),
    "ma200": (200, dict(period=200)),
    "cross": (60, dict(fast=20, slow=60)),
    "macd": (35, dict(fast=12, slow=26, signal=9)),
    "channel": (56, dict(entry=55, exit=20)),
    "rsi": (15, dict(period=14, buy=30, sell=50)),
    "band": (20, dict(period=20, multiplier=2)),
    "pullback": (200, dict(long=200, short=5, rsi_period=2, buy=10)),
}


def bars(prices):
    return [Bar(str(i), x, x, x, x, 1000, 1, 0, "", False, x, 1) for i, x in enumerate(prices)]


class TechnicalTests(unittest.TestCase):
    def test_builtin_parity_and_warmup(self):
        history = bars([100 + 9 * math.cos(i / 17) + 3 * math.sin(i / 4) for i in range(700)])
        for name, (count, p) in DEFAULTS.items():
            with self.subTest(rule=name):
                self.assertEqual(technical.needed(name, p), count)
                self.assertEqual(technical.signals([], name, p), [])
                self.assertEqual(technical.signals(history, name, p), original(history, name))
                short = history[: count - 1]
                self.assertEqual(technical.signals(short, name, p), original(short, name))

    def test_custom_parameters_are_prefix_stable_and_independent(self):
        custom = {
            "hold": dict(allocation=35),
            "ma200": dict(period=8),
            "cross": dict(fast=3, slow=10),
            "macd": dict(fast=3, slow=7, signal=4),
            "channel": dict(entry=4, exit=9),
            "rsi": dict(period=6, buy=25, sell=75),
            "band": dict(period=8, multiplier=1.25),
            "pullback": dict(long=20, short=4, rsi_period=3, buy=40),
        }
        history = bars([100 + 5 * math.sin(i / 6) for i in range(136)])
        future = bars([1000, 1] * 20)
        for name, p in custom.items():
            with self.subTest(rule=name):
                before = technical.signals(history, name, p)
                if name == "hold":
                    self.assertEqual(before, [1] * len(history))
                else:
                    self.assertNotEqual(before, original(history, name))
                self.assertEqual(
                    technical.signals(history + future, name, p)[: len(history)], before
                )
                self.assertEqual(
                    technical.signals(history, name, DEFAULTS[name][1]), original(history, name)
                )

    def test_macd_first_ready_close_and_sma_windows(self):
        history = bars([1, 2, 3, 4, 5, 6, 7, 1])
        self.assertEqual(
            technical.signals(history, "macd", dict(fast=2, slow=4, signal=2)),
            [0, 0, 0, 0, 0, 1, 1, -1],
        )
        self.assertEqual(
            technical.signals(history, "ma200", dict(period=3)), [0, 0, 1, 1, 1, 1, 1, -1]
        )
        self.assertEqual(
            technical.signals(history, "cross", dict(fast=2, slow=4)), [0, 0, 0, 1, 1, 1, 1, -1]
        )

    def test_channel_independent_windows_and_exact_ties(self):
        history = bars([10, 13, 11, 12, 11, 12, 13, 10])
        self.assertEqual(
            technical.signals(history, "channel", dict(entry=2, exit=4)), [0, 0, 0, 0, 0, 0, 1, -1]
        )
        self.assertEqual(
            technical.signals(history, "channel", dict(entry=4, exit=1)),
            [0, 0, -1, 0, -1, 0, 1, -1],
        )
        # Split and dividend leave the exact level flat despite rounding in tr.
        tied = bars([100.0, 50.0, 49.9])
        tied[1] = tied[1]._replace(split=2, tr=100.00000000001)
        tied[2] = tied[2]._replace(dividend=0.1, tr=99.99999999999)
        self.assertEqual(technical.signals(tied, "channel", dict(entry=1, exit=2)), [0, 0, 0])

    def test_flat_windows_after_rising_prices(self):
        history = bars([9.1] * 220 + [9.6] * 205)
        for name in ("channel", "pullback"):
            p = DEFAULTS[name][1]
            self.assertEqual(technical.signals(history, name, p), original(history, name))

    def test_thresholds_and_band_multiplier(self):
        for buy, sell, expected in ((50, 60, 1), (20, 50, -1), (20, 70, 0)):
            p = dict(period=2, buy=buy, sell=sell)
            for history in (bars([100, 101, 100]), bars([100, 100, 100])):
                self.assertEqual(technical.signals(history, "rsi", p), [0, 0, expected])
        for scale, expected in ((1.25, 1), (1.5, 0)):
            p = dict(period=3, multiplier=scale)
            self.assertEqual(
                technical.signals(bars([10, 10, 7, 10]), "band", p), [0, 0, expected, -1]
            )
        for buy, expected in ((55, 0), (56, 1)):
            p = dict(long=5, short=2, rsi_period=2, buy=buy)
            self.assertEqual(
                technical.signals(bars([75, 100, 100, 100, 95]), "pullback", p),
                [0, 0, 0, 0, expected],
            )


if __name__ == "__main__":
    unittest.main()
