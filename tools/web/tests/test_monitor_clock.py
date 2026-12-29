"""Offline exchange clock checks. No provider, storage, or scheduler calls."""

from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monitor_clock as clock


def utc(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


def labels(currency, timeframe, day):
    ends = clock.session_closes(currency, timeframe, date.fromisoformat(day))
    return [end.strftime("%H:%M") for end in ends]


class MonitorClockTests(unittest.TestCase):
    def test_complete_market_sessions(self):
        frames = ("1Min", "5Min", "15Min", "30Min", "1Hour", "1Day")
        for currency, counts in {
            "USD": [390, 78, 26, 13, 7, 1],
            "CNY": [238, 48, 16, 8, 4, 1],
            "HKD": [330, 66, 22, 11, 6, 1],
        }.items():
            with self.subTest(currency=currency):
                day = date(2026, 12, 29)
                self.assertFalse(clock.calendar_note(currency, day))
                opening, closing = clock.regular_hours(currency)
                self.assertEqual(opening, "09:30")
                for frame, count in zip(frames, counts):
                    ends = clock.session_closes(currency, frame, day)
                    self.assertEqual(len(ends), count)
                    self.assertEqual(ends[-1].strftime("%H:%M"), closing)
                    self.assertEqual([x.date() for x in ends], [day] * count)
                    self.assertTrue(all(x.tzinfo == clock.zone(currency) for x in ends))

    def test_auctions_breaks_and_short_bars(self):
        day = "2024-11-27"
        self.assertEqual(labels("CNY", "1Min", day)[-3:], ["14:56", "14:57", "15:00"])
        self.assertEqual(labels("CNY", "1Hour", day), ["10:30", "11:30", "14:00", "15:00"])
        self.assertEqual(
            labels("HKD", "1Hour", day), ["10:30", "11:30", "12:00", "14:00", "15:00", "16:00"]
        )
        self.assertEqual(
            labels("USD", "1Hour", day),
            ["10:30", "11:30", "12:30", "13:30", "14:30", "15:30", "16:00"],
        )
        for currency, start in [("CNY", "03:30:05"), ("HKD", "04:00:05")]:
            now = utc(f"{day} {start}")
            self.assertEqual(
                clock.next_check(currency, "5Min", now, 0, "", ""), utc(day + " 05:05:05")
            )
            self.assertIsNone(
                clock.next_check(currency, "5Min", now, 0, "12:05", "12:59", day, day)
            )

    def test_exchange_holidays_and_half_days(self):
        for currency, closed in (
            ("USD", "2024-11-28"),
            ("CNY", "2024-10-01"),
            ("HKD", "2024-12-25"),
            ("CNY", "2024-11-30"),
        ):
            self.assertEqual(labels(currency, "1Day", closed), [])
        self.assertEqual(labels("USD", "1Hour", "2024-11-29"), ["10:30", "11:30", "12:30", "13:00"])
        self.assertEqual(labels("HKD", "1Hour", "2024-12-24"), ["10:30", "11:30", "12:00"])
        self.assertEqual(
            clock.next_check("USD", "1Day", utc("2024-11-27 23:59"), 30, "", ""),
            utc("2024-11-29 18:30:05"),
        )
        self.assertEqual(
            clock.next_check("HKD", "1Day", utc("2024-12-24 00:00"), 30, "", ""),
            utc("2024-12-24 04:30:05"),
        )
        self.assertEqual(
            clock.next_check("USD", "1Day", utc("2024-11-27 23:59"), 30, "15:00", "16:00"),
            utc("2024-12-02 21:30:05"),
        )

    def test_dst_in_both_directions_and_non_utc_input(self):
        for now, due in (
            ("2024-03-08 21:30", "2024-03-11 13:35:05"),
            ("2024-11-01 20:30", "2024-11-04 14:35:05"),
        ):
            local = utc(now).astimezone(clock.zone("CNY"))
            result = clock.next_check("USD", "5Min", local, 0, "", "")
            self.assertEqual(result, utc(due))
            self.assertIs(result.tzinfo, timezone.utc)

    def test_inclusive_exchange_time_and_exclusive_utc_trigger(self):
        day = "2024-12-02"

        def check(now):
            return clock.next_check("USD", "15Min", now, 15, "10:00", "10:00", day, day)

        expected = utc(day + " 15:15:05")
        self.assertEqual(check(expected - timedelta(microseconds=1)), expected)
        self.assertIsNone(check(expected))
        self.assertIsNone(check(expected + timedelta(hours=1)))
        self.assertEqual(
            clock.next_check("USD", "1Hour", utc(day + " 21:15"), 15, "16:00", "16:00", day, day),
            utc(day + " 21:15:05"),
        )
        self.assertIsNone(
            clock.next_check("USD", "1Hour", utc(day + " 14:00"), 0, "09:30", "10:29", day, day)
        )

    def test_holiday_rollover_and_future_start_date(self):
        now = utc("2024-09-30 08:00")
        self.assertEqual(
            clock.next_check("CNY", "1Min", now, 0, "", ""), utc("2024-10-08 01:31:05")
        )
        self.assertEqual(
            clock.next_check("USD", "30Min", now, 0, "", "", "2026-12-25"),
            utc("2026-12-28 15:00:05"),
        )
        self.assertIsNone(
            clock.next_check("USD", "30Min", now, 0, "", "", "2026-12-25", "2026-12-27")
        )

    def test_missing_calendar_uses_weekday_sessions_and_discloses_it(self):
        with patch.object(clock, "_year", return_value=None):
            self.assertIn("日历不完整", clock.calendar_note("HKD", date(2027, 1, 4)))
            self.assertFalse(clock.session_hours("HKD", date(2027, 1, 3)))
            self.assertEqual(clock.session_hours("HKD", date(2027, 1, 4))[1], (time(13), time(16)))
            self.assertEqual(
                clock.next_check("HKD", "5Min", utc("2027-01-03 15:00"), 0, "", ""),
                utc("2027-01-04 01:35:05"),
            )

    def test_malformed_inputs(self):
        now = utc("2024-11-27 14:00")
        for args in [
            (now, 0, "10:15", "10:14"),
            (now, -1, "", ""),
            (now, 0, "99:00", ""),
            (now, 0, "0935", ""),
            (now.replace(tzinfo=None), 20, "", ""),
        ]:
            with self.assertRaises(ValueError):
                clock.next_check("USD", "5Min", *args)


if __name__ == "__main__":
    unittest.main()
