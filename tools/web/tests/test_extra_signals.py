"""Deterministic OHLCV examples for the web indicator engines."""

import math
from pathlib import Path
import sys
import unittest

from stocklab.market import Bar

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extra_signals
from technical import needed, signals


RULES = {
    "supertrend": (11, dict(period=10, multiplier=3)),
    "adx": (28, dict(period=14, threshold=25)),
    "stochastic": (17, dict(period=14, smooth=3, buy=20, sell=80)),
    "cci": (20, dict(period=20, buy=-100, sell=0)),
    "mfi": (15, dict(period=14, buy=20, sell=80)),
    "cmf": (20, dict(period=20, threshold=5)),
    "chandelier": (22, dict(entry=20, period=22, multiplier=3)),
    "kama": (11, dict(period=10, fast=2, slow=30)),
}


def bar(close, high=None, low=None, volume=10):
    return Bar("", close, high or close, low or close, close, volume, 1, 0, "", False, close, 1)


def oscillating():
    for i in range(180):
        x = 100 + math.sin(i / 4) * 12
        bias = math.cos(i / 10) * 0.8
        yield bar(x, x + 1 - bias, x - 1 - bias, 100 + i % 11)


class ExtraSignalsTests(unittest.TestCase):
    def test_warmup_directions_alerts_and_future_independence(self):
        tape = list(oscillating())
        self.assertEqual(set(RULES), set(extra_signals.NAMES))
        for name, (n, p) in RULES.items():
            with self.subTest(name=name):
                self.assertEqual(needed(name, p), n)
                actual = signals(tape, name, p)
                self.assertEqual(len(actual), len(tape))
                self.assertEqual(actual[: n - 1], [0] * (n - 1))
                self.assertEqual(set(actual), {-1, 0, 1})
                self.assertTrue(all(type(s) is int for s in actual))
                for end in (0, 1, n - 1, n, n + 1, 77, 133):
                    self.assertEqual(signals(tape[:end], name, p), actual[:end])
                extra = [bar(1), bar(1000)] * 20
                self.assertEqual(signals(tape + extra, name, p)[: len(tape)], actual)
                self.assertNotEqual(
                    extra_signals.reason(name, p, True), extra_signals.reason(name, p, False)
                )

    def test_flat_and_zero_volume(self):
        for name, (_, p) in RULES.items():
            with self.subTest(name=name):
                flat = signals([bar(91.3)] * 100, name, p)
                self.assertNotIn(1, flat)
                if name in ("stochastic", "cci", "mfi", "cmf"):
                    self.assertEqual(set(flat), {0})
        for name in ("mfi", "cmf"):
            p = RULES[name][1]
            tape = [b._replace(volume=0) for b in oscillating()]
            self.assertEqual(set(signals(tape, name, p)), {0})
            partial = list(oscillating())
            partial[85] = partial[85]._replace(volume=0)
            self.assertEqual(signals(partial, name, p)[85], 0)

    def test_split_and_dividend_adjusted_ohlcv(self):
        original = list(oscillating())
        actions = []
        for i, b in enumerate(original):
            # A two-for-one split doubles volume. A later dividend changes
            # the price scale again but leaves the number of shares unchanged.
            ratio = 2 if i >= 40 else 1
            scale = (0.98 if i >= 99 else 1) / ratio
            actions.append(
                b._replace(
                    split=2 if i == 40 else 1,
                    volume=b.volume * ratio,
                    op=b.op * scale,
                    close=b.close * scale,
                    high=b.high * scale,
                    low=b.low * scale,
                    dividend=b.close * 0.01 if i == 99 else 0,
                )
            )
        for name, (_, p) in RULES.items():
            with self.subTest(name=name):
                self.assertEqual(signals(actions, name, p), signals(original, name, p))

    def test_supertrend_seed_and_trailing_upper_lower(self):
        tape = [bar(x) for x in [10, 10, 12, 14, 13, 12, 13, 16]]
        p = dict(period=2, multiplier=1)
        self.assertEqual(signals(tape, "supertrend", p), [0, 0, 1, 1, 1, -1, -1, 1])
        # Same closes, wider starting ranges. The first upward move does
        # not break through the initial upper band.
        tape[:2] = [bar(10, 12, 8)] * 2
        self.assertEqual(signals(tape, "supertrend", p)[2], -1)
        split = bar(5)._replace(split=2, tr=10.000000000001)
        self.assertEqual(signals([bar(10), bar(10), split], "supertrend", p), [0, 0, -1])

    def test_chandelier_uses_previous_high_and_current_exit_with_exit_priority(self):
        p = dict(entry=2, period=2, multiplier=1)
        tape = [bar(10), bar(10, high=12), bar(11), bar(13), bar(14), bar(10)]
        # At 11 the previous high is still 12. A close-only channel would enter.
        self.assertEqual(signals(tape, "chandelier", p), [0, 0, 0, 1, 1, -1])
        # A large current high makes the exit and breakout conditions overlap.
        # TR of 10, Wilder ATR of 5, and a current high of 20 imply a stop of 15.
        first = [bar(10), bar(10)]
        self.assertEqual(signals(first + [bar(12, high=20)], "chandelier", p)[-1], -1)
        self.assertEqual(signals(first + [bar(15, high=20)], "chandelier", p)[-1], 1)
        # A gap down is included in ATR, not mistaken for a zero-range flat bar.
        self.assertEqual(signals(first + [bar(8)], "chandelier", dict(p, multiplier=2))[-1], 0)
        self.assertEqual(needed("chandelier", dict(p, entry=8)), 9)
        self.assertEqual(needed("chandelier", dict(p, period=10)), 10)

    def test_kama_initial_average_and_efficiency_change_direction(self):
        p = dict(period=2, fast=2, slow=5)
        # Initial SMA is 10. With two rising changes ER is 1, so the next
        # value is 10 + 4/9 * 3. The next close of 11.2 is below that value.
        tape = [bar(x) for x in (9, 11, 13, 11.2)]
        self.assertEqual(signals(tape, "kama", p), [0, 0, 1, -1])
        self.assertEqual(signals(tape, "kama", dict(p, fast=3)), [0, 0, 1, 1])
        # A round trip from 11 to 9 and back has ER 0, smoothing by 1/9
        # instead of 4/9. The close of 10.2 remains above the moving average.
        tape = [bar(x) for x in (11, 9, 11, 10.2)]
        self.assertEqual(signals(tape, "kama", p), [0, 0, 1, 1])
        self.assertEqual(signals(tape, "kama", dict(p, slow=3)), [0, 0, 1, -1])

    def test_adx_two_stages_and_direction(self):
        tape = [bar(x) for x in [10, 11, 12, 13, 12, 11, 12, 13]]
        # First two DX readings are 100. After the reversal, the Wilder
        # ADX is 50, 50, 37.5, 50. Equal directional strength is flat.
        p = dict(period=2, threshold=50)
        self.assertEqual(signals(tape, "adx", p), [0, 0, 0, 1, -1, -1, -1, 1])
        self.assertEqual(signals(tape, "adx", dict(p, threshold=37))[-2], 1)
        # Symmetric outside bars contribute neither +DM nor -DM.
        outside = [bar(10, 10 + n, 10 - n) for n in range(6)]
        self.assertEqual(signals(outside, "adx", p), [0, 0, 0, -1, -1, -1])

    def test_stochastic_requires_cross_and_previous_extreme(self):
        tape = [bar(x, 20, 10) for x in [11, 11, 11, 14, 19, 19, 17, 16, 17]]
        p = dict(period=2, smooth=2, buy=20, sell=80)
        self.assertEqual(signals(tape, "stochastic", p), [0, 0, 0, 1, 0, 0, -1, 0, 0])
        self.assertEqual(set(signals(tape, "stochastic", dict(p, buy=5, sell=95))), {0})
        # A gap in %K must not invent a cross on the first new observation.
        gap = tape[:3] + [bar(11)] * 2 + [bar(17, 20, 10)]
        self.assertEqual(signals(gap, "stochastic", p)[-1], 0)

    def test_cci_mean_absolute_deviation_and_boundary(self):
        tape = [bar(x) for x in [10, 10, 8, 9, 10]]
        p = dict(period=3, buy=-100, sell=0)
        self.assertEqual(signals(tape, "cci", p), [0, 0, 1, -1, -1])
        self.assertEqual(signals(tape, "cci", dict(p, buy=-101))[2], 0)
        self.assertEqual(signals(tape[:2] + [bar(10, 10, 4)], "cci", p)[2], 1)

    def test_mfi_weighted_price_and_volume(self):
        tape = [bar(10), bar(8, volume=9), bar(9, volume=2), bar(10, volume=3), bar(9, volume=3)]
        # Positive flow 18 vs negative 72 puts MFI exactly on 20.
        p = dict(period=2, buy=20, sell=80)
        self.assertEqual(signals(tape, "mfi", p), [0, 0, 1, -1, 0])
        self.assertEqual(signals(tape, "mfi", dict(p, buy=19))[2], 0)
        tape[2] = tape[2]._replace(volume=0)
        self.assertEqual(signals(tape, "mfi", p)[2], 0)
        # The split doubles shares. Failing to adjust volume would raise
        # the MFI from 20 to 33.33 and suppress the buy.
        tape[2] = bar(4.5, volume=4)._replace(split=2, tr=9)
        self.assertEqual(signals(tape, "mfi", p)[2], 1)

    def test_cmf_weighted_close_location_and_strict_thresholds(self):
        top = bar(20, 20, 10, 3)
        bottom = bar(10, 20, 10, 1)
        tape = [top, bottom, top._replace(volume=1), bottom._replace(volume=3), bar(15)]
        p = dict(period=2, threshold=49)
        self.assertEqual(signals(tape, "cmf", p), [0, 1, 0, -1, 0])
        self.assertEqual(set(signals(tape, "cmf", dict(p, threshold=50))), {0})
        post_split = bar(5, 10, 5, 2)._replace(split=2, tr=10)
        self.assertEqual(signals([top, post_split], "cmf", p)[1], 1)


if __name__ == "__main__":
    unittest.main()
