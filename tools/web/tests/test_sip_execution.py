"""Causal US execution on synthetic candles, with no network or live subscription."""

import csv
from datetime import datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.market import Bar, FIELDS
from stocklab.research import SCENARIOS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import execution_clock
import intraday
import server
from minute_store import PeriodError

FRIDAY = "2024-11-29"  # Simulated shortened session
MONDAY = "2024-12-02"
OPEN = MONDAY + " 09:30"
BASE = SCENARIOS["base"]


def sessions(*_):
    result = {}
    for day, end in [(FRIDAY, "13:00"), (MONDAY, "16:00")]:
        start = datetime.fromisoformat(day + "T09:30:00-05:00")
        result[start.date()] = (start, datetime.fromisoformat(day + "T" + end + ":00-05:00"))
    return result


def labels(minutes, count):
    return [
        (datetime.fromisoformat(OPEN) + timedelta(minutes=minutes * i)).strftime("%Y-%m-%d %H:%M")
        for i in range(count)
    ]


def candle(label, opening=100, close=100):
    return Bar(
        label[:10],
        opening,
        max(opening, close),
        min(opening, close),
        close,
        1000,
        1,
        0,
        "",
        False,
        close,
        1,
    )


class SIPExecutionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(execution_clock, "_sessions", sessions))
        self.runs = Path(self.enterContext(TemporaryDirectory())) / "reports"
        self.enterContext(patch.object(server, "RUNS", self.runs))
        self.source = "Alpaca SIP"
        self.feed = self.enterContext(
            patch.object(server.marketdata, "load", side_effect=self.daily)
        )
        self.minutes = self.enterContext(
            patch.object(
                server.minute_store, "load", side_effect=AssertionError("unexpected quote")
            )
        )

    def daily(self, body):
        prices = ",".join(FIELDS) + f"\nTEST,{MONDAY},100,108,100,108,10000,1,0,\n"
        quote = dict(symbol="TEST", currency="USD", provider=self.source, notes=[])
        return dict(body, prices=prices, start=MONDAY, end=MONDAY), quote, [MONDAY]

    def prepare_minutes(self, count, provider="Alpaca SIP"):
        rows = [
            (stamp, *([Decimal(100 + i)] * 4), 1000) for i, stamp in enumerate(labels(5, count))
        ]
        self.minutes.side_effect = None
        self.minutes.return_value = (rows, provider, "", "offline", True)
        return dict(ticker="TEST", timeframe="5Min", scenario="sip", rules=["hold"])

    def test_first_published_open_on_every_grid(self):
        expected = {1: "09:47", 5: "09:55", 15: "10:15", 30: "10:30", 60: "11:30"}
        for minutes, opening in expected.items():
            with self.subTest(minutes=minutes):
                times = labels(minutes, {1: 18, 5: 6, 15: 4, 30: 3, 60: 3}[minutes])
                clock = execution_clock.SIPSchedule(times, minutes)
                self.assertEqual(times[clock.destinations[0]], MONDAY + " " + opening)
                self.assertEqual(clock.destinations[-1], len(times))
                book = intraday.replay(
                    [candle(t) for t in times],
                    [1] + [0] * (len(times) - 1),
                    "hold",
                    1_000_000,
                    BASE,
                    schedule=clock,
                )
                (fill,) = book.fills
                self.assertEqual((fill.signal, times[fill.day]), (0, MONDAY + " " + opening))

    def test_no_interpolation_no_last_bar_fallback(self):
        times = labels(5, 5) + [MONDAY + " 10:10"]
        clock = execution_clock.SIPSchedule(times, 5)
        self.assertEqual(clock.destinations[0], 5)
        self.assertEqual(clock.destinations[3], 5)
        # 09:50 closes at 09:55 and becomes visible at 10:10:05, just too late.
        self.assertEqual(clock.destinations[4], 6)
        self.assertEqual(clock.visible[5], 3)
        book = intraday.replay(
            [candle(t) for t in times], [0, 0, 0, 0, 1, 1], "hold", 1_000_000, BASE, schedule=clock
        )
        self.assertFalse(book.fills)
        self.assertEqual(book.path[-1].equity, 1_000_000)

    def test_short_session_caps_partial_bar_and_carries_over_weekend(self):
        times = [FRIDAY + " 12:30", OPEN, MONDAY + " 10:30"]
        clock = execution_clock.SIPSchedule(times, 60)
        self.assertEqual(str(clock.closes[0]), FRIDAY + " 13:00:00")
        self.assertEqual(str(clock.available[0]), FRIDAY + " 13:15:05")
        self.assertEqual(clock.destinations, [1, 3, 3])
        with self.assertRaises(PeriodError):
            execution_clock.SIPSchedule([FRIDAY + " 13:00", OPEN], 5)

    def test_overnight_collision_respects_latest_action_and_cumulative_stage(self):
        times = [FRIDAY + " " + t for t in ("12:40", "12:45", "12:50", "12:55")] + [OPEN]
        clock = execution_clock.SIPSchedule(times, 5)
        bars = [candle(t) for t in times]
        self.assertEqual(clock.destinations, [4, 4, 4, 4, 5])

        def book(rule, states):
            return intraday.replay(bars, states, rule, 1_000_000, BASE, steps=8, schedule=clock)

        self.assertFalse(book("channel", [1, 1, -1, 0, 1]).fills)
        (buy,) = book("channel", [-1, 0, 1, 0, -1]).fills
        self.assertEqual((buy.signal, buy.day, buy.units), (2, 4, 99))
        # Four tranches out of eight are due, but there is just one execution.
        stage = book("stage", [1] * 5)
        self.assertEqual(stage.steps, 4)
        (release,) = stage.fills
        self.assertEqual((release.signal, release.day, release.units, release.fee), (3, 4, 49, 245))

    def test_target_revalues_old_shares_only_with_published_quote(self):
        times = labels(5, 6) + [MONDAY + " 10:05"]
        clock = execution_clock.SIPSchedule(times, 5)
        for hidden_close in (5, 100, 500):
            with self.subTest(hidden=hidden_close):
                bars = [
                    candle(t, close=c)
                    for t, c in zip(
                        times, [100, 125, 150, 100, 100, hidden_close, 100], strict=True
                    )
                ]
                book = intraday.replay(
                    bars, [0.5, 0.75, 0, 0, 0, 0, 0], "vol", 1_000_000, BASE, schedule=clock
                )
                # 10:00 is missing. At 10:05 the 09:35 target uses the 09:40
                # close (150), the latest published mark. Current cash 4997.50
                # plus 50 shares x 150 gives 12497.50. 75% means 62 shares.
                self.assertEqual(
                    [(f.signal, f.day, f.units) for f in book.fills], [(0, 5, 50), (1, 6, 12)]
                )
                self.assertEqual(book.path[5].exposure, 50 * hidden_close * 100)
                self.assertEqual(book.path[6].shares, 62)
                book.verify()

    def test_delayed_result_compares_native_baseline_and_exports_each_decision_time(self):
        body = self.prepare_minutes(9)
        run = server.run(body)
        base = server.run(dict(body, scenario="base"))
        delayed = run["meta"]["results"]["hold"]
        control = base["meta"]["results"]["hold"]
        self.assertEqual(delayed["next_open_ret"], control["ret"])
        self.assertEqual(delayed["next_open_orders"], control["orders"])
        self.assertLess(delayed["ret"], control["ret"])
        self.assertAlmostEqual(delayed["delay_effect"], delayed["ret"] - control["ret"])
        self.assertEqual(run["meta"]["assumptions"]["sip_lag_seconds"], 905)
        self.assertEqual(run["chart"], base["chart"])
        (fill,) = run["fills"]
        self.assertEqual(
            (fill["signal"], fill["available"], fill["day"], fill["price"]),
            (OPEN, MONDAY + " 09:50:05", MONDAY + " 09:55", 105),
        )
        self.assertEqual(base["fills"][0]["day"], MONDAY + " 09:35")
        self.assertNotIn("available", base["fills"][0])
        self.assertFalse((self.runs / base["id"] / "execution.csv").exists())
        folder = self.runs / run["id"]
        self.assertEqual(
            json.loads((folder / "summary.json").read_text(encoding="utf8")), run["meta"]
        )
        with (folder / "execution.csv").open(encoding="utf-8-sig", newline="") as stream:
            times = list(csv.DictReader(stream))
        self.assertEqual([row["bar_start"] for row in times], run["dates"])
        self.assertEqual(
            times[0],
            dict(
                bar_start=OPEN,
                bar_close=MONDAY + " 09:35:00",
                sip_available=fill["available"],
                first_eligible_open=fill["day"],
            ),
        )
        self.assertEqual(times[-1]["first_eligible_open"], "")
        with (folder / "fills.csv").open(encoding="utf-8-sig", newline="") as stream:
            (trade,) = csv.DictReader(stream)
        self.assertEqual((trade["signal"], trade["day"]), (OPEN, fill["day"]))

    def test_short_range_reports_no_eligible_execution(self):
        run = server.run(self.prepare_minutes(5))
        self.assertFalse(run["fills"])
        self.assertEqual(run["meta"]["results"]["hold"]["next_open_orders"], 1)
        self.assertTrue(
            any("SIP" in note and "区间" in note for note in run["meta"]["quote"]["notes"])
        )

    def test_reject_daily_asian_and_non_alpaca_requests(self):
        for request in [
            dict(ticker="TEST", timeframe="1Day"),
            dict(prices=None),
            dict(ticker="00700", timeframe="5Min"),
            dict(ticker="600519", timeframe="5Min"),
        ]:
            with self.subTest(request=request), self.assertRaisesRegex(server.Invalid, "SIP"):
                server.run(dict(request, scenario="sip"))
        self.feed.assert_not_called()
        for provider in ("Alpaca IEX", "fallback"):
            self.source = provider
            with self.subTest(provider=provider), self.assertRaisesRegex(server.Invalid, "SIP"):
                server.run(dict(ticker="TEST", timeframe="5Min", scenario="sip"))
        self.minutes.assert_not_called()

    def test_reject_iex_candles_even_when_daily_feed_is_sip(self):
        with self.assertRaisesRegex(server.Invalid, "SIP"):
            server.run(self.prepare_minutes(9, "Alpaca IEX"))

    def test_cache_warning_survives_daily_to_minute_conversion(self):
        def cached(body):
            values, quote, days = self.daily(body)
            quote["notes"] = [
                "SIP 覆盖全美交易所，使用延迟的已收盘日线。行情更新失败。本次使用本地历史。"
            ]
            return values, quote, days

        self.feed.side_effect = cached
        for scenario in ("base", "sip"):
            result = server.run(dict(self.prepare_minutes(9), scenario=scenario))
            notes = result["meta"]["quote"]["notes"]
            self.assertIn("行情更新失败", notes)
            self.assertIn("本次使用本地历史", notes)
            self.assertNotIn("已收盘日线", "".join(notes))
