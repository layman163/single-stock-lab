"""Independent daily signals, next-open execution and equity checks for round eleven."""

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


def candles(b):
    o, h, l, c = b.Open, b.High, b.Low, b.Close
    a, z = o.shift(), c.shift()
    x, y = o.shift(2), c.shift(2)
    top = b[["Open", "Close"]].max(axis=1)
    bottom = b[["Open", "Close"]].min(axis=1)
    body = top - bottom
    upper, lower = h - top, bottom - l
    inv = (upper >= 2 * body) & (lower < body)
    inside = (body < body.shift()) & (top <= top.shift()) & (bottom >= bottom.shift())
    star = body.shift() / (h - l).shift() < 0.3
    bull = [
        (lower >= 2 * body) & (upper < body),
        inv,
        (a > z) & (c > o) & (c >= a) & (o <= z),
        inside & (a > z),
        (a > z) & (c > o) & (o < l.shift()) & (2 * c > a + z),
        star & (x > y) & (h.shift() < l.shift(2)) & (c > o) & (2 * c > x + y),
        (x < y) & (a < z) & (o < c) & (y < z) & (z < c) & a.between(x, y) & o.between(a, z),
    ]
    bear = [
        inv & (z > y),
        (a < z) & (c < o) & (c <= a) & (o >= z),
        inside & (a < z),
        (a < z) & (c < o) & (o > h.shift()) & (2 * c < a + z),
        star & (x < y) & (l.shift() > h.shift(2)) & (c < o) & (2 * c < x + y),
        (x > y) & (a > z) & (o > c) & (y > z) & (z > c) & a.between(y, x) & o.between(z, a),
    ]
    return sum(bull) - sum(bear)


def advice(b):
    def flags(buy, sell):
        return buy.astype(int) - sell.astype(int)

    def smooth(x, minimum=1):
        return x.ewm(alpha=1 / 14, min_periods=minimum).mean()

    def mid(n):
        return (h.rolling(n).max() + l.rolling(n).min()) / 2

    c, h, l, v = b.Close, b.High, b.Low, b.Volume
    n = c.index.to_series() + 1
    mean = c.rolling(20).mean()
    diff = c.diff()
    gain = diff.clip(lower=0)
    loss = (-diff).clip(lower=0)
    yield (
        "AQT_VolumeHigh",
        flags(
            (c > c.shift().rolling(20).max()) & (v >= 1.2 * v.shift().rolling(20).mean()),
            c < c.rolling(5).mean(),
        ),
    )
    yield "AQT_UpperBand", flags(c > mean + 2 * c.rolling(20).std(ddof=0), c < mean)
    gap = c.rolling(12).mean() - c.rolling(26).mean()
    above = gap > gap.rolling(9).mean()
    yield "AQT_SimpleDif", above.astype(int).diff().where(n > 35, 0)
    rsi = 100 - 100 / (1 + gain.rolling(14).sum() / loss.rolling(14).sum())
    yield "AQT_SimpleStrength", flags(rsi <= 30, rsi >= 70)
    ma = c.shift(2).rolling(60).mean()
    yield "AQT_DelayedTrend", flags(c.shift() >= ma, c.shift() < ma).where(n % 20 == 0, 0)
    a = ((mid(9) + mid(26)) / 2).shift(26)
    cloud = mid(52).shift(26)
    gap = mid(9) - mid(26)
    yield (
        "AQT_CloudCross",
        flags(
            (gap > 0) & (gap.shift() <= 0) & (c > a) & (a > cloud),
            (gap < 0) & (gap.shift() >= 0) & (c < a) & (a < cloud),
        ),
    )
    month = pd.to_datetime(b.Date).dt.month
    yield "AQT_Seasonal", flags((month >= 11) | (month <= 3), month.between(5, 9))
    rank = c.pct_change().rolling(20).std().rolling(120).rank(pct=True)
    yield "AQT_VolRank", flags(rank < 0.2, rank > 0.8)
    yield "AQT_CandleVote", candles(b)
    up, down = h.diff(), -l.diff()
    pos = up.where((up > down) & (up > 0), 0)
    neg = down.where((down > up) & (down > 0), 0)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    plus, minus = [smooth(d, 14) / smooth(tr, 14) for d in (pos, neg)]
    trend = smooth(100 * (plus - minus).abs() / (plus + minus), 14) > 25
    ema = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    rsi = 100 - 100 / (1 + smooth(gain, 14) / smooth(loss, 14))
    band = c.rolling(20).std() * 2
    cheap = (c < mean - band) & (rsi < 30)
    rich = (c > mean + band) & (rsi > 70)
    flow = flags(diff > 0, diff < 0) * v
    obv = flow.cumsum()
    rel = obv - obv.rolling(20).mean()
    yield (
        "AQT_TrendVolume",
        flags(
            ((trend & (ema > 0)) | cheap) & (rel > 0) & ~rich,
            ((trend & (ema < 0)) | rich) & (rel < 0) & ~cheap,
        ),
    )
    macd = c.ewm(span=12).mean() - c.ewm(span=26).mean()
    signal = macd.ewm(span=9).mean()
    past = macd.shift(2).diff(6)
    yield (
        "PTS_DivergingMacd",
        flags((macd < 0) & (macd < signal) & (past > 0), (macd > 0) & (macd > signal) & (past < 0)),
    )
    raw = v.where(diff >= 0, -v).where(diff.notna())
    change = raw.mask(diff == 0, raw.shift()).cumsum().diff(5)
    yield "PTS_ObvDivergence", flags((c.diff(5) > 0) & (change < 0), (c.diff(5) < 0) & (change > 0))
    price = (h + l + c) / 3
    money = price * v
    inflow = money.where(price.diff() > 0, 0).rolling(14).sum()
    outflow = money.where(price.diff() < 0, 0).rolling(14).sum()
    mfi = 100 - 100 / (1 + inflow / outflow)
    past = mfi.shift(2).diff(7)
    yield (
        "PTS_FlowRecovery",
        flags(
            (mfi > 10) & (mfi.shift() <= 10) & (past > 0),
            (mfi < 90) & (mfi.shift() >= 90) & (past < 0),
        ),
    )
    zone = 100 * flow.ewm(span=14).mean() / v.ewm(span=14).mean()
    plus, minus = [smooth(d / tr.rolling(14).mean()) for d in (pos, neg)]
    adx = 100 * smooth((plus - minus).abs() / (plus + minus))
    mean = c.ewm(span=60).mean()
    past = zone.shift(2).diff(7)
    slope = c.shift(2).diff(7)
    yield (
        "PTS_VolumeZone",
        flags(
            (zone > -40) & (past > 0) & ((adx > 20) | (plus > minus)) & (c > mean) & (slope > 0),
            (zone < 40) & (past < 0) & ((adx < 20) | (minus > plus)) & (c < mean) & (slope < 0),
        ),
    )


def ledger(b, signals, name):
    cash = 100000.0
    quantity = 0
    fills = []
    equity = []
    directional = name in {
        "AQT_CandleVote",
        "AQT_CloudCross",
        "AQT_TrendVolume",
        "AQT_VolRank",
        "AQT_Seasonal",
    }
    size = 1 if directional or name.startswith("PTS_") else 100
    for i, (opening, closing, signal) in enumerate(
        zip(b.Open, b.Close, signals.shift(fill_value=0), strict=True)
    ):
        target = quantity
        if signal > 0:
            target = size
        elif signal < 0:
            target = -1 if directional else 0
        change = target - quantity
        if change:
            fee = abs(change) * opening * 0.0005
            cash -= change * opening + fee
            quantity += change
            fills.append([i, change, opening, round(fee, 8), "Market"])
        equity.append(cash + quantity * closing)
    return fills, equity


class ResearchTests(unittest.TestCase):
    def test_sources(self):
        from import_research_signals import SOURCES

        rows = [r for r in oss_catalog.load()["entries"] if r["framework"] in SOURCES]
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({r["fingerprint"] for r in rows}), 14)
        self.assertEqual(len({r["sourceSha256"] for r in rows}), 14)
        for row in rows:
            owner, rev, lic, sha = SOURCES[row["framework"]]
            self.assertEqual(row["author"], owner)
            self.assertEqual(row["license"], lic)
            self.assertEqual(row["sourceFiles"]["LICENSE"], sha)
            self.assertIn(rev, row["sourceUrl"])
            self.assertIn(row["sourceUrl"], row["code"])
            self.assertIn(
                "Permission is hereby granted" if lic == "MIT" else "Apache License 2.0",
                row["code"],
            )

    @unittest.skipUnless(pd is not None, "vector reference requires pandas")
    def test_replays(self):
        rows = {x["entry"]: x for x in oss_catalog.load()["entries"]}
        for mode in ("trend", "cycle", "shock"):
            request = market(mode, 768)
            bars = pd.read_csv(StringIO(request["prices"]))
            for name, signals in advice(bars):
                with self.subTest(mode=mode, name=name):
                    row = rows[name]
                    expected, equity = ledger(bars, signals, name)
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
