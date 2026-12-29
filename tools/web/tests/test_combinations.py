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
import server
from strategy_params import COMBINATION, DIRECTIONAL, SCHEMA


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
    def test_catalog_members_have_valid_contracts(self):
        self.assertEqual(set(SCHEMA), set(COMBINATION["members"]))
        self.assertEqual(len(SCHEMA), 24)
        self.assertEqual(len(DIRECTIONAL), 16)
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
