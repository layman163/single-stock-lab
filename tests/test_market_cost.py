"""Offline regression checks without importing upstream Python or the application."""

import hashlib
import json
import math
import random
import unittest
from datetime import date, timedelta

from tools import research_market_cost as model


# Mirror the rounded prices from verify_causal_ports.market without web imports.
def daily_bars(mode, size):
    rng = random.Random(83218)
    day = date(2018, 1, 1)
    price = 100
    bars = []
    for i in range(size):
        while day.weekday() >= 5:
            day += timedelta(days=1)
        drift = {
            "trend": (0.006 if i % 180 < 90 else -0.006),
            "cycle": 0.016 * math.cos(i / 6),
            "shock": (-0.17 if i % 89 == 19 else 0.15 if i % 89 == 40 else 0),
        }[mode]
        op = price * math.exp(rng.gauss(0, 0.004))
        price = op * math.exp(drift + rng.gauss(0, 0.014))
        high = max(op, price) * (1 + rng.uniform(0.001, 0.015))
        low = min(op, price) * (1 - rng.uniform(0.001, 0.015))
        volume = rng.randint(10000, 90000) * (10 if i % 19 == 0 else 1)
        bars.append(
            [day.isoformat(), *(round(v, 5) for v in (op, high, low, price)), float(volume)]
        )
        day += timedelta(days=1)
    return bars


class ResearchCostTests(unittest.TestCase):
    def test_boundary_replays(self):
        for key, lot, first, second, last in (
            ("magic_probe", 900, 0.90909, 47.27241, 102458.622192),
            ("quant_probe", 100, 5.10101, 10.25249, 100869.075317),
        ):
            bars = model.probe()
            rows = model.replay(key, bars)
            for n in range(1, len(rows)):
                self.assertEqual(model.replay(key, bars[:n]), rows[:n])
            self.assertEqual(rows[0][2:5], [lot, "-", 0])
            self.assertEqual(rows[1][4:6], [lot, 101.01])
            self.assertEqual(rows[2][4:6], [-lot, 102.99])
            self.assertAlmostEqual(rows[1][6], first)
            self.assertAlmostEqual(rows[2][6], second)
            for row in rows[3:5]:
                self.assertEqual(row[3:8], ["Margin", 0, 0.0, 0.0, 0])
                self.assertEqual(row[8], rows[2][8])
            self.assertEqual(rows[5][4], 137)
            self.assertEqual(rows[6][7], 100)
            self.assertEqual(rows[-1][7], 0)
            self.assertAlmostEqual(rows[-1][-1], last, places=5)

    def test_rates_and_minimum(self):
        self.assertEqual(model.QUANT.charges(100, 100), (5, 0.1, 0))
        self.assertEqual(model.QUANT.charges(-1000, 100), (25, 1, 50))
        self.assertEqual(model.MAGIC.charges(-1000, 100), (1, 0, 50))
        # Exactly enough for principal but no commission at prior close.
        self.assertEqual(model.QUANT.fill(1000, 100, model.probe()[4], 100000, 0)[2][0], "Margin")

    def test_fail_closed(self):
        bars = model.probe()
        for overrides in ({"kind": "Stop"}, {"kind": "Limit"}, {"timing": "intraday"}):
            with self.assertRaises(ValueError):
                model.MAGIC.fill(100, 100, bars[0], 100000, 0, **overrides)
        with self.assertRaises(ValueError):
            model.replay("quant_default", bars)
        with self.assertRaises(ValueError):
            model.replay("donchian", bars + bars)
        with self.assertRaises(ValueError):
            model.MAGIC.fill(-1, 100, bars[0], 100000, 0)

    def test_upstream_daily_totals(self):
        hashes = {
            "trend": "c020ec97a09bf6f942ba4467f529d5ef1ae54239e010d73a5fa26514352a3d6f",
            "cycle": "a985d7fe9c67b493daf22841b07bd405574625e29641d5b2e29e44882cbe6dbd",
            "shock": "b046a6961f7713dfe3c8bb191968924daf1fa499f87a7aaa48b51b1c8f09ee45",
        }
        # Frozen upstream outcomes from the isolated Linux CLI. CI only replays the port.
        expected = {
            ("trend", "donchian"): (13, 0, 602.987488, 339218.432524),
            ("trend", "multifactor"): (41, 0, 356.119023, 140914.450869),
            ("trend", "bollinger"): (8, 0, 80.963137, 28216.005282),
            ("trend", "quant_diagnostic"): (10, 2, 163.646414, 15213.860474),
            ("trend", "quant_resonance"): (2, 1, 96.055634, 92329.097447),
            ("cycle", "donchian"): (33, 0, 684.862583, 94207.498538),
            ("cycle", "multifactor"): (37, 0, 318.417273, 142634.206947),
            ("cycle", "bollinger"): (26, 0, 617.417133, 94422.877217),
            ("cycle", "quant_diagnostic"): (20, 34, 827.808258, 71613.455071),
            ("cycle", "quant_resonance"): (4, 3, 196.484563, 96185.893474),
            ("shock", "donchian"): (25, 0, 436.146728, 60598.130446),
            ("shock", "multifactor"): (27, 0, 206.758635, 111844.311164),
            ("shock", "bollinger"): (18, 1, 636.15995, 145654.753811),
            ("shock", "quant_diagnostic"): (18, 30, 1091.027709, 89102.286187),
            ("shock", "quant_resonance"): (2, 3, 112.45654, 114046.933994),
        }
        for (mode, key), (fills, margin, fees, equity) in expected.items():
            bars = daily_bars(mode, 768)
            raw = json.dumps(bars, separators=(",", ":")).encode()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), hashes[mode])
            with self.subTest(key=key, mode=mode):
                trace = model.replay(key, bars)
                self.assertEqual(sum(x[3] == "Completed" for x in trace), fills)
                self.assertEqual(sum(x[3] == "Margin" for x in trace), margin)
                self.assertAlmostEqual(sum(x[6] for x in trace), fees, places=5)
                self.assertAlmostEqual(trace[-1][-1], equity, places=5)
                for n in (257, 513):
                    self.assertEqual(model.replay(key, bars[:n]), trace[:n])
