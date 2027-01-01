"""Scalar target and exclusive buy/sell transitions on completed daily bars."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from daily_signal_adapter import SignalSpec
from daily_target_adapter import DAILY


class SignalContract(unittest.TestCase):
    def replay(self, spec):
        logic, _ = DAILY.build("Probe", "Demo", spec.step())
        scope = {}
        # Locally authored small test expressions only.
        exec(logic, scope)  # noqa: S102
        stream = scope["DailySignal"]()
        return [stream.step(None, c, c, c, c, 1) for c in (1, 2, 2, 1, 3)]

    def test_both_events_use_previous_position(self):
        self.assertEqual(self.replay(SignalSpec("events", "buy=c>=2\nsell=c==2")), [0, 1, 0, 0, 1])

    def test_weight_preserved(self):
        self.assertEqual(
            self.replay(SignalSpec("target", "weight=c/4")), [0.25, 0.5, 0.5, 0.25, 0.75]
        )

    def test_capability_errors(self):
        for required in (
            "minute_bars",
            "cross_asset",
            "intrabar_path",
            "price_slippage",
            "margin",
            "external_signal",
        ):
            with self.assertRaisesRegex(ValueError, required):
                SignalSpec("events", "buy=True\nsell=False", frozenset({required})).step()
        for kind, body in (
            ("target", "buy=True"),
            ("events", "buy=True"),
            ("events", "sell=False"),
        ):
            with self.assertRaises(ValueError):
                SignalSpec(kind, body).step()
