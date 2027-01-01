"""Independent point-in-time and provider checks."""

import math
import unittest

from stocklab.series import SPECS, compute


class Series(unittest.TestCase):
    def test_reset_prefix_constants(self):
        close = [100 + math.sin(i) for i in range(80)]
        for name in SPECS:

            def run(a, name=name):
                return compute(name, a, high=a, low=a, volume=[10] * len(a), period=4)

            self.assertEqual(run(close)[:48], run(close[:48]), name)
            self.assertEqual(run(close + [None] + close)[81:], run(close), name)
            self.assertIsNone(run([None])[0])
        self.assertEqual(compute("quantile", [1, 4, 2, 3], period=4, q=0.25)[-1], 1.75)
        self.assertIsNone(compute("zscore", [1] * 20)[-1])
        self.assertEqual(compute("hma", list(range(8)), period=4), [None] * 4 + [4, 5, 6, 7])
        self.assertEqual(compute("obv", [2, 2, 1, 4], volume=[1, 2, 3, 4]), [1, 1, -2, 2])
        for bad in ("atr", "obv", "unknown"):
            with self.assertRaises(ValueError):
                compute(bad, close)
        with self.assertRaises(ValueError):
            compute("ema", close, period=0)

    def test_provider(self):
        try:
            import numpy as np
            import talib
        except ImportError:
            self.skipTest("TA-Lib unavailable")
        c = 100 + np.sin(np.arange(160) * 0.3) * 5
        h = c + np.linspace(1, 2, len(c))
        l = c - 1
        v = np.arange(len(c), dtype=float) + 10
        for name in SPECS.keys() - {"hma", "quantile", "zscore"}:
            fn = getattr(talib, name.upper())
            args = (
                [c, v] if name == "obv" else [h, l, c, 14] if "high" in SPECS[name][0] else [c, 14]
            )
            actual = compute(name, c, high=h, low=l, volume=v)
            np.testing.assert_allclose(
                np.array(actual, dtype=float), fn(*args), atol=1e-9, err_msg=name
            )
