"""Offline checks for independent strategy parameters and legacy defaults."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocklab.rules import RULES
from minute_store import PeriodError
from strategy_params import PERIODIC, SCHEMA, resolve


class StrategyParamTests(unittest.TestCase):
    def test_ui_schema_and_exact_daily_defaults(self):
        self.assertEqual(
            tuple(SCHEMA),
            RULES + ("supertrend", "adx", "stochastic", "cci", "mfi", "cmf", "chandelier", "kama"),
        )
        self.assertEqual(json.loads(json.dumps(SCHEMA, allow_nan=False)), SCHEMA)
        expected = {
            "hold": dict(allocation=100),
            "w50": dict(weight=50),
            "w75": dict(weight=75),
            "w90": dict(weight=90),
            "stage": dict(steps=12),
            "core": dict(samples=10, core_weight=50),
            "month": dict(samples=10),
            "market": dict(samples=10),
            "mom": dict(steps=12),
            "vol": dict(vol_window=63, target=20, cap=100),
            "trendvol": dict(samples=10, vol_window=63, target=20, cap=100),
            "cross": dict(fast=20, slow=60),
            "ma200": dict(period=200),
            "macd": dict(fast=12, slow=26, signal=9),
            "channel": dict(entry=55, exit=20),
            "rsi": dict(period=14, buy=30, sell=50),
            "band": dict(period=20, multiplier=2),
            "pullback": dict(long=200, short=5, rsi_period=2, buy=10),
            "supertrend": dict(period=10, multiplier=3),
            "adx": dict(period=14, threshold=25),
            "stochastic": dict(period=14, smooth=3, buy=20, sell=80),
            "cci": dict(period=20, buy=-100, sell=0),
            "mfi": dict(period=14, buy=20, sell=80),
            "cmf": dict(period=20, threshold=5),
            "chandelier": dict(entry=20, period=22, multiplier=3),
            "kama": dict(period=10, fast=2, slow=30),
        }
        self.assertEqual(PERIODIC, set(RULES[1:11]))
        for name in PERIODIC:
            expected[name]["mode"] = "calendar"
        self.assertEqual(resolve({}, SCHEMA), expected)
        for fields in SCHEMA.values():
            for spec in fields.values():
                self.assertEqual(set(spec), {"label", "default", "min", "max", "unit", "step"})

    def test_partial_overrides_independent_of_other_strategies_and_requests(self):
        original = resolve({"timeframe": "15Min"}, RULES)
        edited = resolve(
            dict(
                timeframe="15Min",
                strategy_params={
                    "core": {"core_weight": 28, "samples": 5, "interval": 3},
                    "w75": {"weight": 60},
                    "vol": {"target": 9, "mode": "calendar"},
                    "band": {"multiplier": 1.7},
                    "channel": {"entry": 5, "exit": 30},
                },
            ),
            RULES,
        )
        self.assertEqual(edited["core"], dict(core_weight=28, samples=5, mode="bars", interval=3))
        self.assertEqual(edited["w75"], dict(weight=60, mode="bars", interval=21))
        self.assertEqual(edited["vol"], dict(vol_window=63, target=9, cap=100, mode="calendar"))
        self.assertEqual(edited["band"], dict(period=20, multiplier=1.7))
        self.assertEqual(edited["channel"], dict(entry=5, exit=30))
        self.assertEqual(
            {k for k in RULES if edited[k] != original[k]},
            {"core", "w75", "vol", "band", "channel"},
        )
        edited["month"]["samples"] = 59
        self.assertEqual(edited["market"]["samples"], 10)
        self.assertEqual(resolve({"timeframe": "15Min"}, RULES), original)

    def test_schedules_preserve_legacy_defaults_and_round_trip(self):
        for frame in ("1Min", "5Min", "15Min", "30Min", "1Hour"):
            for n in (1, 21, 252):
                request = dict(timeframe=frame, rebalance_bars=n)
                params = resolve(request, RULES)
                for key in PERIODIC:
                    self.assertEqual((params[key]["mode"], params[key]["interval"]), ("bars", n))
                self.assertEqual(resolve({**request, "strategy_params": params}, RULES), params)
            self.assertEqual(
                resolve(dict(timeframe=frame, strategy_mode="calendar"), RULES), resolve({}, RULES)
            )
        for request in (dict(timeframe="1Day"), dict(timeframe="1Min", strategy_mode="calendar")):
            p = resolve(
                dict(
                    **request,
                    strategy_params={
                        "stage": {"mode": "bars"},
                        "mom": {"mode": "bars", "interval": 8},
                    },
                ),
                ["stage", "mom", "w90"],
            )
            self.assertEqual(p["stage"]["interval"], 21)
            self.assertEqual(p["mom"]["interval"], 8)
            self.assertEqual(p["w90"], dict(mode="calendar", weight=90))

    def test_invalid_formats_fields_modes_and_relationships(self):
        for invalid in (
            False,
            [],
            "",
            None,
            0,
            {"hold": []},
            {"vol": None},
            {"w75": "75"},
            {"unknown": {}},
            {"hold": {"weight": 10}},
            {"hold": {"mode": "bars"}},
            {"cross": {"interval": 5}},
            {"vol": {"mode": "unknown"}},
            {"w50": {"mode": []}},
            {"mom": {"mode": "calendar", "interval": 3}},
            {"rsi": {"buy": 50}},
            {"rsi": {"sell": 20}},
            {"macd": {"fast": 26}},
            {"cross": {"slow": 19}},
            {"pullback": {"long": 5}},
            {"band": {"multiplier": 2.51}},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(PeriodError):
                resolve({"strategy_params": invalid}, RULES)
        with self.assertRaises(PeriodError):
            resolve({"strategy_params": {"rsi": {"period": 12}}}, ["hold"])
        with self.assertRaises(PeriodError):
            resolve({}, ["unknown"])

    def test_all_numeric_fields_reject_bad_types_and_ranges(self):
        for name, fields in SCHEMA.items():
            specs = dict(fields)
            if name in PERIODIC:
                specs["interval"] = dict(min=1, max=252, step=1)
            for key, spec in specs.items():
                bad = [
                    True,
                    False,
                    None,
                    {},
                    [],
                    "22",
                    float("inf"),
                    float("-inf"),
                    float("nan"),
                    10**500,
                    spec["min"] - spec["step"],
                    spec["max"] + spec["step"],
                ]
                if spec["step"] == 1:
                    bad.extend([2.0, 2.5])
                for value in bad:
                    with self.subTest(name=name, field=key, value=value):
                        with self.assertRaises(PeriodError):
                            resolve(
                                dict(timeframe="5Min", strategy_params={name: {key: value}}), [name]
                            )
        for step in range(1, 101):
            p = dict(band={"multiplier": step / 10})
            self.assertEqual(
                resolve({"strategy_params": p}, ["band"])["band"]["multiplier"], step / 10
            )


if __name__ == "__main__":
    unittest.main()
