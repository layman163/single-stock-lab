"""Composition is a signal operation, not an average of finished portfolio returns."""

import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import combinations
from intraday_presets import INTRADAY_CLASSICS
import server
from strategy_params import CLASSICS, COMBINATION, DIRECTIONAL, SCHEMA


def config(method, *rules, **opts):
    members = [dict(rule=k) for k in rules]
    if method == "weighted":
        for m in members:
            m["weight"] = 1
    return dict(method=method, name="示例 1", members=members, **opts)


def request(p, **extra):
    return dict(rules=["combo1", *extra], strategy_params={"combo1": p, **extra})


def params(p):
    return server.settings(request(p))["strategy_params"]["combo1"]


class CombinationTests(unittest.TestCase):
    def test_classic_snapshots_round_trip_on_every_timeframe(self):
        # Previously saved daily recipes must still work on any chart.
        self.assertEqual(tuple(CLASSICS), tuple(f"combo{i}" for i in range(5, 11)))
        self.assertEqual(COMBINATION["classics"], CLASSICS)
        for frame in server.minute_store.LABELS:
            with self.subTest(timeframe=frame):
                body = dict(timeframe=frame, rules=list(CLASSICS), strategy_params=CLASSICS)
                resolved = server.settings(body)["strategy_params"]
                for key, preset in CLASSICS.items():
                    self.assertEqual(resolved[key], preset)
                    for member, original in zip(resolved[key]["members"], preset["members"]):
                        self.assertIsNot(member["params"], original["params"])

    def test_classics_run_beside_all_four_saved_combinations(self):
        saved = {
            f"combo{i}": dict(config("all", "cross", "rsi"), name=f"自选 {i}")
            for i in range(1, 5)
        }
        plans = {**saved, **CLASSICS}
        self.assertEqual(tuple(COMBINATION["ids"]), tuple(plans))
        with TemporaryDirectory() as tmp, patch.object(server, "RUNS", Path(tmp)):
            result = server.run(dict(prices=None, rules=list(plans), strategy_params=plans))
        self.assertTrue(result["meta"]["demo"])
        self.assertEqual(set(result["curves"]), {"hold", *plans})
        status = result["meta"]["combination_status"]
        self.assertEqual(set(status), set(plans))
        for key, preset in CLASSICS.items():
            with self.subTest(combo=key):
                self.assertEqual(status[key]["first_ready"], result["dates"][0])
                self.assertEqual(status[key]["waiting"], [])
                fills = [f for f in result["fills"] if f["rule"] == key]
                targets = {
                    "combo6": {0.6, 0.8, 1.0},
                    "combo10": {0.9, 1.0},
                }.get(key, {0.0, 1.0})
                self.assertEqual({f["target"] for f in fills}, targets)
                for fill in fills:
                    levels = fill["member_targets"]
                    self.assertEqual(set(levels), {m["rule"] for m in preset["members"]})
                    if key == "combo6":
                        expected = 0.6 + 0.2 * (levels["ma200"] + levels["channel"])
                    elif key == "combo10":
                        expected = 0.9 + 0.1 * levels["ma200"]
                    elif key == "combo9":
                        expected = float(sum(levels.values()) >= 2)
                    else:
                        expected = float(any(levels.values()))
                    self.assertAlmostEqual(fill["target"], expected)

    def test_catalog_members_have_valid_contracts(self):
        self.assertEqual(set(SCHEMA), set(COMBINATION["members"]))
        self.assertEqual(len(SCHEMA), 26)
        self.assertEqual(len(DIRECTIONAL), 18)
        for name in SCHEMA:
            other = "adx" if name != "adx" else "macd"
            p = params(config("weighted", name, other))
            self.assertEqual(p, params(p))
            if name in DIRECTIONAL:
                p = params(config("vote", name, other, threshold=1))
                self.assertEqual(p, params(p))

    def test_invalid_requests_fail_before_market_access(self):
        good = config("all", "cross", "rsi")
        invalid = [
            {},
            None,
            0,
            dict(good, name="<img>"),
            dict(good, name="=a"),
            dict(good, name="a" * 17),
            dict(good, method="unknown"),
            dict(good, method=[]),
            dict(good, threshold=1),
            dict(good, members=[{}, {}]),
            dict(good, members=[None, []]),
            dict(good, members=[dict(rule="rsi", params={"buy": 80}), dict(rule="cci")]),
            dict(good, members=[dict(rule="mfi", params={"sell": 10}), dict(rule="cci")]),
            dict(good, members=[dict(rule="cmf", params={"threshold": True}), dict(rule="cci")]),
            config("all", "hold", "rsi"),
            config("any", "rsi", "vol"),
            config("all", "unknown", "macd"),
            config("all", "cross", "combo2"),
            config("all", "cross", "cross"),
            config("all", "rsi"),
            config("all", "macd", "rsi", "band", "cci", "cmf", "mfi", "adx"),
            dict(good, method="weighted"),
        ]
        for value in (None, False, 0, 3, 1.5):
            invalid.append(dict(good, method="vote", threshold=value))
        for value in (0, 101, True, 1.2, "20"):
            p = config("weighted", "w75", "rsi")
            p["members"][1]["weight"] = value
            invalid.append(p)
        with patch.object(server.marketdata, "load") as fetch:
            cases = [request(p) for p in invalid] + [
                dict(rules=None),
                dict(rules=["combo1"]),
                request(good, combo2=good),
                dict(rules=["combo1", "combo1"]),
            ]
            for body in cases:
                with self.subTest(body=body), self.assertRaises(server.Invalid):
                    server.run(dict(body, ticker="TEST"))
            fetch.assert_not_called()

    def test_unsupported_mixed_benchmark_feeds_fail_loudly(self):
        combo = config("any", "market", "ma200")
        with self.assertRaisesRegex(server.Invalid, "基准趋势"):
            server.settings(request(combo, market={"mode": "bars"}))

    def test_entry_votes_persist_and_warmup_is_per_close(self):
        for method, opts, expected in [
            ("all", {}, [0, 0, 1, -1, 0, 0]),
            ("any", {}, [0, 1, 0, 0, 0, -1]),
            ("vote", {"threshold": 2}, [0, 1, 0, 0, -1, 0]),
        ]:
            p = params(config(method, "channel", "rsi", "macd", **opts))
            state = combinations.seed(p, [0] * 3)
            results = []
            for i, signals in enumerate(
                [(1, 1, 0), (0, 0, 0), (0, 0, 1), (0, -1, 0), (0, 0, -1), (-1, 0, 0)]
            ):
                results.append(combinations.step(p, state, signals, [True, True, i >= 1]))
                state = json.loads(json.dumps(state))
            self.assertEqual(results, expected)

    def test_weighted_target_changes_once_per_close(self):
        p = params(config("weighted", "hold", "stage", "core", "vol"))
        state = combinations.seed(p, [0] * 4)

        def advance(s):
            return combinations.step(p, state, s, [True, False, False, False])

        self.assertEqual(advance([1, 1, 0, 0]), 0)
        self.assertAlmostEqual(advance([1, 0, 1, 0.25]), (1 + 1 / 12 + 1 + 0.25) / 4)
        self.assertEqual(advance([1, 0, 1, 0.25]), 0)
        self.assertAlmostEqual(advance([1, 1, -1, 0.25]), (1 + 2 / 12 + 0.5 + 0.25) / 4)
        self.assertEqual(advance([1, 0, 0, 0]), 0)

    def test_ledger_has_lagged_signal_reasons_and_unfilled_last_decision(self):
        p = config("weighted", "ma200", "cross")
        p["members"][0].update(weight=3, params={"period": 2})
        p["members"][1]["params"] = {"fast": 2, "slow": 3}
        quotes = "Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate\n"
        quotes += "".join(
            f"AAA,2024-01-0{i},{x},{x},{x},{x},1000,1,0,\n"
            for i, x in enumerate([100, 101, 102, 103, 102, 101, 105], 1)
        )
        with TemporaryDirectory() as tmp, patch.object(server, "RUNS", Path(tmp)):
            r = server.run(dict(request(p), prices=quotes, scenario="lag"))
            with (Path(tmp) / r["id"] / "decisions.csv").open(encoding="utf-8-sig") as f:
                changes = list(csv.DictReader(f))
            self.assertEqual(changes[-1]["signal"], r["dates"][-1])
            fills = [x for x in r["fills"] if x["rule"] == "combo1"]
            self.assertGreater(len(changes), len(fills))
            self.assertTrue(fills)
            for f in fills:
                expected = next(row for row in changes if row["signal"] == f["signal"])
                self.assertEqual(r["dates"].index(f["day"]) - r["dates"].index(f["signal"]), 2)
                self.assertEqual(f["member_targets"], json.loads(expected["member_targets"]))
                self.assertEqual(f["target"], float(expected["target"]))
                self.assertEqual(
                    f["target"],
                    (3 * f["member_targets"]["ma200"] + f["member_targets"]["cross"]) / 4,
                )


class TunedClassicTests(unittest.TestCase):
    @staticmethod
    def frozen_recipes():
        # Independent copies of the six selected recipes, without display names.
        def member(rule, weight=None, **settings):
            value = dict(rule=rule, params=settings)
            if weight is not None:
                value["weight"] = weight
            return value

        def recipe(method, *members, **settings):
            return dict(method=method, members=list(members), **settings)

        return {
            "combo5": recipe(
                "any",
                member("cross", fast=20, slow=60),
                member("macd", fast=8, slow=17, signal=9),
            ),
            "combo6": recipe(
                "weighted",
                member("hold", 60, allocation=100),
                member("ma200", 20, period=200),
                member("channel", 20, entry=20, exit=10),
            ),
            "combo7": recipe(
                "any", member("ma200", period=200), member("rsi", period=2, buy=10, sell=70)
            ),
            "combo8": recipe(
                "any",
                member("band", period=20, multiplier=2),
                member("rsi", period=5, buy=30, sell=50),
                member("ma200", period=200),
            ),
            "combo9": recipe(
                "vote",
                member("ma200", period=200),
                member("adx", period=14, threshold=30),
                member("cmf", period=60, threshold=0),
                threshold=2,
            ),
            "combo10": recipe(
                "weighted", member("hold", 90, allocation=100), member("ma200", 10, period=200)
            ),
        }

    def test_classic_catalog_matches_frozen_recipes(self):
        expected = self.frozen_recipes()
        self.assertNotIn("trials", COMBINATION)
        self.assertEqual(set(CLASSICS), set(expected))
        daily = server.settings(dict(rules=list(expected)))["strategy_params"]
        for key, recipe in expected.items():
            with self.subTest(combo=key):
                self.assertEqual(CLASSICS[key], dict(recipe, name=CLASSICS[key]["name"]))
                self.assertEqual(daily[key], CLASSICS[key])

    def test_default_recipes_follow_the_selected_timeframe(self):
        selected = INTRADAY_CLASSICS
        self.assertEqual(len({json.dumps(c, sort_keys=True) for c in selected.values()}), 5)
        self.assertEqual(set(selected), set(server.minute_store.PERIODS))
        self.assertEqual(COMBINATION["intraday_classics"], selected)
        for frame, recipes in {**selected, "1Day": CLASSICS}.items():
            with self.subTest(timeframe=frame):
                self.assertEqual(set(recipes), set(CLASSICS))
                if frame != "1Day":
                    self.assertNotEqual(recipes, CLASSICS)
                body = dict(timeframe=frame, rules=list(CLASSICS))
                defaults = server.settings(body)["strategy_params"]
                catalog = COMBINATION["intraday_classics"].get(frame, CLASSICS)
                for key, recipe in recipes.items():
                    self.assertEqual(defaults[key], recipe)
                    self.assertIsNot(
                        defaults[key]["members"][0]["params"], catalog[key]["members"][0]["params"]
                    )
                    self.assertEqual(recipe["method"], CLASSICS[key]["method"])
                    self.assertEqual(recipe.get("threshold"), CLASSICS[key].get("threshold"))
                    self.assertEqual(
                        [m["rule"] for m in recipe["members"]],
                        [m["rule"] for m in CLASSICS[key]["members"]],
                    )

    def test_user_overrides_only_replace_the_specified_slot(self):
        frame = "15Min"
        recipes = COMBINATION["intraday_classics"][frame]
        custom = config("all", "cross", "rsi")
        body = dict(
            timeframe=frame, rules=["combo5", "combo6"], strategy_params={"combo5": custom}
        )
        resolved = server.settings(body)["strategy_params"]
        self.assertEqual(resolved["combo5"], params(custom))
        self.assertEqual(resolved["combo6"], recipes["combo6"])
        self.assertEqual(
            server.settings(dict(body, strategy_params={}))["strategy_params"]["combo5"],
            recipes["combo5"],
        )
        for malformed in (None, {}):
            with self.subTest(value=malformed), self.assertRaises(server.Invalid):
                server.settings(dict(body, strategy_params={"combo5": malformed}))

    def test_classic_accounts_match_independent_daily_runs(self):
        with TemporaryDirectory() as tmp, patch.object(server, "RUNS", Path(tmp)):
            report = server.run(dict(prices=None, rules=list(CLASSICS), strategy_params=CLASSICS))
            meta = report["meta"]
            self.assertTrue(meta["demo"])
            self.assertEqual(meta["timeframe"], "1Day")
            self.assertEqual(set(meta["combination_status"]), set(CLASSICS))
            self.assertEqual(set(report["curves"]), {"hold", *CLASSICS})
            for key, recipe in self.frozen_recipes().items():
                with self.subTest(combo=key):
                    single = server.run(request(dict(recipe, name="独立复核")))
                    self.assertEqual(report["dates"], single["dates"])
                    self.assertEqual(report["curves"][key], single["curves"]["combo1"])
                    for field in ("results", "combination_status"):
                        self.assertEqual(meta[field][key], single["meta"][field]["combo1"])
                    expected = [
                        dict(fill, rule=key, leg=key)
                        for fill in single["fills"]
                        if fill["rule"] == "combo1"
                    ]
                    self.assertTrue(expected)
                    self.assertEqual([f for f in report["fills"] if f["rule"] == key], expected)
