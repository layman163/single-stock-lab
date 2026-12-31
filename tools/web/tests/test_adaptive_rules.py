"""Breakout and adaptive average signals on the workbench and in monitors."""

from datetime import datetime, timedelta
from pathlib import Path
import sys
import unittest

from stocklab.market import Bar
from stocklab.research import SCENARIOS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import intraday
import monitor_signal
import strategy_params
from minute_store import PeriodError, PERIODS


def tape(minutes):
    first = datetime(2024, 3, 4, 9, 30)
    labels, ends, bars = [], [], []
    for i, price in enumerate((10, 10, 12, 14, 9, 8)):
        if minutes:
            stamp = first + timedelta(minutes=i * minutes)
            labels.append(stamp.strftime("%Y-%m-%d %H:%M"))
            ends.append((stamp + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M"))
        else:
            # Skip the weekend in this synthetic series.
            stamp = first + timedelta(days=i if i < 5 else 7)
            labels.append(stamp.date().isoformat())
            ends.append(labels[-1] + " 16:00")
        bars.append(
            Bar(labels[-1][:10], price, price, price, price, 100, 1, 0, "", False, price, 1)
        )
    return labels, ends, bars


class AdaptiveRuleTests(unittest.TestCase):
    def test_validation_and_nested_signal_thresholds(self):
        for key, bad in (
            ("chandelier", dict(entry=1)),
            ("chandelier", dict(multiplier=0.04)),
            ("kama", dict(fast=3, slow=3)),
            ("kama", dict(fast=5, slow=3)),
        ):
            combo = dict(
                name="趋势研究",
                method="all",
                members=[dict(rule=key, params=bad), dict(rule="macd")],
            )
            for name, params in ((key, bad), ("combo1", combo)):
                with (
                    self.subTest(name=name, params=params),
                    self.assertRaisesRegex(PeriodError, key),
                ):
                    strategy_params.resolve(dict(strategy_params={name: params}), [name])

    def test_chart_fills_and_alerts_share_decision_bar_on_every_timeframe(self):
        rules = {
            "chandelier": dict(entry=2, period=2, multiplier=1),
            "kama": dict(period=2, fast=2, slow=5),
        }
        combo = dict(
            name="双重确认",
            method="all",
            members=[dict(rule=k, params=v) for k, v in rules.items()],
        )
        settings = dict(**rules, combo1=combo)
        for timeframe, minutes in {**PERIODS, "1Day": 0}.items():
            with self.subTest(timeframe=timeframe):
                labels, ends, bars = tape(minutes)
                params = strategy_params.resolve(
                    dict(timeframe=timeframe, strategy_params=settings), settings
                )
                chart = {}
                books, _ = intraday.compare(
                    bars,
                    0,
                    bars,
                    [],
                    tuple(settings),
                    10000,
                    SCENARIOS["base"],
                    labels,
                    params=params,
                    daily_mode=not minutes,
                    chart=chart,
                )
                codes = {r["rule"]: r["codes"] for r in chart["rows"]}
                for name in rules:
                    self.assertEqual(codes[name][:5], "..++-")
                series = dict(bars=bars, labels=labels, ends=ends)
                start = "2024-03-04 09:30"
                state, buy = monitor_signal.evaluate(
                    series, params, {}, "USD", timeframe, start, ends[2]
                )
                _, sell = monitor_signal.evaluate(
                    series, params, state, "USD", timeframe, start, ends[-1]
                )
                for name in settings:
                    self.assertEqual(
                        [(f.signal, f.day) for f in books[name].fills],
                        [(labels[2], labels[3]), (labels[4], labels[5])],
                    )
                    self.assertEqual(
                        [(e["end"], e["side"]) for e in buy + sell if e["rule"] == name],
                        [(ends[2], "buy"), (ends[4], "sell")],
                    )
