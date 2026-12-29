"""Offline benchmark checks. Market providers and minute caches are fully mocked."""

from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import period_benchmark as bench

FIRST, SECOND, AFTER = "2026-12-17", "2026-12-18", "2026-12-21"
DAYS = [FIRST, SECOND]


def bar(stamp, price):
    return (stamp, *([Decimal(str(price))] * 4), 1000)


def daily(day, event=None, price=999):
    return (*bar(day, price), event or {})


def history(source="Alpaca SIP", event=None):
    items = [daily(FIRST), daily(SECOND, event), daily(AFTER, {"FHcontent": "每股分配200美元"})]
    return "benchmark", items, {}, source, "", "offline", True


def minutes(provider="Alpaca SIP"):
    return (
        [
            bar(FIRST + " 15:55", 100),
            bar(SECOND + " 09:30", 49),
            bar(SECOND + " 09:35", 50),
            bar(AFTER + " 09:30", 500),
        ],
        provider,
        "",
        "offline",
        True,
    )


class PeriodBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.daily = self.enterContext(
            patch.object(bench.marketdata, "history", return_value=history())
        )
        self.minute = self.enterContext(
            patch.object(bench.minute_store, "load", return_value=minutes())
        )
        self.enterContext(patch.object(bench.marketdata, "cutoff", return_value=AFTER))

    def test_cash_and_split_hit_once_with_no_daily_price_or_future_bar_leakage(self):
        self.daily.return_value = history(
            event={"FHcontent": "每股分配2美元", "hgcgContent": "每1股拆分成2股"}
        )
        data, ticker, provider, _ = bench.load("ANT", "USD", "5Min", DAYS)
        self.assertEqual((ticker, provider), ("SPY", "Alpaca SIP"))
        self.minute.assert_called_once_with("SPY", "USD", DAYS, "5Min", "Alpaca SIP")
        self.assertEqual(
            [t for t, _ in data], [FIRST + " 15:55", SECOND + " 09:30", SECOND + " 09:35"]
        )
        self.assertEqual([v for _, v in data[:2]], [100.0, 100.0])
        self.assertAlmostEqual(data[-1][1], 100 * 50 / 49)
        self.assertTrue(all(type(v) is float and v > 0 for _, v in data))
        self.daily.return_value[1][1] = daily(SECOND, self.daily.return_value[1][1][-1], price=3)
        self.assertEqual(bench.load("ANT", "USD", "5Min", DAYS)[0], data)

    def test_alternate_proxies_and_requested_timeframe(self):
        for ticker, currency, proxy, source in [
            ("SPY", "USD", "IVV", "Alpaca SIP"),
            ("SH000300", "CNY", "SH510300", "新浪财经"),
            ("HK02800", "HKD", "HK02833", "东方财富"),
        ]:
            with self.subTest(ticker=ticker):
                self.daily.return_value = history(source)
                self.minute.return_value = minutes(source)
                _, actual, _, _ = bench.load(ticker, currency, "1Hour", DAYS)
                self.assertEqual(actual, proxy)
                self.minute.assert_called_with(proxy, currency, DAYS, "1Hour", source)

    def test_cn_index_and_hk_price_only_fallback_are_disclosed(self):
        self.minute.return_value = minutes("新浪财经")
        data, key, provider, note = bench.load("SH600519", "CNY", "15Min", DAYS)
        self.assertEqual((key, provider), ("SH000300", "新浪财经"))
        self.assertEqual(data[-1][1], 50.0)
        self.assertIn("价格指数", note)
        self.daily.side_effect = bench.marketdata.QuoteError("unavailable")
        self.minute.return_value = minutes("东方财富")
        _, key, _, note = bench.load("HK00700", "HKD", "30Min", DAYS)
        self.assertEqual(key, "HK02800")
        self.assertIn("未计分红", note)

    def test_hong_kong_cash_uses_same_period_close(self):
        self.daily.return_value = history("腾讯财经", event={"FHcontent": "每股分配1港元"})
        self.minute.return_value = minutes("东方财富")
        data, _, _, note = bench.load("HK00700", "HKD", "5Min", DAYS)
        self.assertIn("腾讯财经", note)
        self.assertAlmostEqual(data[1][1], 50.0)
        self.assertAlmostEqual(data[2][1], 50 * 50 / 49)

    def test_us_rejects_unmatched_sources_and_missing_action_dates(self):
        for source in ("Alpaca IEX", "Stock Analysis"):
            self.daily.return_value = history(source)
            with self.assertRaises(bench.PeriodError):
                bench.load("ANT", "USD", "1Min", DAYS)
        self.daily.return_value = history()
        self.daily.return_value[1].pop(1)
        with self.assertRaises(bench.PeriodError):
            bench.load("ANT", "USD", "1Min", DAYS)

    def test_incomplete_or_invalid_bars_never_yield_a_stale_signal(self):
        a, b = bar(FIRST + " 15:55", 1), bar(SECOND + " 09:30", 1)
        for raw in ([], [a], [b, a], [a, b, b], [a, bar(SECOND + " 09:30", 0)]):
            self.minute.return_value = (raw, "Alpaca SIP", "", "offline", True)
            with self.assertRaises(bench.PeriodError):
                bench.load("ANT", "USD", "1Min", DAYS)
        self.minute.side_effect = OSError("internal exception")
        with self.assertRaises(bench.PeriodError) as exc:
            bench.load("ANT", "USD", "1Min", DAYS)
        self.assertNotIn("internal exception", str(exc.exception))

    def test_invalid_inputs_do_not_touch_providers(self):
        for currency, timeframe, days in [
            ("EUR", "5Min", DAYS),
            ("USD", "1Day", DAYS),
            ("USD", "5Min", []),
            ("USD", "5Min", DAYS[::-1]),
        ]:
            with self.assertRaises(bench.PeriodError):
                bench.load("AAPL", currency, timeframe, days)
        self.minute.assert_not_called()
        self.daily.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
