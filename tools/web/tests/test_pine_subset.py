"""Closed Pine grammar and sandbox-only replay of independently derived orders."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import oss_catalog
from pine_subset import compile_signals, render
from verify_causal_ports import market, run, studio

SOURCE = """//@version=5
strategy("Example")
n = input.int(20)
signal = ta.crossover(close,ta.highest(n)[1])
if signal
    strategy.entry("L",strategy.long)
if close < low[1]
    strategy.close("L")
"""


class PineTests(unittest.TestCase):
    def test_structure(self):
        graph, percent, fingerprint = compile_signals(SOURCE)
        self.assertFalse(percent)
        self.assertEqual(
            graph[0],
            (True, 1, ("and", ("crossover", ("close",), ("lag", ("highest", ("high",), 20), 1)))),
        )
        self.assertEqual(
            fingerprint,
            compile_signals(
                SOURCE.replace("20", "40").replace("signal", "x").replace('"L"', '"B"')
            )[2],
        )
        self.assertNotEqual(
            fingerprint, compile_signals(SOURCE.replace("crossover", "crossunder"))[2]
        )

    def test_fail_closed(self):
        for old, new in [
            ("[1]", "[-1]"),
            ("[1]", "[close]"),
            ("signal =", "import os\nsignal ="),
            ("close <", "hour <"),
            ("close <", "request.security(close) <"),
            ("strategy.long)", "strategy.long, stop=10)"),
            ("strategy.close", "strategy.exit"),
            ('"L")', '"unknown")'),
            ("20", "0"),
            ('strategy("Example")', 'strategy("Example",pyramiding=3)'),
            ("signal =", "n = 3\nsignal ="),
            ("close <", "__import__('os') <"),
        ]:
            with self.subTest(new=new), self.assertRaises((SyntaxError, ValueError)):
                compile_signals(SOURCE.replace(old, new))
        for prefix in (
            "",
            "// © Alice\n",
            "// Mozilla Public License 2.0 https://mozilla.org/MPL/2.0/\n// © Alice\n// noncommercial\n",
        ):
            with self.assertRaises(ValueError):
                render(prefix + SOURCE, {})

    @unittest.skipUnless(studio.local_available(), "requires real isolated Studio")
    def test_double_seven_next_open(self):
        row = next(r for r in oss_catalog.load()["entries"] if r["entry"] == "Pine_FMZ_DoubleSeven")
        data = market("cycle", 768)
        bars = data["prices"].splitlines()[1:]
        closes = [float(line.split(",")[5]) for line in bars]
        expected = []
        held = False
        for i in range(199, len(bars) - 1):
            week = closes[i - 6 : i + 1]
            if (
                not held
                and closes[i] > sum(closes[i - 199 : i + 1]) / 200
                and closes[i] == min(week)
            ):
                expected.append((i + 1, 1))
                held = True
            elif held and closes[i] == max(week):
                expected.append((i + 1, -1))
                held = False
        self.assertGreater(len(expected), 2)
        self.assertEqual([(fill[0], fill[1]) for fill in run(row, data)["fills"]], expected)
