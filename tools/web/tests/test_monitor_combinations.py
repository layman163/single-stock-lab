"""Mixed signals on closed candles, using synthetic data and isolated watches."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocklab.market import Bar
import extra_signals
import monitor_feed
import monitor_service
import monitor_signal
import strategy_params


DAY = "2024-11-27"
START = DAY + " 09:30"


def tape(closes, ends=None, monthly=()):
    if ends is None:
        ends = [
            (datetime.fromisoformat(START) + timedelta(minutes=5 * i)).strftime("%Y-%m-%d %H:%M")
            for i in range(1, len(closes) + 1)
        ]
    labels = [
        (datetime.fromisoformat(t) - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M") for t in ends
    ]
    bars = [
        Bar(t[:10], x, x, x, x, 10, 1, 0, "", i in monthly, x, 1)
        for i, (t, x) in enumerate(zip(ends, closes, strict=True))
    ]
    return dict(bars=bars, labels=labels, ends=ends, provider="fixture")


def mix(method, *members, name="组合策略", **options):
    entries = [dict(rule=k, params=p, **({"weight": w[0]} if w else {})) for k, p, *w in members]
    return dict(method=method, name=name, members=entries, **options)


def params(**overrides):
    return strategy_params.resolve(
        dict(timeframe="5Min", strategy_params=overrides), overrides.keys()
    )


def read(data, settings, state=None, *, start=START, until=None, **options):
    return monitor_signal.evaluate(
        data, settings, state or {}, "USD", "5Min", start, until or data["ends"][-1], **options
    )


def events_for(events, rule="combo1"):
    return [(e["end"][-5:], e["side"], e["target"]) for e in events if e["rule"] == rule]


class CombinationSignalTests(unittest.TestCase):
    def test_full_warmup_even_for_any_and_per_event_reasons(self):
        data = tape([10, 11, 12, 13, 14, 13, 11, 12])
        members = (("ma200", {"period": 2}), ("channel", {"entry": 4, "exit": 2}))
        settings = params(
            combo1=mix("any", *members),
            combo2=mix("all", *members, name="全部满足"),
        )
        # The short MA is already bullish on bar 2. Bar 5 is the first bar
        # for which the breakout member has a complete entry window.
        waiting, early = read(data, settings, until=data["ends"][3])
        self.assertFalse(early)
        self.assertEqual(set(waiting["waiting"]), set(settings))
        final, events = read(data, settings)
        self.assertEqual(final["waiting"], [])
        self.assertEqual({e["rule"] for e in events}, set(settings))
        self.assertEqual(
            events_for(events),
            [("09:55", "buy", 100), ("10:05", "sell", 0), ("10:10", "buy", 100)],
        )
        self.assertEqual(
            events_for(events, "combo2"), [("09:55", "buy", 100), ("10:00", "sell", 0)]
        )
        reasons = [e["reason"] for e in events if e["rule"] == "combo1"]
        self.assertIn("2/2", reasons[0])
        self.assertIn("通道突破", reasons[0])
        self.assertIn("0/2", reasons[1])
        self.assertIn("1/2", reasons[2])
        self.assertNotIn("通道突破", reasons[2])
        self.assertEqual(read(data, settings, waiting), (final, events))
        self.assertEqual(read(data, settings, final), (final, []))

    def test_warm_neutral_counts_as_flat_without_replaying_historical_entries(self):
        data = tape([100, 90, 100, 105, 95])
        settings = params(
            combo1=mix(
                "any", ("ma200", {"period": 2}), ("rsi", {"period": 2, "buy": 10, "sell": 90})
            )
        )
        start = data["ends"][2]
        warm, early = read(data, settings, start=start, until=start)
        self.assertFalse(early)
        self.assertFalse(warm["waiting"])
        self.assertEqual(warm["positions"]["combo1"]["weight"], 1)
        saved = json.dumps(warm, allow_nan=False)
        final, events = read(data, settings, warm, start=start)
        self.assertEqual(events_for(events), [("09:55", "sell", 0)])
        self.assertEqual(json.dumps(warm), saved)
        self.assertEqual(read(data, settings, start=start), (final, events))

    def test_votes_keep_previous_direction_and_standalone_has_its_own_settings(self):
        data = tape([10, 11, 12, 11, 10, 11, 12])
        settings = params(
            combo1=mix(
                "vote",
                ("ma200", {"period": 2}),
                ("channel", {"entry": 2, "exit": 2}),
                ("mom", {"interval": 2, "steps": 1}),
                threshold=2,
            ),
            ma200={"period": 5},
        )
        final, events = read(data, settings)
        self.assertEqual(
            events_for(events),
            [("09:45", "buy", 100), ("09:55", "sell", 0), ("10:05", "buy", 100)],
        )
        self.assertEqual(events_for(events, "ma200"), [("10:05", "buy", 100)])
        self.assertIn("至少需要 2 票", events[0]["reason"])
        saved, seen = {}, []
        for stamp in data["ends"]:
            saved, batch = read(data, settings, json.loads(json.dumps(saved)), until=stamp)
            seen.extend(batch)
        self.assertEqual((saved, seen), (final, events))

    def test_weighted_targets_are_single_alerts_with_contributions(self):
        data = tape([100, 110, 110, 110])
        settings = params(
            combo1=mix("weighted", ("hold", {"allocation": 40}, 1), ("ma200", {"period": 2}, 3))
        )
        _, events = read(data, settings)
        self.assertEqual(events_for(events), [("09:40", "buy", 85), ("09:45", "sell", 10)])
        self.assertEqual(len(events), 2)
        self.assertIn("买入持有 10.00%", events[0]["reason"])
        self.assertIn("均线 75.00%", events[0]["reason"])

    def test_paused_and_excluded_bars_do_not_advance_schedules(self):
        data = tape([10] * 10)
        settings = params(
            combo1=mix(
                "weighted",
                ("stage", {"interval": 2, "steps": 3}, 1),
                ("w75", {"interval": 3}, 1),
            )
        )
        hours = dict(begin="09:40", finish="10:10")
        ends = data["ends"]
        first, initial = read(data, settings, until=ends[2], **hours)
        cutoff = ends[4]
        paused, skipped = read(data, settings, first, until=cutoff, not_before=cutoff, **hours)
        self.assertEqual(paused["positions"], first["positions"])
        self.assertFalse(skipped)
        final, events = read(data, settings, paused, not_before=cutoff, **hours)
        self.assertEqual([e["end"] for e in initial + events], [ends[1], ends[5], ends[7]])
        self.assertEqual(final["count"], 5)
        self.assertEqual(read(data, settings, first, not_before=cutoff, **hours), (final, events))

    def test_calendar_benchmark_cannot_vote_before_the_confirmed_close(self):
        ends = ["2024-10-31 16:00", "2024-11-29 12:55", "2024-11-29 13:00"]
        data = tape([10, 11, 12], ends, monthly=(0, 2))
        data["reference"] = [data["bars"][0], data["bars"][2]]
        settings = params(
            combo1=mix(
                "all", ("market", {"samples": 2, "mode": "calendar"}), ("ma200", {"period": 2})
            )
        )
        self.assertTrue(monitor_feed.use_monthly(settings))
        start = "2024-11-29 09:30"
        waiting, events = read(data, settings, start=start, until="2024-11-29 12:59")
        self.assertFalse(events)
        self.assertEqual(waiting["waiting"], ["combo1"])
        final, events = read(data, settings, waiting, start=start)
        self.assertEqual(events_for(events), [("13:00", "buy", 100)])
        self.assertFalse(final["waiting"])
        self.assertIn("基准趋势", events[0]["reason"])

    def test_short_minute_window_uses_only_preceding_confirmed_months_for_warmup(self):
        data = tape([10, 11, 9, 10])
        # The final daily candle is deliberately from the day being replayed.
        # Its bearish direction cannot be known at 09:45.
        data["daily"] = tape(
            [90, 100, 80],
            ["2024-09-30 16:00", "2024-10-31 16:00", DAY + " 16:00"],
            monthly=range(3),
        )["bars"]
        settings = params(
            combo1=mix(
                "all", ("month", {"mode": "calendar", "samples": 2}), ("ma200", {"period": 2})
            )
        )
        start = data["ends"][1]
        _, events = read(data, settings, start=start)
        self.assertEqual(events_for(events), [("09:45", "sell", 0), ("09:50", "buy", 100)])
        # An excluded close or a resumed task cannot vote via the fallback.
        for limits in [dict(begin="09:30", finish="10:00"), dict(not_before=data["ends"][2])]:
            state, events = read(data, settings, start=start, **limits)
            self.assertFalse(events)
            self.assertEqual(state["waiting"], ["combo1"])

    def test_lookback_and_reference_include_members_with_independent_intervals(self):
        settings = params(
            combo1=mix("all", ("market", {"interval": 252, "samples": 60}), ("ma200", {})),
            market={"interval": 1, "samples": 2},
        )
        self.assertGreater(monitor_feed._lookback(settings), 252 * 60)
        data = tape([10, 11, 12])
        now = datetime(2024, 11, 27, 15, tzinfo=timezone.utc)
        values = data["bars"], data["labels"], data["ends"], [], "fixture"
        with (
            patch.object(monitor_feed, "_profile", return_value=(None, "iex")),
            patch.object(monitor_feed, "_intraday", return_value=values) as fetch,
        ):
            series = monitor_feed.get_series(
                "SPY", "5Min", {"combo1": settings["combo1"]}, now, "iex"
            )
        self.assertEqual([call.args[0] for call in fetch.call_args_list], ["SPY", "IVV"])
        self.assertEqual(series["reference"], list(zip(data["labels"], (10, 11, 12))))

    def test_calendar_trendvol_needs_both_windows_even_with_standalone_rule(self):
        ends = [day + " 16:00" for day in ("2024-06-28", "2024-07-31", "2024-08-30", "2024-09-30")]
        data = tape([10, 11, 12, 13], ends, monthly=range(4))
        settings = {"mode": "calendar", "vol_window": 2, "samples": 4}
        mixed = params(
            trendvol=settings,
            combo1=mix("weighted", ("hold", {}, 1), ("trendvol", settings, 1)),
        )
        start = "2024-06-01 09:30"
        waiting, events = read(data, mixed, start=start, until=ends[2])
        self.assertFalse(events)
        self.assertIn("combo1", waiting["waiting"])
        final, events = read(data, mixed, waiting, start=start)
        self.assertFalse(final["waiting"])
        self.assertEqual([e["end"] for e in events if e["rule"] == "combo1"], [ends[3]])

    def test_indicator_names_and_reasons(self):
        settings = params(**{k: {} for k in extra_signals.NAMES})
        self.assertEqual(len(settings), 6)
        for key, p in settings.items():
            self.assertEqual(monitor_service.name_for(key, p), extra_signals.NAMES[key])
            for buy in (True, False):
                self.assertTrue(monitor_signal._reason(key, p, {}, buy, False))

    def test_money_flow_member_keeps_its_vote_in_a_rolling_minute_window(self):
        data = tape([10, 11, 12, 9, 8])
        data["bars"] = [
            b._replace(low=b.close - 1) if i < 3 else b._replace(high=b.close + 1)
            for i, b in enumerate(data["bars"])
        ]
        settings = params(
            cmf={"period": 2},
            combo1=mix("any", ("cmf", {"period": 2}), ("ma200", {"period": 2})),
        )
        final, events = read(data, settings)
        # Mixed flow on bar 4 is neutral. Keep the previous CMF vote even when
        # the raw bars for its original entry are no longer in the rolling feed.
        self.assertEqual(events_for(events), [("09:40", "buy", 100), ("09:55", "sell", 0)])
        self.assertEqual(events_for(events, "cmf"), events_for(events))
        self.assertIn("CMF", events[0]["reason"])
        self.assertIn("蔡金资金流", events[1]["reason"])
        saved, seen = {}, []
        for i in range(1, 6):
            piece = {k: data[k][max(0, i - 2) : i] for k in ("bars", "labels", "ends")}
            saved, batch = read(piece, settings, saved)
            seen.extend(batch)
        self.assertEqual((saved, seen), (final, events))

    def test_named_combination_survives_service_restart_and_alerts_once(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "watches.sqlite"
            now = datetime(2024, 11, 27, 14, 40, 15, tzinfo=timezone.utc)
            fetch = Mock(return_value=tape([100, 90]))
            send = Mock(return_value=True)
            cfg = mix(
                "all",
                ("ma200", {"period": 2}),
                ("channel", {"entry": 2, "exit": 2}),
                name="趋势确认",
            )

            def open_service():
                return monitor_service.WatchService(path, fetch=fetch, send=send, now=lambda: now)

            service = open_service()
            try:
                with patch.object(
                    monitor_service.alpaca_local, "status", return_value={"configured": True}
                ):
                    result = service.action(
                        dict(
                            action="add",
                            tickers=["SPY"],
                            timeframe="5Min",
                            desktop=True,
                            strategy_params={"combo1": cfg},
                        )
                    )
                (job,) = result["items"]
                self.assertEqual(job["names"], {"combo1": "趋势确认"})
                key = job["id"]
                service.check(deepcopy(service.jobs[key]))
                now = now.replace(minute=45, second=5)
                fetch.return_value = tape([100, 90, 110])
                service.check(deepcopy(service.jobs[key]))
                send.assert_called_once()
                self.assertIn("趋势确认", send.call_args.args[1])
            finally:
                service.close()
            service = open_service()
            try:
                service.check(deepcopy(service.jobs[key]))
                send.assert_called_once()
                now = now.replace(minute=50)
                fetch.return_value = tape([100, 90, 110, 80])
                service.check(deepcopy(service.jobs[key]))
                result = service.snapshot()
                self.assertEqual([e["side"] for e in result["alerts"]], ["sell", "buy"])
                self.assertEqual(send.call_count, 2)
                for alert in result["alerts"]:
                    self.assertEqual(alert["name"], "趋势确认")
                    self.assertEqual(alert["params"], cfg)
                    self.assertEqual(alert["rule"], "combo1")
            finally:
                service.close()


if __name__ == "__main__":
    unittest.main()
