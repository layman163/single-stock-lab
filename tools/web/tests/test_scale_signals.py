"""Independent reference books for user-contributed order and advice rules."""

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


def orders(b):
    c = b.Close
    means = pd.concat([c.rolling(n).mean() for n in range(20, 201, 20)], axis=1)
    ema = [seeded(c, n, 2 / (n + 1)) for n in (8, 21, 55)]
    up = seeded(c.diff().clip(lower=0), 10, 0.1)
    down = seeded((-c.diff()).clip(lower=0), 10, 0.1)
    rsi = 100 - 100 / (1 + up / down)

    def moving(i, cash, position):
        if means.iloc[i, 9] < means.iloc[i, 4] < c[i]:
            return [int(cash / 2 / c[i])]
        return [-position] if c[i] < means.iloc[i, 4] else []

    tranches = []

    def strength(i, cash, position):
        if rsi[i] < 20 and len(tranches) < 4:
            fraction = (0.05, 0.15, 0.30, 0.50)[len(tranches)]
            tranches.append(int(cash * fraction / c[i]))
            return [tranches[-1]]
        if rsi[i] > 90:
            sell = sum(tranches)
            tranches.clear()
            return [-sell]
        return []

    held = 0
    flags = [0] * 10

    def ladder(i, cash, position):
        nonlocal held
        tickets = []
        if i >= 200:
            for j, m in enumerate(means.iloc[i]):
                side = 1 if c[i] > m else -1 if c[i] < m else 0
                if side and side != flags[j] and 0 <= held + side <= 10:
                    tickets.append(side)
                    flags[j] = side
                    held += side
        return tickets

    def stack(i, cash, position):
        a, m, z = (x[i] for x in ema)
        return [1] if a > m > z and not position else [-1] if m < z and position else []

    return {
        "Namuan_MovingScale": moving,
        "Namuan_StrengthScale": strength,
        "Namuan_Ladder": ladder,
        "Crypto49er_EmaStack": stack,
    }


def ledger(b, rule):
    cash = 100000.0
    position = 0
    fills = []
    equity = []
    for i, (op, close) in enumerate(zip(b.Open, b.Close, strict=True)):
        if i:
            for size in rule(i - 1, cash, position):
                if size:
                    fee = abs(size) * op * 0.0005
                    position += size
                    cash -= op * size + fee
                    fills.append([i, size, op, fee, "Market"])
        equity.append(cash + position * close)
    return fills, equity


class ScaleTests(unittest.TestCase):
    def test_license_and_config(self):
        from import_scale_signals import PROJECTS

        rows = [
            x
            for x in oss_catalog.load()["entries"]
            if x.get("framework") in ("trading-utils", "Gekko-Strategies")
        ]
        self.assertEqual(len(rows), 4)
        for r in rows:
            repo, rev, license_hash = PROJECTS[r["author"]]
            self.assertIn(rev, r["sourceUrl"])
            self.assertEqual(r["sourceFiles"]["LICENSE"], license_hash)
            self.assertIn("Permission is hereby granted", r["code"])
            self.assertIn("Copyright (c)", r["code"])
            if repo == "Gekko-Strategies":
                self.assertIn("Fibonacci Trendlines.toml", r["sourceFiles"])

    @unittest.skipUnless(pd is not None, "vector reference requires pandas")
    def test_replays(self):
        rows = {x["entry"]: x for x in oss_catalog.load()["entries"]}
        for mode in ("trend", "cycle", "shock"):
            request = market(mode, 768)
            bars = pd.read_csv(StringIO(request["prices"]))
            for name, signals in orders(bars).items():
                with self.subTest(mode=mode, name=name):
                    row = rows[name]
                    expected, equity = ledger(bars, signals)
                    self.assertEqual(
                        digest([(f[0], f[1] > 0) for f in expected]),
                        row["prefixChecks"][mode]["directions"],
                    )
                    if not studio.local_available():
                        continue
                    result = run(row, request)
                    self.assertEqual(result["rejected"], 0)
                    self.assertEqual(len(expected), len(result["fills"]))
                    for a, b in zip(expected, result["fills"], strict=True):
                        self.assertEqual(a[:3] + a[4:], b[:3] + b[4:])
                        self.assertAlmostEqual(a[3], b[3], places=7)
                    for a, b in zip(equity, result["equity"], strict=True):
                        self.assertAlmostEqual(a, b, delta=0.000001)
