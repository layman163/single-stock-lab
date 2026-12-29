"""End-to-end monitor checks using a temporary store and synthetic closed bars.

The real calendar and signal engine run synchronously. No production watch,
network connection, operating system notification or wall-clock wait is needed.
"""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocklab.market import Bar
import monitor_service as monitor
from minute_store import PeriodError


DAY = "2024-11-27"  # New York, UTC-5, Wednesday before Thanksgiving


def utc(hms, day=DAY):
    return datetime.fromisoformat(day + " " + hms).replace(tzinfo=timezone.utc)


def fixture(closes, day=DAY, *, minutes=5):
    first = datetime.fromisoformat(day + " 09:30")
    times = [
        (first + timedelta(minutes=minutes * i)).strftime("%Y-%m-%d %H:%M")
        for i in range(len(closes) + 1)
    ]
    bars = [Bar(day, p, p, p, p, 10, 1, 0, "", False, p, 1) for p in closes]
    return dict(
        labels=times[:-1],
        ends=times[1:],
        bars=bars,
        reference=(),
        daily=[],
        notes=[],
        provider="offline",
        delay=0,
    )


class WatchServiceTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "isolated.sqlite"
        self.current = utc("14:40:15")
        self.fetch = Mock(return_value=fixture([100, 90]))
        self.send = Mock(return_value=True)
        self.status = self.enterContext(
            patch.object(monitor.alpaca_local, "status", return_value={"configured": True})
        )
        self.enterContext(
            patch.object(monitor, "desktop", side_effect=AssertionError("real desktop"))
        )
        self.open_service()
        self.addCleanup(lambda: self.service.close())

    def open_service(self):
        self.service = monitor.WatchService(
            self.path, fetch=self.fetch, send=self.send, now=lambda: self.current
        )

    def restart(self):
        self.service.close()
        self.open_service()

    def add(self, **options):
        data = dict(
            action="add",
            tickers=["mstr"],
            timeframe="5Min",
            feed="iex",
            strategy_params={"ma200": {"period": 2}},
        )
        data.update(options)
        return self.service.action(data)["items"]

    def work(self, key, *, copy=None):
        # Use the same worker entry point as the executor without racing a timer.
        job = deepcopy(self.service.jobs[key]) if copy is None else copy
        self.service.running.add(key)
        self.service._work(job)
        self.assertNotIn(key, self.service.running)
        return self.service.snapshot()

    def test_market_local_next_checks_and_atomic_duplicate_rejection(self):
        items = self.add(tickers=["mstr.US", "MSTR", "0700.hk", "600519"], feed="sip")
        by_ticker = {item["ticker"]: item for item in items}
        self.assertEqual(set(by_ticker), {"MSTR", "HK00700", "SH600519"})
        self.assertEqual(by_ticker["MSTR"]["due"], utc("15:00:05").timestamp())
        for name in ("HK00700", "SH600519"):
            self.assertEqual(by_ticker[name]["due"], utc("01:35:05", "2024-11-28").timestamp())
            self.assertEqual(by_ticker[name]["delay"], 0)
            self.assertFalse(by_ticker[name]["feed"])
        with self.assertRaises(PeriodError):
            self.add(tickers=["OTHER", "MSTR"], feed="sip")
        self.assertEqual(len(self.service.snapshot()["items"]), 3)
        self.fetch.assert_not_called()
        self.send.assert_not_called()

    def test_validation_before_any_fetch_or_commit(self):
        for invalid in [
            dict(tickers=["MSTR", "bad!"]),
            dict(strategy_params={}),
            dict(strategy_params={"rsi": {"buy": 70, "sell": 20}}),
            dict(begin="09:40"),
            dict(begin="09:50", finish="09:40"),
            dict(start_date="2024-11-28", end_date=DAY),
            dict(end_date="2024-11-26"),
            dict(start_date="2024-11-28", end_date="2024-11-28"),
            dict(feed="other"),
            dict(desktop=1),
            dict(timeframe="4Min"),
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(PeriodError):
                self.add(**invalid)
        self.status.return_value = {"configured": False}
        with self.assertRaises(PeriodError):
            self.add()
        self.assertEqual(self.service.snapshot()["items"], [])
        self.fetch.assert_not_called()

    def test_baseline_buy_sell_duplicate_and_restart(self):
        (job,) = self.add(desktop=True)
        key = job["id"]
        baseline = self.work(key)
        self.assertEqual(baseline["unread"], 0)
        self.assertEqual(baseline["items"][0]["last_end"], DAY + " 09:40")
        self.send.assert_not_called()
        self.current = utc("14:45:05")
        self.fetch.return_value = fixture([100, 90, 110])
        duplicate = deepcopy(self.service.jobs[key])
        first = self.work(key)
        (item,) = first["alerts"]
        self.assertEqual(
            (item["ticker"], item["rule"], item["side"], item["target"]),
            ("MSTR", "ma200", "buy", 100.0),
        )
        self.assertEqual(item["params"], {"period": 2})
        self.assertFalse(item["late"])
        self.assertIn("买入", self.send.call_args.args[1])
        self.assertEqual(self.work(key, copy=duplicate)["unread"], 1)
        self.send.assert_called_once()
        self.restart()
        self.assertEqual(self.work(key)["alerts"], first["alerts"])
        self.current = utc("14:50:05")
        self.fetch.return_value = fixture([100, 90, 110, 80])
        second = self.work(key)
        self.assertEqual([r["side"] for r in second["alerts"]], ["sell", "buy"])
        self.assertIn("卖出", self.send.call_args.args[1])
        self.assertEqual(self.send.call_count, 2)
        self.service.action({"action": "read", "through": item["seq"]})
        self.restart()
        final = self.service.snapshot()
        self.assertEqual(final["unread"], 1)
        self.assertEqual([r["seen"] for r in final["alerts"]], [False, True])

    def test_watch_isolation_and_same_close_notification_grouping(self):
        one, two = self.add(
            tickers=["MSTR", "TEST"],
            desktop=True,
            strategy_params={"hold": {"allocation": 50}, "ma200": {"period": 2}},
        )
        for job in (one, two):
            self.work(job["id"])
        self.current = utc("14:45:05")
        self.fetch.return_value = fixture([100, 90, 110])
        self.work(one["id"])
        self.send.assert_called_once()
        message = self.send.call_args.args[1]
        self.assertIn("买入持有", message)
        self.assertIn("均线", message)
        self.service.action(dict(action="desktop", id=two["id"], enabled=False))
        result = self.work(two["id"])
        self.send.assert_called_once()
        self.assertEqual(result["unread"], 4)
        self.assertEqual(
            {(a["ticker"], a["rule"]) for a in result["alerts"]},
            {(ticker, k) for ticker in ("MSTR", "TEST") for k in ("hold", "ma200")},
        )
        self.assertEqual(self.fetch.call_args.kwargs["feed"], "iex")
        self.assertNotIn("state", result["items"][0])
        self.assertNotIn("version", result["items"][0])

    def test_pause_resume_invalidates_inflight_work_without_replaying_paused_alerts(self):
        (job,) = self.add(desktop=True)
        key = job["id"]
        self.work(key)
        inflight = deepcopy(self.service.jobs[key])
        self.service.action(dict(action="pause", id=key))
        self.current = utc("14:46:00")
        self.fetch.return_value = fixture([100, 90, 110])
        paused = self.work(key, copy=inflight)
        self.assertEqual(paused["items"][0]["status"], "paused")
        self.assertIsNone(paused["items"][0]["check_at"])
        self.assertEqual(paused["alerts"], [])
        self.restart()
        with self.assertRaises(PeriodError):
            self.service.action(dict(action="check", id=key))
        self.service.action(dict(action="resume", id=key))
        self.assertFalse(self.work(key)["alerts"])
        self.send.assert_not_called()
        self.current = utc("14:50:05")
        self.fetch.return_value = fixture([100, 90, 110, 80])
        active = self.work(key)
        self.assertTrue(all(a["end"] > DAY + " 09:46" for a in active["alerts"]))
        inflight = deepcopy(self.service.jobs[key])
        self.service.action(dict(action="delete", id=key))
        self.current = utc("14:55:05")
        self.fetch.return_value = fixture([100, 90, 110, 80, 130])
        deleted = self.work(key, copy=inflight)
        self.assertFalse(deleted["items"])
        self.assertEqual(deleted["alerts"], active["alerts"])
        self.restart()
        self.assertEqual(self.service.snapshot()["items"], [])

    def test_paused_closes_do_not_consume_initial_capital_or_stage_budget(self):
        (job,) = self.add(strategy_params={"hold": {}, "stage": {"steps": 2, "interval": 1}})
        key = job["id"]
        self.work(key)
        self.service.action(dict(action="pause", id=key))
        self.current = utc("14:51")
        self.fetch.return_value = fixture([100, 90, 110, 80])
        self.service.action(dict(action="resume", id=key))
        self.assertFalse(self.work(key)["alerts"])
        self.restart()
        self.current = utc("14:55:05")
        self.fetch.return_value = fixture([100, 90, 110, 80, 120])
        result = self.work(key)
        self.assertEqual(
            {r["rule"]: r["target"] for r in result["alerts"]}, {"hold": 100.0, "stage": 50.0}
        )
        self.assertTrue(all(a["end"] == DAY + " 09:55" for a in result["alerts"]))

    def test_delayed_feed_inclusive_close_window_and_expiry(self):
        (job,) = self.add(
            feed="sip",
            begin="09:45",
            finish="09:45",
            end_date=DAY,
            strategy_params={"hold": {}},
            desktop=True,
        )
        key = job["id"]
        self.assertEqual(job["delay"], 15)
        self.assertEqual(job["due"], utc("15:00:05").timestamp())
        self.current = utc("15:00:05")
        self.fetch.return_value = fixture([100, 90, 110])
        snapshot = self.work(key)
        (entry,) = snapshot["alerts"]
        self.assertEqual((entry["end"], entry["late"], entry["delay"]), (DAY + " 09:45", False, 15))
        self.assertEqual(self.fetch.call_args.kwargs["feed"], "sip")
        self.send.assert_called_once()
        self.assertEqual(snapshot["items"][0]["status"], "done")
        self.assertIsNone(snapshot["items"][0]["check_at"])

    def test_sip_schedules_each_close_once_with_one_buffer(self):
        (job,) = self.add(
            feed="sip",
            timeframe="15Min",
            begin="10:00",
            finish="10:15",
            strategy_params={"hold": {}},
            end_date=DAY,
        )
        key = job["id"]
        self.assertEqual(job["due"], utc("15:15:05").timestamp())
        self.current = utc("15:15:04")
        self.fetch.return_value = fixture([100], minutes=15)
        before = self.work(key)
        self.assertEqual(before["alerts"], [])
        self.assertEqual(before["items"][0]["check_at"], utc("15:15:05").timestamp())
        self.current = utc("15:15:05")
        self.fetch.return_value = fixture([100, 116], minutes=15)
        after = self.work(key)
        (signal,) = after["alerts"]
        self.assertEqual(
            (signal["end"], signal["delay"], signal["late"]), (DAY + " 10:00", 15, False)
        )
        self.assertEqual(after["items"][0]["check_at"], utc("15:30:05").timestamp())
        self.assertEqual(self.work(key)["alerts"], after["alerts"])
        self.send.assert_not_called()

    def test_restart_migrates_legacy_sip_deadlines_without_rewriting_history(self):
        jobs = self.add(
            tickers=["MSTR", "LI"], feed="sip", timeframe="15Min", strategy_params={"hold": {}}
        )
        active, paused = [j["id"] for j in jobs]
        self.service.action(dict(action="pause", id=paused))
        # Recreate the database produced by the old version. First close
        # 09:45 ET was observed at 10:05:05, with the 10:00 ET close due next.
        with self.service.db:
            for job in list(self.service.jobs.values()):
                job.update(delay=20, due=utc("15:05:05").timestamp())
                self.service._put(job)
        self.current = utc("15:05:05")
        self.fetch.return_value = fixture([100], minutes=15)
        old = self.work(active)
        self.assertEqual(old["alerts"][0]["delay"], 20)
        self.assertEqual(self.service.jobs[active]["due"], utc("15:20:05").timestamp())
        positions = deepcopy(self.service.jobs[active]["state"])
        self.fetch.reset_mock()
        for restart in range(2):
            with self.subTest(restart=restart):
                self.restart()
                now = self.service.snapshot()
                jobs = {j["id"]: j for j in now["items"]}
                self.assertEqual(jobs[active]["delay"], 15)
                self.assertEqual(jobs[active]["due"], utc("15:15:05").timestamp())
                self.assertEqual(jobs[active]["check_at"], jobs[active]["due"])
                self.assertEqual(self.service.jobs[active]["state"], positions)
                self.assertEqual(jobs[paused]["status"], "paused")
                self.assertIsNone(jobs[paused]["check_at"])
                self.assertEqual(now["alerts"], old["alerts"])
        self.service.action(dict(action="resume", id=paused))
        self.assertEqual(self.service.jobs[paused]["delay"], 15)
        self.fetch.assert_not_called()
        self.send.assert_not_called()

    def test_future_start_holiday_and_no_launch_replay(self):
        (job,) = self.add(start_date="2024-11-28", desktop=True)
        self.assertEqual(job["check_at"], utc("14:35:05", "2024-11-29").timestamp())
        self.assertEqual(job["check_at"], job["due"])
        self.fetch.assert_not_called()
        self.send.assert_not_called()

    def test_old_signals_are_logged_but_do_not_pop_up(self):
        (job,) = self.add(desktop=True)
        self.work(job["id"])
        self.current = utc("15:00:05")
        self.fetch.return_value = fixture([100, 90, 110, 80])
        result = self.work(job["id"])
        self.assertEqual(len(result["alerts"]), 2)
        self.assertTrue(all(a["late"] for a in result["alerts"]))
        self.send.assert_not_called()

    def test_error_redaction_backoff_and_recovery(self):
        (job,) = self.add(desktop=True)
        key = job["id"]
        self.work(key)
        self.current = utc("14:45:05")
        self.fetch.side_effect = RuntimeError("untrusted upstream content")
        for seconds in (30, 60):
            result = self.work(key)
            item = result["items"][0]
            self.assertTrue(item["error"])
            self.assertNotIn("untrusted upstream content", str(result))
            self.assertEqual(
                item["check_at"], (self.current + timedelta(seconds=seconds)).timestamp()
            )
            self.assertFalse(result["alerts"])
            self.current += timedelta(seconds=seconds)
        self.send.assert_not_called()
        self.fetch.side_effect = None
        self.fetch.return_value = fixture([100, 90, 110])
        result = self.work(key)
        self.assertFalse(result["items"][0]["error"])
        self.assertEqual(result["unread"], 1)
        self.send.assert_called_once()
        with self.assertRaises(PeriodError):
            self.service.action(dict(action="check", id=key))
        self.current += timedelta(seconds=6)
        checked = self.service.action(dict(action="check", id=key))
        self.assertEqual(checked["items"][0]["check_at"], self.current.timestamp())

    def test_missing_latest_bar_retries_and_eventually_stops(self):
        (job,) = self.add(begin="09:45", finish="09:45", end_date=DAY)
        self.current = utc("14:45:05")
        item = self.work(job["id"])["items"][0]
        self.assertTrue(item["error"])
        self.assertGreater(item["check_at"], self.current.timestamp())
        self.assertLess(item["check_at"], self.current.timestamp() + 60)
        self.current += timedelta(minutes=36)
        self.fetch.side_effect = PeriodError("尚未取得行情")
        item = self.work(job["id"])["items"][0]
        self.assertEqual(item["status"], "done")
        self.assertIsNone(item["check_at"])

    def test_daily_schedule_local_dates_and_half_day_close(self):
        self.current = utc("21:30:05")
        (job,) = self.add(
            timeframe="1Day", strategy_params={"w50": {}}, desktop=True, end_date="2024-11-29"
        )
        self.assertEqual(job["due"], utc("18:30:05", "2024-11-29").timestamp())
        self.assertEqual(job["delay"], 30)
        self.assertEqual(job["params"]["w50"]["mode"], "calendar")
        self.current = utc("18:30:05", "2024-11-29")
        bars = [
            Bar(day, p, p, p, p, 10, 1, 0, "", final, p, 1)
            for day, p, final in [(DAY, 10, False), ("2024-11-29", 11, True)]
        ]
        self.fetch.return_value = dict(
            bars=bars,
            daily=bars,
            labels=[b.day for b in bars],
            ends=[DAY + " 16:00", "2024-11-29 13:00"],
            provider="offline",
        )
        result = self.work(job["id"])
        (item,) = result["alerts"]
        self.assertEqual(
            (item["target"], item["end"], item["late"]), (50.0, "2024-11-29 13:00", False)
        )
        self.assertIsNone(self.fetch.call_args.kwargs["feed"])
        self.assertEqual(result["items"][0]["status"], "done")
        self.send.assert_called_once()

    def test_intraday_month_end_waits_for_daily_confirmation_without_losing_desktop(self):
        # The final intraday candle is withheld until the month-end daily bar is
        # confirmed. Measure lateness against that publication, even on IEX.
        day = "2024-11-29"
        bars = [
            Bar(day, p, p, p, p, 10, 1, 0, "", final, p, 1)
            for p, final in [(10, False), (11, True)]
        ]
        for feed, first in (("iex", "18:00:05"), ("sip", "18:15:05")):
            with self.subTest(feed=feed):
                self.current = utc("17:56", day)
                previous = {j["id"] for j in self.service.snapshot()["items"]}
                jobs = self.add(
                    feed=feed,
                    strategy_params={"w75": {"mode": "calendar"}},
                    desktop=True,
                    end_date=day,
                )
                (job,) = [j for j in jobs if j["id"] not in previous]
                key = job["id"]
                self.assertEqual(job["due"], utc(first, day).timestamp())
                self.current = utc(first, day)
                self.send.reset_mock()
                self.fetch.return_value = dict(
                    bars=bars[:1],
                    daily=[],
                    labels=[day + " 12:50"],
                    ends=[day + " 12:55"],
                    provider="offline",
                    pending_daily=True,
                )
                waiting = self.work(key)
                (item,) = [j for j in waiting["items"] if j["id"] == key]
                self.assertEqual(item["last_end"], day + " 12:55")
                self.assertGreaterEqual(item["check_at"], utc("18:30", day).timestamp())
                self.assertFalse([a for a in waiting["alerts"] if a["watch"] == key])
                self.send.assert_not_called()
                self.restart()
                self.current = utc("18:31", day)
                self.fetch.return_value = dict(
                    bars=bars,
                    daily=bars[-1:],
                    labels=[day + " 12:50", day + " 12:55"],
                    ends=[day + " 12:55", day + " 13:00"],
                    provider="offline",
                    pending_daily=False,
                )
                result = self.work(key)
                (alert,) = [a for a in result["alerts"] if a["watch"] == key]
                self.assertEqual((alert["end"], alert["target"]), (day + " 13:00", 75.0))
                self.assertEqual(alert["delay"], 30)
                self.assertFalse(alert["late"])
                self.send.assert_called_once()

    def test_short_history_visible_until_indicator_ready(self):
        (job,) = self.add(strategy_params={"ma200": {"period": 3}})
        baseline = self.work(job["id"])
        self.assertEqual(baseline["items"][0]["waiting"], ["ma200"])
        self.assertFalse(baseline["alerts"])
        self.current = utc("14:45:05")
        self.fetch.return_value = fixture([100, 90, 110])
        ready = self.work(job["id"])
        self.assertEqual(ready["items"][0]["waiting"], [])
        self.assertEqual(ready["alerts"][0]["side"], "buy")
        self.send.assert_not_called()

    def test_test_notification_and_failed_delivery_never_lose_web_alerts(self):
        with patch.object(monitor.time, "monotonic", return_value=100):
            self.service.action({"action": "test"})
            self.assertIn("测试", self.send.call_args.args[0])
            with self.assertRaises(PeriodError):
                self.service.action({"action": "test"})
        self.assertEqual(self.service.snapshot()["unread"], 0)
        self.send.return_value = False
        (job,) = self.add(desktop=True)
        self.current = utc("14:45:05")
        self.fetch.return_value = fixture([100, 90, 110])
        result = self.work(job["id"])
        self.assertEqual(result["unread"], 1)
        self.assertTrue(any("通知" in n for n in result["items"][0]["notes"]))
        self.restart()
        self.assertEqual(self.service.snapshot()["alerts"], result["alerts"])


if __name__ == "__main__":
    unittest.main()
