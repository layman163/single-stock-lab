"""Offline checks for bar-based strategy timing, execution and calendar parity."""

from datetime import datetime, timedelta
import math
from pathlib import Path
import statistics
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bar_rules as rules
import intraday
from stocklab.market import Bar
from stocklab.research import SCENARIOS, Study


def stamps(n):
    opening = datetime(2025, 3, 3, 9, 30)
    return [
        (opening + timedelta(days=i // 78, minutes=5 * (i % 78))).strftime("%Y-%m-%d %H:%M")
        for i in range(n)
    ]


def bar(day, price, month_end=False):
    return Bar(day, price, price, price, price, 1000, 1, 0, "", month_end, price, 1)


def simulate(levels, names, offset=0, interval=21, scenario="base", reference=()):
    labels = stamps(len(levels))
    bars = [bar(label[:10], p) for label, p in zip(labels, levels)]
    books, _ = intraday.compare(
        bars,
        offset,
        (),
        reference,
        names,
        10000,
        SCENARIOS[scenario],
        labels[offset:],
        cadence=rules.Cadence(interval, 78),
    )
    return books


class BarRuleTests(unittest.TestCase):
    def test_configuration(self):
        self.assertIsNone(rules.plan({}))
        self.assertIsNone(rules.plan(dict(timeframe="5Min", strategy_mode="calendar")))
        for frame in ("1Min", "5Min", "15Min", "30Min", "1Hour"):
            self.assertEqual(rules.plan(dict(timeframe=frame)), 21)
            for n in (1, 252):
                self.assertEqual(rules.plan(dict(timeframe=frame, rebalance_bars=n)), n)
        for invalid in (0, 253, True, 1.5, "21"):
            with self.assertRaises(ValueError):
                rules.plan(dict(timeframe="5Min", rebalance_bars=invalid))
        with self.assertRaises(ValueError):
            rules.plan(dict(timeframe="1Day", strategy_mode="bars"))
        for currency, counts in (
            ("USD", [390, 78, 26, 13, 7]),
            ("HKD", [330, 66, 22, 11, 6]),
            ("CNY", [238, 48, 16, 8, 4]),
        ):
            self.assertEqual([rules.bars_per_day(currency, m) for m in [1, 5, 15, 30, 60]], counts)

    def test_warmup_does_not_shift_clock_or_add_orders(self):
        prices = [100 + i / 100 for i in range(300)]
        labels = stamps(len(prices))
        c = rules.Cadence(21, 78)
        for rule, offset, first in (
            ("month", 0, 190),
            ("month", 188, 22),
            ("month", 189, 1),
            ("mom", 0, 253),
            ("mom", 252, 1),
            ("vol", 0, 64),
            ("trendvol", 0, 190),
            ("w75", 137, 1),
        ):
            for scenario, delay in (("base", 0), ("lag", 1)):
                with self.subTest(rule=rule, offset=offset, scenario=scenario):
                    self.assertEqual(c.earliest_fill(rule, offset, delay), first + delay)
                    end = offset + first + delay
                    book = simulate(prices[: end + 1], [rule], offset, scenario=scenario)[rule]
                    self.assertEqual(book.path[0].shares, 0)
                    (fill,) = book.fills
                    self.assertEqual(
                        (fill.signal, fill.day), (labels[end - 1 - delay], labels[end])
                    )
                    if end - offset >= 2:
                        self.assertFalse(
                            simulate(prices[:end], [rule], offset, scenario=scenario)[rule].fills
                        )

    def test_selected_close_grid_and_momentum_anchor(self):
        c = rules.Cadence(3, 78)
        prices = [500.0] * 37
        prices[::3] = [120.0] + [80.0] * 11 + [100.0]
        labels = stamps(len(prices))
        # Non-sampled bars would invert the trend. Momentum uses the exact 36-bar lag.
        self.assertEqual(c.signals("month", prices, 36, labels[36:]), [1])
        self.assertEqual(c.signals("mom", prices, 36, labels[36:]), [-1])
        self.assertEqual(c.signals("month", [10.0] * 37, 36, labels[36:]), [-1])
        for rule, weight in (("w50", 0.5), ("w75", 0.75), ("w90", 0.9)):
            self.assertEqual(
                c.signals(rule, prices, 30, labels[30:]), [weight, 0, 0, weight, 0, 0, weight]
            )

    def test_all_signal_prefixes_ignore_future_extremes(self):
        prices = [100 + 3 * math.sin(i / 11) for i in range(310)]
        labels = stamps(len(prices))
        c = rules.Cadence(7, 78)
        offset = 23
        for stop in (24, 86, 87, 108, 270):
            prefix = prices[:stop]
            extended = prefix + [1e8, 0.0001] * 20
            for name in sorted(rules.PERIODIC):

                def states(values):
                    return c.signals(
                        name,
                        values,
                        offset,
                        labels[offset : len(values)],
                        list(zip(labels, values)),
                    )

                self.assertEqual(states(prefix), states(extended)[: stop - offset], (name, stop))

    def test_flat_fractional_prices_do_not_start_a_trend(self):
        c = rules.Cadence(1, 78)
        # fsum([12.81] * 10) / 10 rounds one ULP below the latest unchanging price.
        prices, labels = [12.81] * 64, stamps(64)
        for name in ("month", "trendvol", "market"):
            self.assertEqual(
                c.signals(name, prices, 63, labels[63:], list(zip(labels, prices))), [-1]
            )

    def test_appending_bars_does_not_change_fills_or_equity_before_cutoff(self):
        names = sorted(rules.PERIODIC | {"hold", "core"})
        history = [100 + 5 * math.cos(i / 8) for i in range(215)]
        future = history + [180.0, 20.0] * 20
        labels = stamps(len(future))

        def books(values):
            return simulate(
                values, names, 17, interval=7, scenario="lag", reference=list(zip(labels, values))
            )

        short, long = books(history), books(future)
        cutoff = labels[len(history) - 1]
        for name in names:
            with self.subTest(rule=name):
                self.assertEqual(short[name].path, [p for p in long[name].path if p.day <= cutoff])
                self.assertEqual(
                    short[name].fills, [f for f in long[name].fills if f.day <= cutoff]
                )

    def test_volatility_uses_last_63_returns_and_full_session_scaling(self):
        prices = [1000.0, 100.0] + [101.0 if i % 2 == 0 else 100.0 for i in range(63)]
        returns = [prices[i] / prices[i - 1] - 1 for i in range(2, 65)]
        labels = stamps(65)
        for slots in (7, 78, 390):
            c = rules.Cadence(1, slots)
            result = c.signals("vol", prices, 0, labels)
            self.assertEqual(result[:63], [0] * 63)
            self.assertAlmostEqual(
                result[-1], 0.2 / (statistics.stdev(returns) * math.sqrt(252 * slots))
            )
            self.assertEqual(c.metadata()["annualization_bars"], 252 * slots)
            flat = c.signals("vol", [10.0] * 64, 63, labels[63:64])[0]
            self.assertIs(type(flat), float)  # int 1 would be entry-only in Ledger.size
            self.assertEqual(flat, 1.0)
            self.assertEqual(c.signals("trendvol", [10.0] * 64, 63, labels[63:64]), [-1])
            self.assertEqual(c.signals("trendvol", [10.0] * 63, 62, labels[62:63]), [0])

    def test_market_uses_its_own_warmup_and_exact_timestamp(self):
        labels = stamps(16)
        # Starting from label 10, skip a missing benchmark print at label 11.
        # The following decline must not be used to exit one bar early.
        ref = [(t, 100 + i if i <= 10 else 80) for i, t in enumerate(labels) if i != 11]
        c = rules.Cadence(1, 78)
        actual = c.signals("market", [100.0] * 6, 0, labels[10:], ref)
        self.assertEqual(actual[:3], [1, 0, -1])
        self.assertEqual(c.signals("market", [100.0] * 6, 0, labels[10:], ref[-3:]), [0] * 6)
        book = simulate([100.0] * 16, ["market"], 10, 1, reference=ref)["market"]
        self.assertEqual(
            [(f.signal, f.day) for f in book.fills],
            [(labels[10], labels[11]), (labels[12], labels[13])],
        )

    def test_target_weight_is_capped_below_twenty_percent_annual_volatility(self):
        c = rules.Cadence(1, 78)
        # 31 pairs of +/- one standard deviation plus one zero return.
        for annual, expected in ((0.10, 1.0), (0.20, 1.0), (0.40, 0.50)):
            step = annual / math.sqrt(252 * 78)
            prices = [100.0]
            for change in [step, -step] * 31 + [0]:
                prices.append(prices[-1] * (1 + change))
            (weight,) = c.signals("vol", prices, 63, stamps(64)[63:])
            self.assertIs(type(weight), float)
            self.assertAlmostEqual(weight, expected)

    def test_stage_stops_after_twelve_budget_steps_and_core_uses_both_legs(self):
        prices = [100.0] * 270
        labels = stamps(len(prices))
        stage = simulate(prices, ["stage"], offset=7)["stage"]
        self.assertEqual(stage.steps, 12)
        self.assertEqual([f.day for f in stage.fills], [labels[8 + i * 21] for i in range(12)])
        self.assertEqual(stage.shares, 99)
        rising = [100 + i / 100 for i in range(270)]
        core = simulate(rising, ["core"])["core"]
        self.assertEqual(
            [(f.leg, f.day) for f in core.fills], [("hold", labels[1]), ("month", labels[190])]
        )
        self.assertEqual(core.path[0].equity, 1000000)
        self.assertEqual(core.path[-1].shares, sum(f.units for f in core.fills))

    def test_calendar_mode_reproduces_native_daily_ledger(self):
        labels = [(datetime(2024, 1, 1) + timedelta(days=i)).date().isoformat() for i in range(500)]
        bars = [
            bar(d, 100 + 8 * math.sin(i / 50), d[5:7] != labels[min(i + 1, 499)][5:7])
            for i, d in enumerate(labels)
        ]
        reference = [bar(b.day, 100 + i / 10, b.month_end) for i, b in enumerate(bars)]
        names = sorted(rules.PERIODIC | {"core", "hold"})
        expected = Study("DUMMY", tuple(bars), tuple(reference)).compare(names, start=labels[43])
        actual, _ = intraday.compare(
            bars, 43, bars, reference, names, 10000, SCENARIOS["base"], labels[43:], cadence=None
        )
        for name in names:
            self.assertEqual(actual[name].path, expected[name].path, name)
            self.assertEqual(actual[name].fills, expected[name].fills, name)


if __name__ == "__main__":
    unittest.main()
