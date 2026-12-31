"""Independent order books and observed fills for pending daily adapters."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import oss_catalog
from verify_causal_ports import market, run, studio


def direction(bars):
    up = down = 0
    prev = None
    order = None
    held = False
    level = 0
    for i, (opening, high, low, close, _) in enumerate(bars):
        if order == "buy":
            yield i, 1, opening, "Market"
            held = True
        elif order == "exit":
            yield i, -1, opening, "Market"
            held = False
        elif held and low <= level:
            yield i, -1, min(opening, level), "Stop"
            held = False
        order = None
        if not i:
            continue
        rise = high - bars[i - 1][1]
        fall = bars[i - 1][2] - low
        up = up * (5 / 6 if i > 6 else 1) + max(rise if rise > fall else 0, 0) / 6
        down = down * (5 / 6 if i > 6 else 1) + max(fall if fall > rise else 0, 0) / 6
        if i < 6:
            continue
        if held:
            level = max(level, bars[i - 1][1] * 0.97)
            if close <= level:
                order = "exit"
        else:
            level = 0
            if prev is not None and prev <= 0 and up > down:
                order = "buy"
        prev = up - down


def recovery(bars):
    oversold = held = False
    expires = -1
    anchor = 0
    for i, (opening, high, low, close, _) in enumerate(bars):
        if held:
            stop, target = anchor * 0.99, anchor * 1.01
            fill = None
            if bars[i - 1][3] <= stop:
                fill = opening, "Market"
            elif opening >= target:
                fill = opening, "Limit"
            elif low <= stop:
                fill = min(opening, stop), "Stop"
            elif high >= target:
                fill = target, "Limit"
            if fill:
                yield i, -1, *fill
                held = False
        elif i <= expires and low <= anchor:
            yield i, 1, min(opening, anchor), "Limit"
            held = True
            expires = -1
        if i < 14:
            continue
        net = [
            (bars[j][3] * bars[j][4])
            * (1 if bars[j][3] > bars[j - 1][3] else -1 if bars[j][3] < bars[j - 1][3] else 0)
            for j in range(i - 13, i + 1)
        ]
        if not any(net):
            continue
        ratio = sum(x for x in net if x > 0) / sum(map(abs, net))
        if ratio < 0.2:
            oversold = True
        elif ratio > 0.2 and oversold:
            oversold = False
            anchor = close * 0.999
            if not held:
                expires = i + 4


@unittest.skipUnless(studio.local_available(), "isolated Studio required")
class Execution(unittest.TestCase):
    def test_every_fill(self):
        rows = {r["entry"]: r for r in oss_catalog.load()["entries"]}
        for mode in ("trend", "cycle", "shock"):
            data = market(mode, 768)
            bars = [
                list(map(float, line.split(",")[2:7])) for line in data["prices"].splitlines()[1:]
            ]
            for name, model in (("DirectionalStop", direction), ("MFIRecoveryLimit", recovery)):
                with self.subTest(mode=mode, name=name):
                    fills = run(rows["Pine_FMZ_" + name], data)["fills"]
                    expected = list(model(bars))
                    self.assertEqual(len(expected), len(fills))
                    for (i, q, p, k), (j, r, v, fee, kind) in zip(expected, fills, strict=True):
                        self.assertEqual((i, q, k), (j, r, kind))
                        self.assertAlmostEqual(p, v, places=7)
                        self.assertAlmostEqual(p * 0.0005, fee, places=7)

    def test_expiry_counts_submission_day(self):
        row = next(
            r for r in oss_catalog.load()["entries"] if r["entry"] == "Pine_FMZ_MFIRecoveryLimit"
        )
        for touch in (19, 20):
            data = market("trend", 96)
            lines = data["prices"].splitlines()
            for i in range(96):
                # Bar 14 is oversold. The large up day 15 leaves the zone.
                price = 100 - i if i < 15 else 100
                low = 98 if i == touch else price
                volume = 100000 if i == 15 else 100
                lines[i + 1] = ",".join(
                    lines[i + 1].split(",")[:2]
                    + [str(price), str(price), str(low), str(price), str(volume), "1", "0", ""]
                )
            data["prices"] = "\n".join(lines)
            result = run(row, data)
            if touch == 19:
                self.assertEqual(result["fills"][0][:3], [19, 1, 99.9])
            else:
                self.assertEqual(result["fills"], [])
                self.assertEqual(result["cancelled"], 1)
