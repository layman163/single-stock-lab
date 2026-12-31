"""Independent day-by-day order oracles for the four reviewed history adapters."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import oss_catalog
from verify_causal_ports import digest, market


def reference(mode):
    data = market(mode, 768)["prices"].splitlines()[1:]
    high, low, close, volume = zip(*(map(float, l.split(",")[3:7]) for l in data), strict=True)
    names = ("KPLSwing", "StochasticCMF", "RSICloudDivergence", "WMADivergence")
    fills = {n: [] for n in names}
    pos = dict.fromkeys(names, 0)

    def change(n, target, i):
        if target != pos[n] and i + 1 < len(close):
            fills[n].append((i + 1, target > pos[n]))
            pos[n] = target

    events = []
    previous = None
    k = []
    pressure = []
    pivots = {n: {} for n in names[2:]}
    wma = []
    rsi = []
    up = down = 0
    for i, c in enumerate(close):
        if i >= 19:
            hi = max(high[i - 19 : i + 1])
            lo = min(low[i - 19 : i + 1])
            if i >= 20:
                if c > max(high[i - 20 : i]):
                    events.append(1)
                elif c < min(low[i - 20 : i]):
                    events.append(-1)
            level = lo if len(events) > 1 and events[-2] == 1 else hi
            if i >= 20:
                if c > level and close[i - 1] <= previous:
                    change(names[0], 1, i)
                if c < level and close[i - 1] >= previous:
                    change(names[0], -1, i)
            previous = level
            k.append(100 * (c - lo) / (hi - lo))
        pressure.append((2 * c - high[i] - low[i]) / (high[i] - low[i]) * volume[i])
        if len(k) >= 4:
            cmf = sum(pressure[-10:]) / sum(volume[i - 9 : i + 1])
            before = k[-2] - sum(k[-4:-1]) / 3
            now = k[-1] - sum(k[-3:]) / 3
            if now > 0 >= before:
                if cmf > 0.1:
                    change(names[1], 1, i)
                elif cmf > 0.06 and pos[names[1]] < 0:
                    change(names[1], 0, i)
            if now < 0 <= before and cmf < 0.08:
                change(names[1], -1, i)

        wma.append(
            sum(j * v for j, v in enumerate(close[i - 13 : i + 1], 1)) / 105 if i >= 13 else None
        )
        if i:
            up = up * (13 / 14 if i > 14 else 1) + max(c - close[i - 1], 0)
            down = down * (13 / 14 if i > 14 else 1) + max(close[i - 1] - c, 0)
        rsi.append(100 * up / (up + down) if i >= 14 else None)
        if i == 199:
            ema = sum(close[:200]) / 200
        if i > 199:
            ema += 2 * (c - ema) / 201
        if i < 23:
            continue
        for name, osc, start, end in [(names[2], rsi, 5, 60), (names[3], wma, 2, 600)]:
            if osc[i - 10] is None:
                continue
            j = i - 5
            for side, extreme, prices in ((1, min, low), (-1, max, high)):
                if osc[j] != extreme(osc[j - 5 : j + 6]) or osc[j] in osc[j + 1 : j + 6]:
                    continue
                prior = pivots[name].get(side)
                pivots[name][side] = j
                if prior is None or not start <= j - prior - 1 <= end:
                    continue
                if (osc[j] - osc[prior]) * (prices[j] - prices[prior]) >= 0:
                    continue
                if osc is rsi:
                    if i < 199:
                        continue
                    mid = [
                        (max(high[i + 1 - n : i + 1]) + min(low[i + 1 - n : i + 1])) / 2
                        for n in (9, 26, 52)
                    ]
                    if side * (extreme_of_cloud(mid, side) - ema) <= 0:
                        continue
                change(name, side, i)
            if osc is rsi and pos[name]:
                threshold = 75 if pos[name] > 0 else 25
                if rsi[i - 1] <= threshold < rsi[i]:
                    change(name, 0, i)
    return fills


def extreme_of_cloud(mid, side):
    return (max if side > 0 else min)((mid[0] + mid[1]) / 2, mid[2])


class SignalReplay(unittest.TestCase):
    def test_signal_dates_and_sides(self):
        catalog = {r["entry"]: r for r in oss_catalog.load()["entries"]}
        for mode in ("trend", "cycle", "shock"):
            for name, orders in reference(mode).items():
                with self.subTest(mode=mode, name=name):
                    trace = catalog["Pine_FMZ_" + name]["prefixChecks"][mode]
                    self.assertEqual(len(orders), trace["fills"])
                    self.assertEqual(digest(orders), trace["directions"])
