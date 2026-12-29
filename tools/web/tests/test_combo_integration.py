"""Offline integration through web validation, daily worker, minute store and reports."""

import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.market import FIELDS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


def member(rule, weight=None, **params):
    item = dict(rule=rule, params=params)
    if weight is not None:
        item["weight"] = weight
    return item


def combo(name, method, *members, **params):
    return dict(name=name, method=method, members=list(members), **params)


def daily(symbol, closes, days=None):
    if days is None:
        days = [(date(2024, 1, 2) + timedelta(days=i)).isoformat() for i in range(len(closes))]
    records = [f"{symbol},{d},{v},{v},{v},{v},1000,1,0," for d, v in zip(days, closes, strict=True)]
    return "\n".join([",".join(FIELDS), *records])


def fills(result, key):
    return [f for f in result["fills"] if f["rule"] == key]


def trades(result, key):
    index = {stamp: i for i, stamp in enumerate(result["dates"])}
    return [(index[f["signal"]], index[f["day"]]) for f in fills(result, key)]


class ComboIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "reports"
        self.enterContext(patch.object(server, "RUNS", self.root))
        for target in (server.marketdata, server.minute_store, server.intraday.period_benchmark):
            self.enterContext(patch.object(target, "load", side_effect=AssertionError("network")))

    def rows(self, result, filename):
        with (self.root / result["id"] / filename).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def check_round_trip(self, request):
        result = server.run(request)
        meta = result["meta"]
        summary = self.root / result["id"] / "summary.json"
        self.assertEqual(json.loads(summary.read_text(encoding="utf8")), meta)
        keys = {"hold", *request["rules"]}
        for collection in (meta["strategy_params"], meta["results"], result["curves"]):
            self.assertEqual(set(collection), keys)
        self.assertEqual({row["rule"] for row in self.rows(result, "daily.csv")}, keys)
        self.assertEqual(len(self.rows(result, "fills.csv")), len(result["fills"]))
        self.assertTrue(all(f["leg"] == f["rule"] for f in result["fills"]))
        # Reconstitute the simulation from its full, validated parameters.
        repeated = server.run(dict(request, strategy_params=meta["strategy_params"]))
        for key in ("meta", "curves", "fills", "dates"):
            self.assertEqual(result[key], repeated[key])
        return result

    def test_daily_csv_signal_carry_next_open_delay_and_cycles(self):
        # Index 3 is the first channel high. At 4 the MA exits but the
        # channel is exactly at its prior low and holds until index 5.
        params = {
            key: combo(
                method, method, member("ma200", period=2), member("channel", entry=3, exit=2)
            )
            for key, method in (("combo1", "all"), ("combo2", "any"))
        }
        request = dict(
            prices=daily("TEST", [100, 101, 102, 103, 102, 101, 100, 99]),
            rules=list(params),
            strategy_params=params,
        )
        for scenario, delay in (("base", 1), ("lag", 2)):
            with self.subTest(scenario=scenario):
                result = self.check_round_trip(dict(request, scenario=scenario))
                self.assertEqual(trades(result, "hold"), [(0, delay)])
                for key, exit_index in (("combo1", 4), ("combo2", 5)):
                    expected = [(3, 3 + delay), (exit_index, exit_index + delay)]
                    self.assertEqual(trades(result, key), expected)
                    entry, exit_ = fills(result, key)
                    self.assertGreater(entry["units"], 0)
                    self.assertEqual(entry["units"], -exit_["units"])
                    (cycle,) = [r for r in self.rows(result, "cycles.csv") if r["rule"] == key]
                    self.assertEqual(
                        (cycle["opened"], cycle["closed"]), (entry["day"], exit_["day"])
                    )
                    stats = result["meta"]["results"][key]
                    self.assertEqual(stats["closed_pnl_usd"], int(cycle["pnl"]) / 100)
                    self.assertLess(stats["closed_pnl_usd"], 0)

    def test_weighted_single_account_with_independent_passive_allocation(self):
        blend = combo(
            "加权", "weighted", member("hold", 60, allocation=50), member("ma200", 40, period=2)
        )
        result = server.run(
            dict(
                prices=daily("TEST", [100, 101, 102, 103, 102, 101, 100]),
                rules=["combo1"],
                strategy_params={"combo1": blend},
            )
        )
        # 60% * 50% + 40% * 100% = 70%. The two members share one trade.
        self.assertEqual(trades(result, "combo1"), [(1, 2), (4, 5)])
        entry, trim = fills(result, "combo1")
        self.assertEqual((entry["units"], trim["units"]), (69, -40))
        # One fee per net instruction at 5 bp, rounded to cents.
        self.assertEqual((entry["fee"], trim["fee"]), (3.52, 2.02))
        self.assertEqual(result["meta"]["results"]["combo1"]["fee_usd"], 5.54)
        self.assertEqual(result["meta"]["results"]["combo1"]["end_shares"], 29)
        self.assertEqual(result["meta"]["combination_status"]["combo1"]["target"], 0.3)
        self.assertEqual(result["meta"]["strategy_params"]["hold"], dict(allocation=100))
        self.assertEqual(fills(result, "hold")[0]["units"], 98)

    def test_demo_with_all_six_new_indicators_and_separate_comparisons(self):
        params = {
            "combo1": combo("趋势确认", "all", member("supertrend"), member("adx")),
            "combo2": combo("反弹", "any", member("stochastic"), member("cci")),
            "combo3": combo(
                "量价",
                "vote",
                member("ma200", period=12),
                member("macd"),
                member("cmf"),
                threshold=2,
            ),
            "combo4": combo("资金", "weighted", member("hold", 1), member("mfi", 3)),
        }
        result = self.check_round_trip(dict(rules=list(params), strategy_params=params))
        self.assertTrue(result["meta"]["demo"])
        self.assertTrue(fills(result, "combo3"))
        independent = server.run(
            dict(
                rules=["hold", "ma200", "combo3"],
                strategy_params={"ma200": {"period": 70}, "combo3": params["combo3"]},
            )
        )
        for key in ("hold", "combo3"):
            self.assertEqual(result["curves"][key], independent["curves"][key])
            self.assertEqual(fills(result, key), fills(independent, key))

    def test_csv_market_is_required_even_when_only_a_nested_member(self):
        request = dict(
            rules=["combo1"],
            prices=daily("TEST", range(100, 108)),
            strategy_params={
                "combo1": combo(
                    "市场",
                    "all",
                    member("ma200", period=2),
                    member("market", mode="bars", samples=2, interval=2),
                )
            },
        )
        with self.assertRaisesRegex(server.Invalid, "基准 CSV"):
            server.run(request)
        up = server.run(dict(request, benchmark=daily("INDEX", range(100, 108))))
        down = server.run(dict(request, benchmark=daily("INDEX", range(108, 100, -1))))
        self.assertEqual(trades(up, "combo1"), [(2, 3)])
        self.assertEqual(trades(down, "combo1"), [])
        self.assertEqual(up["curves"]["hold"], down["curves"]["hold"])

    def setup_intraday(self, days, start=None):
        def source(body):
            data = dict(
                body,
                start=start or days[0],
                end=days[-1],
                prices=daily("TEST", range(100, 100 + len(days)), days),
            )
            if server.marketdata.daily_benchmark(body):
                data["benchmark"] = daily("INDEX", range(200, 200 + len(days)), days)
            return data, dict(symbol="TEST", currency="USD", provider="offline", notes=[]), days

        # Seven observations per session in each frame. Always index prices
        # against the full fixture so a longer warm-up cannot change the tape.
        def candles(requested, timeframe):
            for day in requested:
                first = datetime.fromisoformat(day + " 09:30")
                for j in range(7):
                    stamp = first + timedelta(minutes=j * server.minute_store.PERIODS[timeframe])
                    i = 7 * days.index(day) + j
                    yield stamp.strftime("%Y-%m-%d %H:%M"), i

        def stock(symbol, currency, requested, timeframe, provider):
            rows = []
            for stamp, i in candles(requested, timeframe):
                price = Decimal(i + 100)
                rows.append((stamp, price, price, price, price, 1000))
            return rows, provider, "", "offline", True

        def market(symbol, currency, timeframe, requested):
            values = [(t, 200 - abs(i - 8)) for t, i in candles(requested, timeframe)]
            return values, "INDEX", "offline", ""

        server.marketdata.load.side_effect = source
        server.minute_store.load.side_effect = stock
        return market

    def test_intraday_reports_replay_with_the_selected_classic_defaults(self):
        days = [(date(2024, 1, 1) + timedelta(days=i)).isoformat() for i in range(80)]
        self.setup_intraday(days)
        catalog = server.strategy_params.COMBINATION["intraday_classics"]
        for frame in server.minute_store.PERIODS:
            with self.subTest(timeframe=frame):
                recipes = catalog[frame]
                result = self.check_round_trip(
                    dict(ticker="TEST", timeframe=frame, rules=list(recipes))
                )
                meta = result["meta"]
                self.assertEqual(meta["timeframe"], frame)
                self.assertEqual(set(meta["combination_status"]), set(recipes))
                for key, recipe in recipes.items():
                    self.assertEqual(meta["strategy_params"][key], recipe)

    def test_five_intraday_periods_share_prices_but_not_market_clocks(self):
        market = self.setup_intraday(["2024-01-02", "2024-01-03", "2024-01-04"])
        lookup = server.intraday.period_benchmark.load
        lookup.side_effect = market
        params = {
            key: combo(
                "市场" + str(n),
                "all",
                member("ma200", period=2),
                member("market", samples=2, interval=n),
            )
            for key, n in (("combo1", 2), ("combo2", 4))
        }
        for tf in ("1Min", "5Min", "15Min", "30Min", "1Hour"):
            with self.subTest(timeframe=tf):
                lookup.reset_mock()
                result = server.run(
                    dict(ticker="TEST", timeframe=tf, rules=list(params), strategy_params=params)
                )
                lookup.assert_called_once()
                self.assertEqual(result["meta"]["strategy_mode"], "mixed")
                self.assertEqual(result["meta"]["benchmark"], "INDEX")
                self.assertEqual(set(result["curves"]), {"hold", *params})
                self.assertEqual(trades(result, "combo1"), [(2, 3), (10, 11)])
                self.assertEqual(trades(result, "combo2"), [(4, 5), (12, 13)])
                series = self.rows(result, "benchmark.csv")
                self.assertEqual([b["bar_start"] for b in series], result["dates"])

    def test_month_end_market_waits_for_last_intraday_close(self):
        self.setup_intraday(["2024-01-31", "2024-02-29", "2024-03-01"])
        rule = combo(
            "月末", "all", member("ma200", period=2), member("market", mode="calendar", samples=2)
        )
        result = server.run(
            dict(
                ticker="TEST", timeframe="1Hour", rules=["combo1"], strategy_params={"combo1": rule}
            )
        )
        self.assertEqual(trades(result, "combo1"), [(13, 14)])
        self.assertEqual(
            result["meta"]["combination_status"]["combo1"]["first_ready"], "2024-02-29 15:30"
        )
        server.intraday.period_benchmark.load.assert_not_called()

    def test_warmup_is_independent_and_short_histories_do_not_trade(self):
        days = [(date(2024, 1, 1) + timedelta(days=i)).isoformat() for i in range(100)]
        self.setup_intraday(days, start=days[-8])
        small = combo("快", "all", member("ma200", period=2), member("mom", interval=3, steps=2))
        long = combo("慢", "any", member("ma200", period=480), member("mom", interval=150, steps=5))
        request = dict(ticker="TEST", timeframe="1Hour")
        original = server.run(dict(request, rules=["combo1"], strategy_params={"combo1": small}))
        pair = server.run(
            dict(
                request,
                rules=["combo1", "combo2"],
                strategy_params={"combo1": small, "combo2": long},
            )
        )
        self.assertGreater(pair["meta"]["warmup_bars"], original["meta"]["warmup_bars"])
        self.assertEqual(pair["curves"]["combo1"], original["curves"]["combo1"])
        self.assertEqual(trades(pair, "combo1"), [(0, 1)])
        self.assertEqual(trades(pair, "combo2"), [])
        status = pair["meta"]["combination_status"]["combo2"]
        self.assertIsNone(status["first_ready"])
        self.assertEqual(status["waiting"], ["mom"])


if __name__ == "__main__":
    unittest.main()
