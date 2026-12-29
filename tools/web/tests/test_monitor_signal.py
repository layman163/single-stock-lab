"""Deterministic closed-bar tests. No network, orders or desktop notifications."""

from datetime import datetime, timedelta
import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocklab.market import Bar
from stocklab.rules import RULES
import bar_rules
from minute_store import PeriodError
from monitor_signal import evaluate
from strategy_params import resolve


def stamp(t):
    return t.strftime("%Y-%m-%d %H:%M")


def tape(prices, times=None, month_ends=()):
    if times is None:
        origin = datetime(2024, 6, 3, 9, 30)
        times = [
            stamp(origin + timedelta(days=i // 78, minutes=(1 + i % 78) * 5))
            for i in range(len(prices))
        ]
    labels = [stamp(datetime.fromisoformat(t) - timedelta(minutes=5)) for t in times]
    bars = [
        Bar(t[:10], x, x, x, x, 100, 1, 0, "", i in month_ends, x, 1)
        for i, (t, x) in enumerate(zip(times, prices, strict=True))
    ]
    return dict(
        bars=bars,
        labels=labels,
        ends=times,
        daily=bars,
        reference=list(zip(labels, prices)),
        provider="fixture",
        delay=15,
        notes=[],
    )


def run(data, overrides, state=None, *, start=None, until=None, frame="5Min", **kw):
    config = resolve(dict(timeframe=frame, strategy_params=overrides), list(overrides))
    return evaluate(
        data,
        config,
        state or {},
        "USD",
        frame,
        start or "2024-06-03 09:30:00",
        until or data["ends"][-1] + ":00",
        **kw,
    )


def summary(events):
    return [(e["rule"], e["side"], e["end"][-5:], e["target"]) for e in events]


class MonitorSignalTests(unittest.TestCase):
    def test_exact_cutoffs_warm_direction_and_duplicate_checks(self):
        data = tape([9, 10, 11, 12, 8, 7, 9])
        params = {"ma200": {"period": 2}}
        start = data["ends"][1] + ":59"
        state, events = run(data, params, start=start, until=start)
        self.assertEqual(events, [])
        self.assertEqual(state["last_end"], data["ends"][1])
        saved = json.dumps(state, allow_nan=False)
        state2, events = run(data, params, state, start=start, until=data["ends"][5] + ":59")
        self.assertEqual(summary(events), [("ma200", "sell", "09:55", 0)])
        self.assertEqual(json.dumps(state), saved)
        state3, events = run(data, params, json.loads(json.dumps(state2)), start=start)
        self.assertEqual(summary(events), [("ma200", "buy", "10:05", 100)])
        self.assertEqual(run(data, params, state3, start=start), (state3, []))
        # An older response cannot move the cursor backwards.
        self.assertEqual(run(data, params, state3, start=start, until=start), (state3, []))

    def test_repeating_targets_and_budget_steps_are_not_orders(self):
        data = tape([100, 100.03, 140, 140, 90, 90])
        params = {
            "hold": {"allocation": 30},
            "w50": {"interval": 1},
            "stage": {"steps": 2, "interval": 3},
        }
        state, events = run(data, params)
        self.assertEqual(
            summary(events),
            [
                ("hold", "buy", "09:35", 30),
                ("w50", "buy", "09:35", 50),
                ("stage", "buy", "09:35", 50),
                ("w50", "sell", "09:45", 50),
                ("stage", "buy", "09:50", 100),
                ("w50", "buy", "09:55", 50),
            ],
        )
        self.assertEqual(state["positions"]["stage"]["steps"], 2)
        self.assertTrue(all(e["reason"] and e["price"] > 0 for e in events))
        self.assertEqual(state["waiting"], [])

    def test_rolling_window_keeps_clocks_and_total_return_scale(self):
        data = tape([100, 105, 110, 115, 120, 125, 130, 135, 140])
        state = {}
        events = []
        params = {"stage": {"steps": 3, "interval": 3}, "w75": {"interval": 2}}
        for i in range(len(data["bars"])):
            begin = max(i - 2, 0)
            chunk = {k: data[k][begin : i + 1] for k in ("bars", "labels", "ends")}
            chunk["bars"] = [b._replace(tr=b.tr * (1 + i)) for b in chunk["bars"]]
            state, now = run(chunk, params, state)
            events.extend(now)
        self.assertEqual(events, run(data, params)[1])
        self.assertEqual([e["end"] for e in events if e["rule"] == "stage"], data["ends"][::3])
        self.assertEqual([e["end"] for e in events if e["rule"] == "w75"], data["ends"][::2])

    def test_custom_hours_gate_simulation_but_not_indicator_inputs(self):
        ends = [
            date + " " + t
            for date in ("2024-06-03", "2024-06-04", "2024-06-05")
            for t in ("09:35", "09:40", "09:45", "09:50")
        ]
        data = tape([90, 100, 101, 105, 120, 110, 110, 100, 90, 95, 90, 91], ends)
        kwargs = dict(begin="09:40", finish="09:45")
        params = {
            "hold": {},
            "stage": {"steps": 3, "interval": 2},
            "ma200": {"period": 2},
            "w50": {"interval": 2},
        }
        final, events = run(data, params, **kwargs)
        self.assertEqual(final["count"], 6)
        self.assertEqual(final["last_end"], ends[-1])
        self.assertTrue(all(kw["end"][11:] in ("09:40", "09:45") for kw in events))
        # The loss at day 2 09:40 is relative to 09:35 (off-window), not day 1 09:45.
        self.assertEqual(
            [e["side"] for e in events if e["rule"] == "ma200"], ["buy", "sell", "buy", "sell"]
        )
        self.assertEqual([e["end"] for e in events if e["rule"] == "stage"], ends[1::4])
        self.assertEqual([e["side"] for e in events if e["rule"] == "w50"], ["buy", "sell", "buy"])
        self.assertEqual([e["end"] for e in events if e["rule"] == "hold"], [ends[1]])
        state, separate = {}, []
        for t in ends:
            state, result = run(data, params, state, until=t + ":30", **kwargs)
            separate.extend(result)
        self.assertEqual(events, separate)
        self.assertEqual(final, state)

    def test_eligible_counter_and_full_history_trend_sampling(self):
        data = tape(
            [100, 80, 90, 110, 115, 120, 100, 85, 70],
            [
                date + " " + t
                for date in ("2024-06-03", "2024-06-04", "2024-06-05")
                for t in ("09:35", "09:40", "09:45")
            ],
        )
        params = {"month": {"interval": 2, "samples": 2}}
        _, events = run(data, params, begin="09:40", finish="09:45")
        self.assertEqual([e["end"] for e in events], [data["ends"][4], data["ends"][7]])
        self.assertEqual([e["side"] for e in events], ["buy", "sell"])

    def test_resume_skips_paused_bars_but_preserves_count_and_value_changes(self):
        data = tape([100, 140, 200, 200, 200, 200])
        params = {"w50": {"interval": 2}, "hold": {}, "stage": {"interval": 2, "steps": 3}}
        ends = data["ends"]
        before, initial = run(data, params, until=ends[0] + ":20")
        self.assertEqual(len(initial), 3)
        cutoff = ends[2] + ":00"
        paused, skipped = run(data, params, before, until=cutoff, not_before=cutoff)
        self.assertEqual(skipped, [])
        self.assertEqual(paused["count"], 1)
        self.assertEqual(paused["positions"], before["positions"])
        self.assertEqual(paused["last_end"], ends[2])
        resumed, later = run(data, params, paused, not_before=cutoff)
        # The waiting fixed-weight portfolio drifted from 50% to two-thirds.
        # Its first scheduled check after resuming sells back to 50%. The
        # second installment spends one more third of original capital.
        self.assertEqual(
            summary(later), [("w50", "sell", "09:55", 50), ("stage", "buy", "09:55", 75)]
        )
        self.assertEqual(resumed["count"], 4)
        self.assertEqual(resumed["positions"]["stage"]["steps"], 2)
        # Same outcome when the paused bars arrive late or together after resume.
        self.assertEqual(run(data, params, before, not_before=cutoff), (resumed, later))
        delayed, _ = run(data, params, before, until=ends[0] + ":30", not_before=cutoff)
        self.assertEqual(run(data, params, delayed), (resumed, later))

    def test_resume_does_not_act_on_a_transient_crossing_during_pause(self):
        data = tape([100, 90, 110, 100, 120, 100, 105, 106])
        params = {"ma200": {"period": 2}}
        before, initial = run(data, params, until=data["ends"][2] + ":00")
        self.assertEqual(summary(initial), [("ma200", "buy", "09:45", 100)])
        resumed, signals = run(data, params, before, not_before=data["ends"][5] + ":59")
        self.assertFalse(signals)
        self.assertEqual(resumed["count"], 5)
        self.assertEqual(resumed["positions"]["ma200"]["weight"], 1)

    def test_one_poll_and_catchup_equivalence_for_all_rules(self):
        prices = [100 + 10 * math.sin(i / 6) + 8 * math.cos(i / 16) for i in range(425)]
        data = tape(prices)
        params = {name: {} for name in RULES}
        for name in bar_rules.PERIODIC | {"core"}:
            params[name]["interval"] = 5
        start = data["ends"][204] + ":00"
        final, events = run(data, params, start=start)
        self.assertEqual(set(final["positions"]), set(RULES))
        self.assertTrue(all(e["end"] + ":00" > start for e in events))
        self.assertEqual(len(set((e["end"], e["rule"]) for e in events)), len(events))
        state, observed = {}, []
        for i in (194, 204, 205, 209, 213, 281, 301, 352, 424):
            state, new = run(data, params, state, start=start, until=data["ends"][i] + ":00")
            observed.extend(new)
        self.assertEqual(observed, events)
        self.assertEqual(state, final)
        json.dumps((state, observed), allow_nan=False)

    def test_no_early_month_end_or_future_benchmark(self):
        data = tape(
            [120, 115, 125, 99],
            ["2024-06-27 16:00", "2024-06-28 15:55", "2024-06-28 16:00", "2024-07-01 09:35"],
            [2],
        )
        data["daily"] = [data["bars"][i] for i in (0, 2, 3)]
        params = {
            "w75": {"mode": "calendar", "weight": 52},
            "stage": {"mode": "calendar", "steps": 5},
        }
        state, events = run(data, params, until="2024-06-28 15:59:59")
        self.assertFalse(events)
        _, events = run(data, params, state)
        self.assertEqual(
            summary(events), [("w75", "buy", "16:00", 52), ("stage", "buy", "16:00", 20)]
        )
        self.assertTrue(all(e["end"] == "2024-06-28 16:00" for e in events))
        ref = tape([100, 110, 115, 65])
        ref["reference"].pop(2)
        _, events = run(ref, {"market": {"samples": 2, "interval": 1}})
        self.assertEqual(
            summary(events), [("market", "buy", "09:40", 100), ("market", "sell", "09:50", 0)]
        )

    def test_daily_calendar_strategy_and_rolling_momentum(self):
        ends = ["2024-06-28 16:00", "2024-07-31 16:00", "2024-08-30 16:00", "2024-09-30 16:00"]
        data = tape([100, 105, 95, 85], ends, range(4))
        data["labels"] = [e[:10] for e in ends]
        data["reference"] = data["bars"]
        params = {"market": {"samples": 2}, "mom": {"mode": "bars", "steps": 1, "interval": 1}}
        _, events = run(data, params, frame="1Day", start=ends[1] + ":00")
        self.assertEqual(
            summary(events), [("market", "sell", "16:00", 0), ("mom", "sell", "16:00", 0)]
        )

    def test_core_has_its_own_two_sleeves(self):
        data = tape([100, 110, 100, 119])
        params = {
            "hold": {"allocation": 20},
            "core": {"core_weight": 40, "samples": 2, "interval": 1},
        }
        _, events = run(data, params)
        self.assertEqual(
            summary(events),
            [
                ("hold", "buy", "09:35", 20),
                ("core", "buy", "09:35", 40),
                ("core", "buy", "09:40", 100),
                ("core", "sell", "09:45", 42.3077),
                ("core", "buy", "09:50", 100),
            ],
        )

    def test_short_history_and_corrupt_feed(self):
        data = tape([100, 100])
        params = {"ma200": {}, "vol": {}, "macd": {}, "mom": {}}
        state, events = run(data, params)
        self.assertFalse(events)
        self.assertEqual(set(state["waiting"]), set(params))
        with self.assertRaises(PeriodError):
            run(dict(data, ends=data["ends"][::-1]), params)
        with self.assertRaises(PeriodError):
            run(data, params, begin="12:00", finish="11:00")
        with self.assertRaises(PeriodError):
            run(dict(data, labels=[]), params)


if __name__ == "__main__":
    unittest.main()
