"""Offline tests for session filtering and native bar aggregation."""

from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alpaca_feed
import minute_feed


def bar(utc, price=10, volume=100):
    return dict(t=utc + ":00Z", o=price, h=price + 2, l=price - 1, c=price + 1, v=volume)


def page(*entries, token=None):
    return dict(symbol="ANT", bars=list(entries), next_page_token=token)


class MinuteTests(unittest.TestCase):
    def setUp(self):
        self.get = self.enterContext(patch.object(alpaca_feed, "_get"))
        self.clock = self.enterContext(patch.object(alpaca_feed, "_now"))
        self.clock.return_value = datetime(2024, 12, 5, 20, tzinfo=alpaca_feed._NY)

    def load(self, minutes, start="2024-11-27", last="2024-11-29", feed="sip"):
        return minute_feed.load("ANT", start, last, ("offline", "test"), feed, minutes)

    def test_pagination_holiday_and_early_close(self):
        self.get.side_effect = [
            page(
                bar("2024-11-27T14:29"),
                bar("2024-11-27T14:30"),
                bar("2024-11-27T20:59"),
                bar("2024-11-27T21:00"),
                token="next",
            ),
            page(
                bar("2024-11-28T15:00"),
                bar("2024-11-29T14:30"),
                bar("2024-11-29T17:59"),
                bar("2024-11-29T18:00"),
            ),
        ]
        rows = self.load(1)
        self.assertEqual(
            [r[0] for r in rows],
            ["2024-11-27 09:30", "2024-11-27 15:59", "2024-11-29 09:30", "2024-11-29 12:59"],
        )
        self.assertTrue(all(type(v) is Decimal for v in rows[0][1:5]))
        self.assertIs(type(rows[0][5]), int)
        path, query, _ = self.get.call_args_list[1].args
        self.assertEqual(path, "/v2/stocks/ANT/bars")
        self.assertEqual(query["page_token"], "next")
        self.assertEqual(query["start"], "2024-11-27T14:30:00Z")
        self.assertEqual(query["end"], "2024-11-29T17:59:59Z")
        self.assertEqual(query["adjustment"], "raw")

    def test_native_intervals_dst_and_no_upsampling(self):
        for minutes in [1, 5, 15, 30]:
            with self.subTest(minutes=minutes):
                self.get.return_value = page(bar("2024-03-08T14:30"), bar("2024-03-11T13:30"))
                rows = self.load(minutes, "2024-03-08", "2024-03-11", "iex")
                self.assertEqual([r[0] for r in rows], ["2024-03-08 09:30", "2024-03-11 09:30"])
                args = self.get.call_args.args[1]
                self.assertEqual(args["timeframe"], f"{minutes}Min")
                self.assertEqual(args["feed"], "iex")

    def test_hourly_aggregation_across_pages_and_final_short_bar(self):
        def generate(day, count):
            first = datetime.fromisoformat(day + "T14:30")
            return [
                bar(
                    (first + timedelta(minutes=30 * i)).isoformat(timespec="minutes"), i + 10, i + 1
                )
                for i in range(count)
            ]

        entries = generate("2024-11-27", 13) + generate("2024-11-29", 7)
        self.get.side_effect = [page(entries[0], token="second"), page(*entries[1:])]
        rows = self.load(60)
        self.assertEqual(len(rows), 7 + 4)
        self.assertEqual(rows[0], ("2024-11-27 09:30", 10, 13, 9, 12, 3))
        self.assertEqual(rows[6], ("2024-11-27 15:30", 22, 24, 21, 23, 13))
        self.assertEqual(rows[-1], ("2024-11-29 12:30", 16, 18, 15, 17, 7))
        self.assertEqual(self.get.call_args.args[1]["timeframe"], "30Min")

    def test_gap_never_crosses_hour(self):
        self.get.return_value = page(bar("2024-11-27T14:30"), bar("2024-11-27T15:30"))
        rows = self.load(60)
        self.assertEqual([r[0] for r in rows], ["2024-11-27 09:30", "2024-11-27 10:30"])
        self.assertEqual([r[-1] for r in rows], [100, 100])

    def test_only_completed_delayed_bars(self):
        self.clock.return_value = datetime(2024, 11, 27, 11, 5, tzinfo=alpaca_feed._NY)
        self.get.return_value = page(
            bar("2024-11-27T14:30"), bar("2024-11-27T15:00"), bar("2024-11-27T15:30")
        )
        self.assertEqual(len(self.load(60)), 1)
        self.assertEqual(self.get.call_args.args[1]["end"], "2024-11-27T15:49:54Z")
        self.assertEqual(len(self.load(30)), 2)
        self.assertEqual(len(self.load(30, feed="iex")), 3)

    def test_sip_exact_release_second_and_iex_independence(self):
        # The API uses UTC and an inclusive end. A returned incomplete bar must
        # never be released by the local filter before 10:15:05 New York time.
        day = "2024-11-27"
        self.get.return_value = page(bar(day + "T14:30"), bar(day + "T14:45"), bar(day + "T15:00"))
        for feed, clock, end, last in [
            ("sip", "10:15:04", "14:59:58", "09:30"),
            ("sip", "10:15:05", "14:59:59", "09:45"),
            ("iex", "10:00:00", "14:59:59", "09:45"),
        ]:
            with self.subTest(feed=feed, clock=clock):
                self.clock.return_value = datetime.fromisoformat(day + " " + clock).replace(
                    tzinfo=alpaca_feed._NY
                )
                rows = self.load(15, day, day, feed)
                self.assertEqual(rows[-1][0], day + " " + last)
                query = self.get.call_args.args[1]
                self.assertEqual(query["feed"], feed)
                self.assertEqual(query["end"], day + "T" + end + "Z")

    def test_invalid_input_and_closed_dates(self):
        for minutes in [0, True, 10, 60.0, "5"]:
            with self.assertRaises(alpaca_feed.AlpacaError):
                self.load(minutes)
        with self.assertRaises(alpaca_feed.AlpacaError) as exc:
            self.load(1, "2024-11-28", "2024-11-28")
        self.assertEqual(exc.exception.kind, "empty")
        self.get.assert_not_called()

    def test_invalid_bars_and_upstream_errors(self):
        item = bar("2024-11-27T14:30")
        for value in (
            page(item, item),
            page(dict(item, l=99)),
            page(dict(item, v=1.2)),
            page(dict(item, t="2024-11-27T14:30")),
            dict(page(item), symbol="OTHER"),
        ):
            self.get.return_value = value
            with self.assertRaises(alpaca_feed.AlpacaError) as exc:
                self.load(1)
            self.assertEqual(exc.exception.kind, "data")
        self.get.side_effect = alpaca_feed.AlpacaError("rate")
        with self.assertRaises(alpaca_feed.AlpacaError) as exc:
            self.load(1)
        self.assertEqual(exc.exception.kind, "rate")


if __name__ == "__main__":
    unittest.main(verbosity=2)
