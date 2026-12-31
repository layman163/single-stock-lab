"""Independent vector reference for the Gekko and quantstrat daily advice ports."""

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


def seeded(x, n):
    x = x.dropna().copy()
    x.iloc[n - 1] = x.iloc[:n].mean()
    return x.iloc[n - 1 :].ewm(span=n, adjust=False).mean()


def advice(b):
    c = b.Close

    def smooth(series, n):
        return series.ewm(span=n, adjust=False).mean()

    def flags(buy, sell):
        return pd.Series(0, index=c.index).mask(sell, -1).mask(buy, 1).where(c.index >= 24, 0)

    def thresholds(x, v):
        return flags(x < -v, x > v)

    def flip(x):
        return (x != x.shift()).cumsum()

    def confirmed(x, n):
        return x.where(x.groupby(flip(x)).cumcount() == n - 1, 0)

    s = smooth(c, 21)
    yield "Gekko_DEMA", thresholds(2 * s - smooth(s, 21) - c.rolling(21).mean(), 0.025)
    p = 100 * (smooth(c, 12) / smooth(c, 26) - 1)
    h = p - smooth(p, 9)
    # Neutral bars are absent from PPO's count but interrupt StochRSI streaks.
    sig = thresholds(-h, 0.025)
    yield "Gekko_PPO", confirmed(sig[sig != 0], 2).reindex(c.index, fill_value=0)
    t = 100 * smooth(smooth(c.diff(), 25), 13) / smooth(smooth(c.diff().abs(), 25), 13)
    yield "Gekko_TSI", thresholds(t, 25)
    yield "Gekko_varPPO", thresholds(t, 25 - 120 * h)
    fast, mid, slow = (c.rolling(n, min_periods=1).mean() for n in (7, 25, 99))
    yield "Gekko_TMA", flags((fast > mid) & (mid > slow), (fast - mid) * (mid - slow) < 0)
    typical = (b.High + b.Low + c) / 3
    window = typical.rolling(90)
    deviation = window.apply(lambda x: abs(x - x.mean()).mean(), raw=True)
    value = (typical - window.mean()) / (0.015 * deviation)
    yield "Gekko_CCI", flags(value <= -100, value >= 100)

    # Wilder alpha 1/3 needs span 5 after the first 3 changes.
    def wilder(x):
        x = x.dropna().copy()
        x.iloc[2] = x.iloc[:3].mean()
        return x.iloc[2:].ewm(alpha=1 / 3, adjust=False).mean()

    up = wilder(c.diff().clip(lower=0))
    down = wilder(-c.diff().clip(upper=0))
    r = (100 * up / (up + down)).reindex(c.index).fillna(0)
    lo = r.rolling(3).min()
    osc = (r - lo) / (r.rolling(3).max() - lo)
    yield "Gekko_StochRSI", confirmed(flags(osc < 0.2, osc > 0.8), 3)
    prev = c.shift(fill_value=0)
    low = b.Low.where(b.Low < prev, prev)
    width = b.High.where(b.High > prev, prev) - low

    def ratio(n):
        return (c - low).rolling(n, min_periods=1).sum() / width.rolling(n, min_periods=1).sum()

    uo = (4 * ratio(7) + 2 * ratio(14) + ratio(28)) / 7
    yield "Gekko_UO", flags(uo < 0.3, uo > 0.7)
    signal = seeded(100 * (seeded(c, 12) / seeded(c, 26) - 1), 9).reindex(c.index)
    yield (
        "Quantstrat_SignalZero",
        flags((signal > 0) & (signal.shift() <= 0), (signal < 0) & (signal.shift() >= 0)),
    )


def ledger(b, signals, quantstrat):
    cash = 100000.0
    quantity = 0
    fills = []
    equity = []
    for i, (opening, closing, signal) in enumerate(
        zip(b.Open, b.Close, signals.shift(fill_value=0), strict=True)
    ):
        change = (
            (100 if quantstrat else int(quantity == 0))
            if signal > 0
            else -quantity
            if signal < 0
            else 0
        )
        if change:
            fee = abs(change) * opening * 0.0005
            cash -= change * opening + fee
            quantity += change
            fills.append([i, change, opening, round(fee, 8), "Market"])
        equity.append(cash + quantity * closing)
    return fills, equity


class AdviceTests(unittest.TestCase):
    def test_licenses(self):
        rows = [
            x for x in oss_catalog.load()["entries"] if x["framework"] in ("Gekko", "quantstrat")
        ]
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertIn(row["author"], row["code"])
            self.assertIn(row["sourceUrl"], row["code"])
            if row["framework"] == "Gekko":
                self.assertIn("Permission is hereby granted", row["code"])
                self.assertIn("2014-2017 Mike van Rossum", row["code"])
                self.assertEqual(
                    row["sourceFiles"]["LICENSE"],
                    "6ead04e170c9d6325009cb6bb1e747031ec75658ca4d30a49d953753efa8d8e5",
                )
            else:
                self.assertEqual(row["license"], "GPL-3.0-only")
                self.assertIn("2009-2012", row["code"])

    @unittest.skipUnless(pd is not None, "vector reference requires pandas")
    def test_replays(self):
        rows = {x["entry"]: x for x in oss_catalog.load()["entries"]}
        for mode in ("trend", "cycle", "shock"):
            request = market(mode, 768)
            bars = pd.read_csv(StringIO(request["prices"]))
            for name, signals in advice(bars):
                with self.subTest(mode=mode, name=name):
                    row = rows[name]
                    expected, equity = ledger(bars, signals, name.startswith("Quantstrat"))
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
