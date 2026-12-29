"""Isolate each strategy's sampling interval and warm-up on the same ticker."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import csv
import math
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stocklab.market import FIELDS
import marketdata
import server


class StrategyClockTest(unittest.TestCase):
    def test_daily_benchmark_selection_is_local_to_market(self):
        request = dict(timeframe="5Min", rules=["all"])
        self.assertTrue(
            marketdata.daily_benchmark(
                dict(
                    request,
                    strategy_params={"market": {"mode": "calendar"}, "w50": {"mode": "bars"}},
                )
            )
        )
        self.assertFalse(
            marketdata.daily_benchmark(
                dict(
                    request, strategy_mode="calendar", strategy_params={"market": {"mode": "bars"}}
                )
            )
        )
        self.assertTrue(
            marketdata.daily_benchmark(
                dict(request, timeframe="1Day", strategy_params={"market": {"mode": "bars"}})
            )
        )

    def test_longer_history_and_different_clocks_leave_other_curves_untouched(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(server, "RUNS", root / "reports"))
        days = [(date(2024, 1, 1) + timedelta(days=i)).isoformat() for i in range(140)]
        daily = (
            ",".join(FIELDS) + "\n" + "".join(f"TEST,{d},100,100,100,100,1000,1,0,\n" for d in days)
        )

        def source(body):
            return (
                dict(body, prices=daily, start=days[-20], end=days[-1]),
                dict(currency="USD", provider="Alpaca SIP", notes=[], symbol="TEST"),
                days,
            )

        def series(symbol, currency, requested, timeframe, provider):
            rows = []
            for d in requested:
                for j in range(7):
                    i = days.index(d) * 7 + j
                    v = Decimal(str(round(100 + 5 * math.sin(i / 13) + 0.01 * i, 4)))
                    rows.append((d + f" {9 + j:02}:30", v, v, v, v, 500))
            return rows, provider, "", "offline", True

        self.enterContext(patch.object(server.marketdata, "load", side_effect=source))
        self.enterContext(patch.object(server.minute_store, "load", side_effect=series))
        body = dict(
            ticker="TEST",
            timeframe="1Hour",
            rules=["hold", "w50", "w75", "vol", "macd", "rsi", "ma200"],
        )
        a = server.run(body)
        b = server.run(
            dict(
                body,
                strategy_params={
                    "ma200": {"period": 478},
                    "w50": {"interval": 4},
                    "w75": {"mode": "calendar"},
                },
            )
        )
        self.assertGreater(b["meta"]["warmup_bars"], a["meta"]["warmup_bars"])
        self.assertEqual(b["meta"]["strategy_mode"], "mixed")
        for name in ["hold", "vol", "macd", "rsi"]:
            self.assertEqual(a["curves"][name], b["curves"][name])
            self.assertEqual(a["meta"]["results"][name], b["meta"]["results"][name])
        for name in ["ma200", "w50", "w75"]:
            self.assertNotEqual(a["curves"][name], b["curves"][name])
        for f in b["fills"]:
            if f["rule"] == "w50":
                self.assertEqual(b["dates"].index(f["signal"]) % 4, 0)
        with (root / "reports" / b["id"] / "fills.csv").open(encoding="utf-8-sig") as fp:
            self.assertEqual(len(list(csv.DictReader(fp))), len(b["fills"]))
