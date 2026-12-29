"""Offline monitoring data tests. Never open a broker connection or post alerts."""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor_feed as feed
import strategy_params
from minute_store import PeriodError


def utc(local, currency="USD"):
    return (
        datetime.fromisoformat(local).replace(tzinfo=feed.zone(currency)).astimezone(timezone.utc)
    )


def candle(label, value=20):
    return (label, *([Decimal(value)] * 4), 1000)


def record(label, value=20):
    return dict(day=label + ":00", open=value, high=value, low=value, close=value, volume=100)


def params(tf="30Min", rules=("ma200",), custom=None):
    return strategy_params.resolve(dict(timeframe=tf, strategy_params=custom or {}), rules)


class MonitorDataTests(unittest.TestCase):
    def setUp(self):
        # The monitor is not allowed to save a partial day as historical bars.
        self.enterContext(patch("minute_store.load", side_effect=AssertionError("minute store")))
        self.enterContext(
            patch.object(feed.marketdata, "history", side_effect=AssertionError("network"))
        )
        self.enterContext(
            patch.object(feed.alpaca_feed, "_get", side_effect=AssertionError("network"))
        )
        self.enterContext(patch.object(feed, "_profile", return_value=(None, "sip")))
        self.enterContext(patch.object(feed, "_us_actions", return_value=({}, {})))

    def stub_minutes(self, records):
        def rows(symbol, first, final, *_):
            return [c for c in records if first <= c[0][:10] <= final]

        return self.enterContext(patch.object(feed, "_us_rows", side_effect=rows))

    def stub_daily(self, dates):
        def days(symbol, currency, cutoff, index, source, _):
            # Include an extra future day to prove the caller rechecks cutoff.
            return [(*candle(d), {}) for d in dates], {}, "offline", ""

        return self.enterContext(patch.object(feed, "_daily_source", side_effect=days))

    def test_split_and_cash_booked_only_once(self):
        rows = [
            candle("2026-12-28 15:30", 100),
            candle("2026-12-29 09:30", 49),
            candle("2026-12-29 10:00", 49),
        ]
        ends = ["2026-12-28 16:00", "2026-12-29 10:00", "2026-12-29 10:30"]
        actions = {"2026-12-29": dict(hgcgContent="每1股拆分成2股", FHcontent="每股分配2美元")}
        bars = feed._convert(rows, ends, "USD", actions, {}, [])
        self.assertEqual([b.tr for b in bars], [100.0] * 3)
        self.assertEqual([(b.split, b.dividend) for b in bars], [(1, 0), (2, 1), (1, 0)])

    def test_sip_delay_iex_override_and_no_open_bar(self):
        self.stub_minutes(
            [
                candle("2026-12-28 15:30"),
                candle("2026-12-29 09:30"),
                candle("2026-12-29 10:00"),
                candle("2026-12-29 16:30"),
            ]
        )
        with patch.object(feed.alpaca_local, "_report") as report:
            for mode, clock, stamp, lag in [
                (None, "10:15:04", "2026-12-28 16:00", 15),
                (None, "10:15:05", "2026-12-29 10:00", 15),
                ("sip", "10:15:04", "2026-12-28 16:00", 15),
                ("sip", "10:15:05", "2026-12-29 10:00", 15),
                ("iex", "09:59:59", "2026-12-28 16:00", 0),
                ("iex", "10:00:00", "2026-12-29 10:00", 0),
                ("iex", "10:30:00", "2026-12-29 10:30", 0),
            ]:
                with self.subTest(mode=mode, clock=clock):
                    s = feed.get_series("MSTR", "30Min", params(), utc("2026-12-29 " + clock), mode)
                    self.assertEqual(s["ends"][-1], stamp)
                    self.assertEqual(s["delay"], lag)
                    self.assertEqual(s["provider"], "Alpaca " + (mode or "sip").upper())
            report.assert_not_called()

    def test_daily_close_respects_shortened_session_and_buffer(self):
        self.stub_daily(["2026-12-23", "2026-12-24", "2026-12-28"])
        for clock, stamp in [("13:29", "2026-12-23 16:00"), ("13:30", "2026-12-24 13:00")]:
            s = feed.get_series("MSTR", "1Day", params("1Day"), utc("2026-12-24 " + clock), "iex")
            self.assertEqual(s["ends"][-1], stamp)
            self.assertEqual(s["daily"], s["bars"])
            self.assertEqual(s["delay"], 30)

    def test_month_end_waits_for_daily_confirmation(self):
        self.stub_daily(["2024-11-27", "2024-11-29"])
        self.stub_minutes(
            [candle("2024-11-27 15:30"), candle("2024-11-29 11:30"), candle("2024-11-29 12:30")]
        )
        p = params("1Hour", ("month",), {"month": {"mode": "calendar"}})
        s = feed.get_series("MSTR", "1Hour", p, utc("2024-11-29 13:12"), "iex")
        self.assertTrue(s["pending_daily"])
        self.assertEqual(s["ends"][-1], "2024-11-29 12:30")
        self.assertFalse(s["bars"][-1].month_end)
        s = feed.get_series("MSTR", "1Hour", p, utc("2024-11-29 13:31"), "iex")
        self.assertFalse(s["pending_daily"])
        self.assertEqual(s["ends"][-1], "2024-11-29 13:00")
        self.assertTrue(s["bars"][-1].month_end)
        self.assertTrue(s["daily"][-1].month_end)
        self.assertEqual(sum(b.month_end for b in s["bars"]), 1)

    def test_reference_uses_exact_same_period_other_ticker(self):
        fetch = self.stub_minutes([candle("2026-12-28 15:30"), candle("2026-12-29 09:30")])
        s = feed.get_series(
            "SPY", "30Min", params(rules=["market"]), utc("2026-12-29 10:05"), "iex"
        )
        self.assertEqual({call.args[0] for call in fetch.call_args_list}, {"SPY", "IVV"})
        self.assertEqual([x[0] for x in s["reference"]], s["labels"])
        self.assertEqual(s["reference"][-1][1], 100)

    def test_hk_partial_hour_does_not_cross_lunch(self):
        recs = [
            record("2026-12-29 " + s)
            for s in ["10:00", "10:30", "11:00", "11:30", "12:00", "13:30", "14:00"]
        ]
        rows = feed._asia_rows(
            recs, "HKD", utc("2026-12-29 13:58", "HKD").astimezone(feed.zone("HKD")), 30, 60
        )
        self.assertEqual(
            [(r[0][11:], end[11:]) for r, end in rows],
            [("09:30", "10:30"), ("10:30", "11:30"), ("11:30", "12:00")],
        )
        self.assertEqual([r[5] for r, _ in rows], [200, 200, 100])

    def test_china_auction_and_active_session(self):
        self.stub_daily(["2026-12-28"])
        recs = [record("2026-12-29 " + s) for s in ["14:56", "14:57", "14:58", "15:00"]]
        with (
            patch.object(feed.asia_minutes, "_fetch", return_value=recs),
            patch.object(feed, "_asia_event", return_value=({}, "")),
        ):
            for clock, stamp in [("14:59", "14:57"), ("15:00", "15:00")]:
                s = feed.get_series(
                    "600519", "1Min", params("1Min"), utc("2026-12-29 " + clock, "CNY"), "iex"
                )
                self.assertEqual(s["ends"][-1], "2026-12-29 " + stamp)
                self.assertEqual(s["provider"], "新浪财经")
                self.assertNotIn("2026-12-29 14:58", s["ends"])
            self.assertEqual(s["labels"][-1], "2026-12-29 14:57")

    def test_gap_in_asian_candles_and_invalid_inputs(self):
        with self.assertRaises(PeriodError):
            feed._asia_rows(
                [record("2026-12-29 10:00"), record("2026-12-29 11:00")],
                "CNY",
                datetime.fromisoformat("2026-12-29 15:00"),
                30,
                30,
            )
        for sym, tf, now, mode in [
            ("AAPL", "2Min", utc("2026-12-29 15:00"), None),
            ("AAPL", "1Day", datetime(2026, 1, 1), None),
            ("AAPL", "1Min", utc("2026-12-29 15:00"), "invalid"),
        ]:
            with self.assertRaises(PeriodError):
                feed.get_series(sym, tf, {}, now, mode)

    def test_long_configurable_lookbacks(self):
        self.assertEqual(feed._lookback(params()), 512)
        self.assertGreater(
            feed._lookback(params(rules=["mom"], custom={"mom": {"steps": 60, "interval": 252}})),
            15120,
        )
        self.assertGreater(
            feed._lookback(params(rules=["macd"], custom={"macd": {"slow": 500, "signal": 500}})),
            1000,
        )


if __name__ == "__main__":
    unittest.main()
