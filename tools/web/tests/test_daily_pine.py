"""Round five intake, independent signals and broker contract."""

import sys
import unittest
from pathlib import Path
from statistics import linear_regression

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import oss_catalog
from pine_daily import daily
from verify_causal_ports import market, run, studio


class DailyRules(unittest.TestCase):
    def test_existing_family_keys_keep_both_ids(self):
        entries = {r["entry"]: r for r in oss_catalog.load()["entries"]}
        for name, other in [
            ("Pine_AHxkEMXm", "Pine_FMZ_DipBracket"),
            ("Pine_7GmXKfig", "Pine_FMZ_TwoVotes"),
        ]:
            pair = [entries[name], entries[other]]
            self.assertNotEqual(pair[0]["id"], pair[1]["id"])
            self.assertEqual(oss_catalog.distinct(pair)["total"], 1)
            self.assertEqual(
                oss_catalog.distinct([pair[0], dict(pair[1], code="pass")])["total"], 2
            )

    def test_invalid_graphs(self):
        for expr in (
            "close[-1]",
            "request.security(close)",
            'time("15")',
            "timestamp(2020,1,1,9,30)",
            "ta.linreg(close,20,-1)",
            "open>high ? ta.ema(close,3) : 0",
            '__import__("os")',
        ):
            source = (
                '//@version=5\nstrategy("test")\nx='
                + expr
                + '\nif x>0\n    strategy.entry("x",strategy.long)\nif x<0\n    strategy.close("x")'
            )
            with self.subTest(expr=expr), self.assertRaises((SyntaxError, ValueError)):
                daily(source)

    def test_only_post_fill_fixed_exit(self):
        source = '//@version=5\nstrategy("test")\nif close>open\n    strategy.entry("x",strategy.short)\nif strategy.position_size < 0\n    strategy.exit("cover","x",stop=strategy.position_avg_price*1.1,limit=strategy.position_avg_price*0.9)'
        self.assertTrue(daily(source)[-1])
        for change in (
            source.replace(" < 0", " > 0"),
            source.replace("strategy.position_avg_price", "close"),
            source.replace('"cover","x"', '"cover","unknown"'),
            source.replace("if strategy.position_size < 0", "if close>open"),
        ):
            with self.assertRaises(ValueError):
                daily(change)


@unittest.skipUnless(studio.local_available(), "Requires isolated Studio")
class DailyReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["entry"]: r for r in oss_catalog.load()["entries"]}

    def test_short_opening_priority(self):
        row = self.rows["Pine_FMZ_SqueezeShort"]
        data = market("trend", 768)
        day, _, price, *_ = run(row, data)["fills"][0]
        lines = data["prices"].splitlines()
        for scale, expected, kind in [
            (0.98, 0.98, "Limit"),
            (1.04, 1.04, "Stop"),
            (1, 1.025, "Stop"),
        ]:
            bar = lines[day + 2].split(",")
            bar[2:6] = [str(price * x) for x in (scale, 1.06, 0.95, 1)]
            lines[day + 2] = ",".join(bar)
            data["prices"] = "\n".join(lines)
            cover = run(row, data)["fills"][1]
            self.assertEqual(
                (cover[0], cover[2], cover[4]), (day + 1, round(price * expected, 8), kind)
            )

    def test_short_cover_stop_limit_and_gap(self):
        data = market("trend", 768)
        result = run(self.rows["Pine_FMZ_SqueezeShort"], data)
        bars = [list(map(float, l.split(",")[2:6])) for l in data["prices"].splitlines()[1:]]
        kinds = set()
        for buy, cover in zip(result["fills"][::2], result["fills"][1::2], strict=False):
            self.assertEqual((buy[1], cover[1]), (-1, 1))
            upper, lower = buy[2] * 1.025, buy[2] * 0.996
            for i in range(buy[0] + 1, len(bars)):
                op, hi, lo, _ = bars[i]
                if op <= lower:
                    wanted = (i, op, "Limit")
                    break
                if hi >= upper:
                    wanted = (i, round(max(op, upper), 8), "Stop")
                    break
                if lo <= lower:
                    wanted = (i, round(min(op, lower), 8), "Limit")
                    break
            else:
                self.fail("Unexpected cover")
            self.assertEqual((cover[0], cover[2], cover[4]), wanted)
            kinds.add(cover[4])
        self.assertEqual(kinds, {"Stop", "Limit"})
        self.assertEqual(result["cancelled"], len(result["fills"]) // 2)

    def test_regression_against_ols(self):
        data = market("cycle", 513)
        bars = [list(map(float, l.split(",")[2:6])) for l in data["prices"].splitlines()[1:]]

        def fit(v, n, offset):
            x = v[-n:]
            if len(x) < n or None in x:
                return None
            slope, intercept = linear_regression(range(n), x)
            return intercept + slope * (n - 1 - offset)

        top, bottom, fast, slow, prices = [], [], [], [], []
        held = False
        expected = []
        for i, (_, high, low, price) in enumerate(bars[:-1]):
            prices.append(price)
            if i < 4:
                continue
            top.append(high + max(x[1] for x in bars[i - 4 : i + 1]))
            bottom.append(low + min(x[2] for x in bars[i - 4 : i + 1]))
            fast.append(fit(top, 23, 1))
            slow.append(fit(bottom, 75, 1))
            if fit(slow, 23, 6) is None:
                continue
            bullish = (
                fast[-1] > fit(fast, 23, 6)
                and slow[-1] > fit(slow, 23, 6)
                and fit(prices, 3, 1) > fit(prices, 75, 5)
            )
            if held != bullish:
                expected.append((i + 1, 1 if bullish else -1))
                held = bullish
        self.assertTrue(expected)
        result = run(self.rows["Pine_FMZ_RegressionTrend"], data)
        self.assertEqual([(f[0], f[1]) for f in result["fills"]], expected)
