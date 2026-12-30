"""Backtest charts must display the same bar-close decisions as the simulated books."""

from datetime import date, timedelta
from decimal import Decimal
from importlib.util import find_spec
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.demo import generate
from stocklab.market import FIELDS, read_market
from stocklab.rules import signals

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
import strategy_params
import technical


def prices(closes):
    lines = [",".join(FIELDS)]
    for i, x in enumerate(closes):
        day = date(2024, 1, 27) + timedelta(days=i)
        lines.append(f"TEST,{day},{x + 1},{x + 2},{x - 1},{x},1000,1,0,")
    return "\n".join(lines)


def by_slot(result):
    return {row["slot"]: row for row in result["chart"]["rows"]}


class SignalChartTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.runs = self.root / "runs"
        self.enterContext(patch.object(server, "RUNS", self.runs))
        self.fetch = self.enterContext(
            patch.object(server.marketdata, "load", side_effect=AssertionError("unexpected quote"))
        )

    def test_ohlc_and_decisions_include_unfilled_and_last_signal(self):
        req = dict(
            prices=prices([10, 12, 13, 12, 12, 14]),
            rules=["ma200", "rsi"],
            strategy_params={"ma200": {"period": 2}, "rsi": {"period": 2, "buy": 20, "sell": 80}},
        )
        run = server.run(req)
        self.assertEqual(run["chart"]["candles"][0], [11, 10, 9, 12])
        self.assertEqual(run["chart"]["candles"][-1], [15, 14, 13, 16])
        self.assertEqual(by_slot(run)["ma200"]["codes"], ".++--+")
        self.assertEqual(by_slot(run)["rsi"]["codes"], "..-00-")
        self.assertEqual(set(by_slot(run)), {"ma200", "rsi"})
        delayed = server.run(dict(req, scenario="lag"))
        no_cash = server.run(dict(req, capital=1))
        self.assertEqual(run["chart"], delayed["chart"])
        self.assertEqual(run["chart"], no_cash["chart"])
        self.assertFalse(no_cash["fills"])
        first = next(f for f in delayed["fills"] if f["rule"] == "ma200")
        self.assertEqual((first["signal"], first["day"]), (run["dates"][1], run["dates"][3]))
        self.assertFalse((self.runs / run["id"] / "chart.json").exists())
        self.assertNotIn("chart", run["meta"])

    def test_prefix_warmup_and_no_lookahead(self):
        req = dict(
            prices=prices([10, 12, 13, 11, 15, 16, 18, 1000, 3]),
            rules=["ma200", "channel"],
            strategy_params={"ma200": {"period": 3}, "channel": {"entry": 5, "exit": 2}},
        )
        entire = server.run(req)
        short = server.run(dict(req, start="2024-01-29", end="2024-02-02"))
        self.assertEqual(short["dates"], entire["dates"][2:7])
        self.assertEqual(short["chart"]["candles"], entire["chart"]["candles"][2:7])
        for key, row in by_slot(short).items():
            self.assertEqual(row["codes"], by_slot(entire)[key]["codes"][2:7])
        self.assertEqual(by_slot(short)["channel"]["codes"], "0-0++")
        self.assertEqual(by_slot(short)["ma200"]["codes"][0], "+")

    def test_only_identical_combo_members_are_deduplicated(self):
        members = [
            dict(rule="ma200", params={"period": 2}),
            dict(rule="rsi", params={"period": 2}),
        ]
        params = {
            "combo1": dict(name="测试", method="all", members=members),
            "rsi": dict(period=2),
            "ma200": dict(period=3),
        }
        csv = prices([10, 11, 12, 13, 12, 11])
        result = server.run(dict(prices=csv, rules=list(params), strategy_params=params))
        rows = by_slot(result)
        self.assertEqual(len(result["chart"]["rows"]), 3)
        self.assertEqual(set(rows), {"combo1.ma200", "ma200", "rsi"})
        self.assertEqual(rows["combo1.ma200"]["codes"], ".+++--")
        self.assertEqual(rows["ma200"]["codes"], "..++--")

    def test_undecided_periods_and_non_directional_books(self):
        params = {
            "month": dict(samples=2, mode="bars", interval=2),
            "mom": dict(steps=1, mode="bars", interval=3),
            "w75": {},
            "vol": {},
            "core": {},
        }
        csv = prices([10, 11, 12, 13, 9, 8, 7])
        result = server.run(dict(prices=csv, rules=list(params), strategy_params=params))
        self.assertEqual(set(by_slot(result)), {"month", "mom"})
        self.assertEqual(by_slot(result)["month"]["codes"], "..+.-.-")
        self.assertEqual(by_slot(result)["mom"]["codes"], "...+..-")

    def test_default_references_never_create_other_accounts(self):
        result = server.run({})
        rows = by_slot(result)
        self.assertEqual(set(rows), {"ma200", "rsi", "macd"})
        self.assertEqual(set(result["curves"]), set(strategy_params.DEFAULT_RULES))
        self.assertEqual({r["rule"] for r in rows.values() if r["reference"]}, {"macd", "rsi"})
        events = result["chart"]["actions"]
        self.assertEqual(events[str(result["dates"].index("2023-05-15"))], [2, 0])
        self.assertEqual(events[str(result["dates"].index("2024-03-14"))], [1, 0.75])
        full = server.run({"rules": ["all"]})
        for key, row in rows.items():
            self.assertEqual(row["codes"], by_slot(full)[key]["codes"])
        self.assertEqual(set(by_slot(full)), strategy_params.DIRECTIONAL)
        for row in by_slot(full).values():
            self.assertEqual(len(row["codes"]), len(full["dates"]))
            self.assertFalse(row["reference"])

    @unittest.skipUnless(find_spec("pandas"), "optional price cross-check")
    def test_chart_prices_and_actions_reproduce_total_return_with_pandas(self):
        import pandas as pd

        source = self.root / "sample"
        generate(source)
        _, bars = read_market(source / "DEMO.csv")
        result = server.run(dict(start=bars[0].day))
        chart = result["chart"]
        # Reconstruct the index independently from the same data a browser sees.
        frame = pd.DataFrame(chart["candles"], columns=["open", "close", "low", "high"])
        frame[["split", "dividend"]] = pd.DataFrame(
            [chart["actions"].get(str(i), [1, 0]) for i in frame.index]
        )
        gross = (frame.close + frame.dividend) * frame.split / frame.close.shift()
        levels = 100 * gross.fillna(1).cumprod()
        self.assertEqual(result["dates"], [bar.day for bar in bars])
        for level, bar in zip(levels, bars, strict=True):
            self.assertAlmostEqual(level, bar.tr, places=9)

    @unittest.skipUnless(find_spec("talib"), "optional TA-Lib")
    def test_talib_combo_uses_the_members_own_parameters(self):
        macd = dict(fast=5, slow=12, signal=3)
        members = [dict(rule="macd", params=macd), dict(rule="rsi", params={})]
        combo = dict(name="两个指标", method="all", members=members)
        req = dict(start="2021-01-04", rules=["combo1"], strategy_params={"combo1": combo})
        selected = server.run(dict(req, indicators="talib"))
        same = server.run(
            dict(req, rules=["macd", "rsi"], strategy_params={"macd": macd}, indicators="talib")
        )
        old = server.run(req)
        for rule in ("macd", "rsi"):
            with self.subTest(rule=rule):
                member = by_slot(selected)["combo1." + rule]
                self.assertEqual(member["codes"], by_slot(same)[rule]["codes"])
                self.assertFalse(member["reference"])
        self.assertNotEqual(by_slot(old)["combo1.macd"]["codes"], by_slot(same)["macd"]["codes"])

    def test_minute_chart_uses_local_timestamps_and_exact_bars(self):
        dates = ["2024-01-29", "2024-01-30"]
        labels = [dates[0] + " 15:55"] + [dates[1] + " " + t for t in ("09:30", "09:35", "09:40")]
        raw = [
            (stamp, Decimal(v), Decimal(v + 2), Decimal(v - 1), Decimal(v + 1), 100)
            for stamp, v in zip(labels, [9, 10, 12, 8], strict=True)
        ]
        quote = dict(currency="USD", symbol="TEST", provider="Alpaca SIP", notes=[])
        self.fetch.side_effect = lambda body: (
            dict(body, prices=prices([9, 9, 10, 9]), start=dates[-1], end=dates[-1]),
            quote.copy(),
            ["2024-01-27", "2024-01-28", *dates],
        )
        req = dict(
            ticker="TEST", timeframe="5Min", rules=["ma200", "rsi"],
            strategy_params={"ma200": {"period": 2}, "rsi": {"period": 2}},
        )
        with patch.object(
            server.minute_store, "load", return_value=(raw, "Alpaca SIP", "", "offline", True)
        ):
            result = server.run(req)
            if find_spec("talib"):
                other = server.run(dict(req, indicators="talib"))
                self.assertEqual(other["chart"], result["chart"])
                self.assertIn("TA-Lib", other["meta"]["libraries"])
        self.assertEqual(result["dates"], labels[1:])
        self.assertEqual(
            result["chart"]["candles"], [[10, 11, 9, 12], [12, 13, 11, 14], [8, 9, 7, 10]]
        )
        self.assertEqual(by_slot(result)["ma200"]["codes"], "++-")
        self.assertEqual(by_slot(result)["rsi"]["codes"][0], ".")

    def test_invalid_or_unavailable_engine_fails_before_network(self):
        for key in ["other", True, {}, None]:
            with self.subTest(key=key), self.assertRaisesRegex(server.Invalid, "指标"):
                server.run(dict(ticker="TEST", indicators=key))
        with patch.object(server, "talib_modules", side_effect=RuntimeError("missing")):
            with self.assertRaisesRegex(server.Invalid, "TA-Lib"):
                server.run(dict(ticker="TEST", indicators="talib"))
        self.fetch.assert_not_called()
        self.assertFalse(self.runs.exists())

    @unittest.skipUnless(find_spec("talib"), "optional TA-Lib")
    def test_talib_default_matches_existing_cli_and_custom_windows_are_prefix_stable(self):
        source = self.root / "sample"
        generate(source)
        _, bars = read_market(source / "DEMO.csv")
        rules = ["ma200", "macd", "cross", "band", "channel", "rsi", "pullback"]
        run = server.run(dict(rules=rules, indicators="talib", start=bars[0].day))
        self.assertEqual(run["meta"]["indicators"], "talib")
        self.assertIn("TA-Lib", run["meta"]["libraries"])
        saved = json.loads((self.runs / run["id"] / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(run["meta"], saved)
        for key in rules:
            with self.subTest(key=key):
                expected = signals(bars, key, indicators="talib")
                actual = by_slot(run)[key]["codes"]
                self.assertEqual([{"+": 1, "-": -1}.get(c, 0) for c in actual], expected)
        overrides = {
            "ma200": dict(period=3), "macd": dict(fast=3, slow=7, signal=4),
            "cross": dict(fast=5, slow=20), "band": dict(period=12, multiplier=1.5),
            "channel": dict(entry=5, exit=12), "rsi": dict(period=5, buy=25, sell=70),
            "pullback": dict(long=15, short=4, rsi_period=3, buy=30),
        }
        for key, params in overrides.items():
            with self.subTest(key=key):
                prefix = technical.signals(bars[:100], key, params, indicators="talib")
                longer = technical.signals(bars[:150], key, params, indicators="talib")
                self.assertEqual(prefix, longer[:100])
                self.assertNotEqual(prefix, signals(bars[:100], key, indicators="talib"))


if __name__ == "__main__":
    unittest.main()
