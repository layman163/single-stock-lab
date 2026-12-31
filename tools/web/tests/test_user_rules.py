"""Independent signal, sizing and next-open ledger for pinned round 13 ports."""

import sys
import unittest
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import oss_catalog
from verify_causal_ports import digest, market, run, studio

try:
    import pandas as pd
except ImportError:
    pd = None


def seeded(x, n, alpha):
    y = x.dropna().copy()
    y.iloc[n - 1] = y.iloc[:n].mean()
    return y.iloc[n - 1 :].ewm(alpha=alpha, adjust=False).mean().reindex(x.index)


def reference(b):
    c, h, l, v = b.Close, b.High, b.Low, b.Volume
    ma = c.rolling(20).mean()
    vol = v.rolling(20).mean()
    fast = c.rolling(10).mean()
    slow = c.rolling(50).mean()
    high = h.shift().rolling(20).max()
    low = l.shift().rolling(10).min()
    change = c.pct_change(20)
    relative = (c - ma) / ma
    yield "Maverick_Momentum", change > 0.05, change < -0.05, None
    yield (
        "Maverick_VolumeMomentum",
        (change > 0.05) & (v > 1.5 * vol),
        (change < -0.05) | (v < 0.8 * vol),
        None,
    )
    yield "Maverick_MeanReversion", relative < -0.02, relative > 0.01, None
    yield "Huo_DonchianBreakout", c > high, c < low, None
    yield "Huo_VolumeBreakout", (c > high) & (v > 1.5 * vol), c < l.shift().rolling(20).min(), None
    yield "Huo_TripleMa", (fast > ma) & (ma > slow), fast < ma, None
    z = (c - ma) / c.rolling(20).std(ddof=0)
    yield "Huo_ZscoreReversion", z < -2, z > 0, None
    true_range = (
        pd.concat([h - l, (c.shift() - h).abs(), (c.shift() - l).abs()], axis=1)
        .max(axis=1)
        .iloc[1:]
    )

    def atr(n):
        return seeded(true_range, n, 1 / n).reindex(c.index)

    ema = seeded(c, 20, 2 / 21)
    yield "Huo_KeltnerChannel", c <= ema - 2 * atr(10), c >= ema, None
    yield "Huo_AtrTrailingStop", c > slow, c < 0, 2 * atr(14)
    yield "Huo_TurtleTrading", (c > high) & (atr(20) > 0), c < low, 2 * atr(20)
    bottom = l.rolling(14).min()
    k = (100 * (c - bottom) / (h.rolling(14).max() - bottom)).rolling(3).mean()
    gap = k - k.rolling(3).mean()
    yield (
        "Huo_StochasticStrategy",
        (gap.shift() < 0) & (gap > 0) & (k < 30),
        (gap.shift() > 0) & (gap < 0) & (k > 70),
        None,
    )
    diff = c.diff()
    gain = seeded(diff.clip(lower=0), 14, 1 / 14)
    loss = seeded((-diff).clip(lower=0), 14, 1 / 14)
    rsi = 100 * gain / (gain + loss)
    yield (
        "Huo_RsiDivergence",
        (l < l.shift().rolling(5).min()) & (rsi > rsi.shift().rolling(5).min()) & (rsi < 30),
        rsi > 70,
        None,
    )
    up = c.rolling(9).mean() > c.rolling(14).mean()
    yield (
        "Solano_TrendStrength",
        up & (rsi.shift() < 50) & (rsi >= 50),
        ~up & (rsi.shift() > 50) & (rsi <= 50),
        None,
    )
    yield "Huo_GridTrading", None, None, None


def ledger(b, name, buy, sell, distance):
    cash, position, stop = 100000.0, 0, None
    fills, equity = [], []
    rejected = 0
    queue = []
    grids = set()
    levels = ((b.Close.clip(90, 110) - 90) // 2).astype(int)
    for i, (op, close) in enumerate(zip(b.Open, b.Close, strict=True)):
        for qty in queue:
            cost = abs(qty) * op * 0.0005
            if cash - qty * op - cost < 0:
                rejected += 1
                continue
            cash -= qty * op + cost
            position += qty
            fills.append([i, qty, op, cost, "Market"])
        equity.append(cash + position * close)
        queue = []
        if name == "Huo_GridTrading":
            if i:
                a, z = levels[i - 1], levels[i]
                if a > z:
                    added = set(range(z, a)) - grids
                    grids.update(added)
                    queue = [11] * len(added)
                elif position >= 11:
                    removed = set(range(a, z)) & grids
                    grids.difference_update(removed)
                    queue = [-11] * len(removed)
        elif position:
            if sell[i] or (stop is not None and close < stop):
                queue = [-position]
                stop = None
            elif distance is not None:
                stop = max(stop, close - distance[i])
        elif buy[i]:
            qty = 1
            if name == "Solano_TrendStrength":
                qty = int(cash / (1.001 * close))
            if distance is not None:
                stop = close - distance[i]
                if name == "Huo_TurtleTrading":
                    qty = int(0.02 * cash / distance[i])
            if qty:
                queue = [qty]
    return fills, equity, rejected


class UserRuleTests(unittest.TestCase):
    def test_provenance(self):
        from import_user_rules import PROJECTS

        pinned = {rev: (h, author) for _, rev, h, author in PROJECTS.values()}
        rows = [
            r
            for r in oss_catalog.load()["entries"]
            if r["sourceUrl"].split("/blob/")[1].split("/")[0] in pinned
        ]
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({r["fingerprint"] for r in rows}), 14)
        for row in rows:
            h, author = pinned[row["sourceUrl"].split("/blob/")[1].split("/")[0]]
            self.assertEqual(row["author"], author)
            self.assertEqual(row["sourceFiles"]["LICENSE"], h)
            self.assertEqual(row["license"], "MIT")
            self.assertIn("Permission is hereby granted", row["code"])
            self.assertIn(author, row["code"])
            self.assertIn(row["sourceUrl"], row["code"])

    @unittest.skipUnless(pd is not None, "vector reference requires pandas")
    def test_daily_orders(self):
        rows = {x["entry"]: x for x in oss_catalog.load()["entries"]}
        for mode in ("trend", "cycle", "shock"):
            request = market(mode, 768)
            bars = pd.read_csv(StringIO(request["prices"]))
            rules = list(reference(bars))
            self.assertEqual(len({r[0] for r in rules}), 14)
            for name, buy, sell, dist in rules:
                with self.subTest(mode=mode, name=name):
                    row = rows[name]
                    expected, equity, rejected = ledger(bars, name, buy, sell, dist)
                    check = row["prefixChecks"][mode]
                    self.assertEqual(
                        digest([(f[0], f[1] > 0) for f in expected]), check["directions"]
                    )
                    self.assertEqual(rejected, check["rejected"])
                    if not studio.local_available():
                        continue
                    result = run(row, request)
                    self.assertEqual(result["rejected"], rejected)
                    self.assertEqual(len(expected), len(result["fills"]))
                    for a, z in zip(expected, result["fills"], strict=True):
                        self.assertEqual(a[:3] + a[4:], z[:3] + z[4:])
                        self.assertAlmostEqual(a[3], z[3], places=7)
                    for a, z in zip(equity, result["equity"], strict=True):
                        self.assertAlmostEqual(a, z, delta=1e-6)
