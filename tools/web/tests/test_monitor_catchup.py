"""Exercise catch-up with synthetic data and a temporary watch database."""

from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor_feed
import monitor_service as monitor
from minute_store import PeriodError
from test_monitor_service import DAY, fixture, utc


def with_reference(rows, levels):
    rows["reference"] = list(zip(rows["labels"], levels))
    return rows


class CatchupTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "watch.sqlite3"
        self.now = utc("14:40:15")
        self.quotes = Mock(return_value=fixture([100, 90]))
        self.notify = Mock(return_value=True)
        self.enterContext(
            patch.object(monitor.alpaca_local, "status", return_value={"configured": True})
        )
        self.open()
        self.addCleanup(lambda: self.service.close())

    def open(self):
        self.service = monitor.WatchService(
            self.path, fetch=self.quotes, send=self.notify, now=lambda: self.now
        )

    def start(self, **options):
        request = dict(
            action="add",
            tickers=["TEST"],
            timeframe="5Min",
            feed="iex",
            begin="09:45",
            finish="09:50",
            end_date=DAY,
            desktop=True,
            strategy_params={"ma200": {"period": 2}},
        )
        result = self.service.action({**request, **options})
        self.key = result["items"][0]["id"]

    def poll(self):
        job = deepcopy(self.service.jobs[self.key])
        self.service._work(job)
        result = self.service.snapshot()
        return result["items"][0], result["alerts"]

    def test_final_close_still_pending_after_sleep_and_restart(self):
        self.start()
        self.now = utc("14:51")
        self.quotes.return_value = fixture([100, 90, 110])
        job, alerts = self.poll()
        self.assertEqual(job["status"], "active")
        self.assertEqual(job["due"], utc("14:50:05").timestamp())
        self.assertIn("09:50", job["error"])
        self.assertEqual(job["last_end"], DAY + " 09:45")
        self.assertEqual([a["side"] for a in alerts], ["buy"])
        self.assertTrue(alerts[0]["late"])
        self.notify.assert_not_called()
        self.service.close()
        self.open()
        self.now += timedelta(seconds=15)
        self.quotes.return_value = fixture([100, 90, 110, 80])
        job, alerts = self.poll()
        self.assertEqual(job["status"], "done")
        self.assertIsNone(job["check_at"])
        self.assertFalse(job["error"])
        self.assertEqual([a["side"] for a in alerts], ["sell", "buy"])
        self.notify.assert_called_once()

    def test_slow_fetch_crosses_final_sip_deadline(self):
        self.start(feed="sip")
        self.now = utc("15:00:05")

        def stalled(*args, **kwargs):
            self.now = utc("15:05:06")
            return fixture([100, 90, 110])

        self.quotes.side_effect = stalled
        job, alerts = self.poll()
        self.assertEqual(job["due"], utc("15:05:05").timestamp())
        self.assertTrue(alerts[0]["late"])
        self.quotes.side_effect = None
        self.quotes.return_value = fixture([100, 90, 110, 80, 120])
        self.now += timedelta(seconds=15)
        job, alerts = self.poll()
        self.assertEqual(job["status"], "done")
        self.assertEqual([a["end"][-5:] for a in alerts], ["09:50", "09:45"])
        self.assertFalse(alerts[0]["late"])
        self.notify.assert_called_once()

    def test_stale_error_does_not_expire_newer_owed_closes(self):
        self.start(finish="10:25")
        self.now = utc("15:26")
        self.quotes.side_effect = PeriodError("等待行情")
        job, alerts = self.poll()
        self.assertFalse(alerts)
        self.assertEqual(job["status"], "active")
        self.assertLessEqual(job["due"], self.now.timestamp())
        self.assertGreater(job["check_at"], self.now.timestamp())
        self.assertIn("09:45", job["gap"])
        self.now += timedelta(minutes=36)
        job, alerts = self.poll()
        self.assertEqual(job["status"], "done")
        self.assertIsNone(job["check_at"])
        self.assertIn("不完整", job["gap"])

    def test_missing_interior_bar_can_be_recovered_without_alert_replay(self):
        self.start(finish="09:55")
        self.now = utc("14:55:05")
        partial = fixture([100, 90, 110, 80, 120])
        for field in ("labels", "bars", "ends"):
            del partial[field][3]
        self.quotes.return_value = partial
        job, alerts = self.poll()
        self.assertIn("09:50", job["error"])
        self.assertEqual(job["last_end"], DAY + " 09:45")
        self.assertEqual(len(alerts), 1)
        self.now += timedelta(seconds=15)
        self.quotes.return_value = fixture([100, 90, 110, 80, 120])
        job, alerts = self.poll()
        self.assertFalse(job.get("gap"))
        self.assertEqual(job["status"], "done")
        self.assertEqual([a["side"] for a in alerts], ["buy", "sell", "buy"])
        self.assertEqual(self.service.jobs[self.key]["state"]["count"], 3)
        self.notify.assert_called_once()

    def test_interior_no_print_is_disclosed_and_never_filled(self):
        self.start(finish="09:55")
        self.now = utc("14:55:05")
        partial = fixture([100, 90, 110, 80, 120])
        for field in ("labels", "bars", "ends"):
            del partial[field][3]
        self.quotes.return_value = partial
        self.poll()
        self.service.close()
        self.open()
        self.now += timedelta(seconds=15)
        job, alerts = self.poll()
        self.assertIn("09:50", job["gap"])
        self.assertEqual(job["status"], "done")
        self.assertEqual([a["end"][-5:] for a in alerts], ["09:45"])
        self.assertEqual(self.service.jobs[self.key]["state"]["count"], 2)

    def test_missing_nested_market_member_waits_and_joins_by_bar_open(self):
        self.start(
            strategy_params={
                "combo1": dict(
                    name="双重确认",
                    method="all",
                    members=[
                        dict(rule="market", params=dict(mode="bars", interval=1, samples=2)),
                        dict(rule="ma200", params=dict(period=2)),
                    ],
                )
            },
            finish="09:45",
        )
        self.now = utc("14:45:05")
        self.quotes.return_value = with_reference(fixture([100, 90, 110]), [100, 90])
        job, alerts = self.poll()
        self.assertFalse(alerts)
        self.assertIn("同期基准", job["error"])
        self.assertEqual(job["last_end"], DAY + " 09:40")
        self.assertEqual(self.service.jobs[self.key]["state"]["count"], 0)
        self.service.close()
        self.open()
        self.now += timedelta(seconds=15)
        self.quotes.return_value = with_reference(fixture([100, 90, 110]), [100, 90, 110])
        job, alerts = self.poll()
        self.assertFalse(job["error"])
        self.assertEqual(job["status"], "done")
        self.assertEqual([a["rule"] for a in alerts], ["combo1"])
        self.notify.assert_called_once()

    def test_market_needed_only_at_eligible_decisions(self):
        self.start(strategy_params={"market": dict(mode="bars", interval=2, samples=2)})
        self.now = utc("14:50:05")
        self.quotes.return_value = with_reference(fixture([100, 90, 120, 110]), [100, 90, 120])
        job, alerts = self.poll()
        self.assertEqual(job["status"], "done")
        self.assertFalse(job.get("gap"))
        self.assertEqual([a["end"][-5:] for a in alerts], ["09:45"])

    def test_missing_benchmark_stops_retrying_and_keeps_other_rules(self):
        self.start(
            strategy_params={"market": dict(mode="bars", interval=1, samples=2), "hold": {}},
            finish="09:45",
        )
        self.now = utc("14:45:05")
        self.quotes.return_value = with_reference(fixture([100, 90, 120]), [100, 90])
        job, alerts = self.poll()
        self.assertTrue(job["error"])
        self.now += timedelta(minutes=36)
        job, alerts = self.poll()
        self.assertEqual(job["status"], "done")
        self.assertIn("同期基准", job["gap"])
        self.assertEqual([a["rule"] for a in alerts], ["hold"])
        self.assertTrue(alerts[0]["late"])

    def test_recovery_uses_market_slots_and_has_a_hard_bound(self):
        cutoff = datetime.fromisoformat("2024-12-02 10:00").replace(
            tzinfo=monitor.clock.zone("USD")
        )
        # Wednesday after close, Thanksgiving holiday, Friday early close,
        # weekend and the first half hour on Monday.
        recover = monitor_feed._catchup
        self.assertEqual(recover("USD", 1, DAY + " 16:00", cutoff), 210 + 30)
        self.assertEqual(recover("USD", 1, "2024-11-29 13:00", cutoff), 0)
        self.assertLessEqual(recover("USD", 1, "2016-01-01 00:00", cutoff), 4096)
        self.assertEqual(recover("USD", 1, None, cutoff), 0)

    def test_expired_gap_does_not_skip_a_newer_recoverable_hole(self):
        self.start(finish="10:25")
        self.now = utc("15:26")
        levels = [100, 90, 110, 80, 120, 90, 100, 105, 110, 90, 120]
        partial = fixture(levels)
        for field in ("labels", "bars", "ends"):
            del partial[field][2:-1]
        self.quotes.return_value = partial
        job, alerts = self.poll()
        self.assertFalse(alerts)
        self.assertEqual(job["status"], "active")
        self.assertIn("09:55", job["error"])
        self.assertNotIn("retried_through", job)
        self.now += timedelta(seconds=15)
        self.quotes.return_value = fixture(levels)
        job, alerts = self.poll()
        self.assertEqual(job["status"], "done")
        self.assertEqual(alerts[0]["end"], DAY + " 10:25")
        self.assertEqual(self.service.jobs[self.key]["state"]["count"], 9)

    def test_month_end_reference_on_half_day_after_holiday(self):
        final = "2024-11-29"
        self.now = utc("21:31")
        self.start(
            timeframe="1Day",
            begin="",
            finish="",
            end_date=final,
            strategy_params={"market": {"mode": "calendar", "samples": 2}},
        )
        self.now = utc("18:30:05", final)
        baseline, close = fixture([100, 110])["bars"]
        close = close._replace(day=final, month_end=True)
        ref = [baseline._replace(day="2024-10-31", month_end=True)]
        self.quotes.return_value = dict(
            labels=[DAY, final],
            ends=[DAY + " 16:00", final + " 13:00"],
            bars=[baseline, close],
            reference=ref,
            provider="fixture",
        )
        job, alerts = self.poll()
        self.assertFalse(alerts)
        self.assertIn("13:00 的同期基准", job["error"])
        self.assertEqual(job["due"], self.now.timestamp())
        ref.append(close)
        self.now += timedelta(seconds=15)
        job, alerts = self.poll()
        self.assertEqual(job["status"], "done")
        self.assertFalse(job.get("gap"))
        self.assertEqual([e["end"] for e in alerts], [final + " 13:00"])
        self.notify.assert_called_once()
