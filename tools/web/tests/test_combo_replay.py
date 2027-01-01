"""The readout must use combined targets at the cursor, not today's holdings or raw votes."""

import csv
from datetime import date, timedelta
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocklab.market import FIELDS
import server


def sample(closes):
    lines = [",".join(FIELDS)]
    for i, x in enumerate(closes):
        d = date(2024, 1, 22) + timedelta(days=i)
        lines.append(f"TEST,{d},{x},{x},{x},{x},1000,1,0,")
    return "\n".join(lines)


def member(rule, **params):
    return dict(rule=rule, params=params)


def frames(result, key):
    trace = result["chart"]["combinations"][key]
    changes = {i: (target, members, action) for i, target, members, action in trace["changes"]}
    for i, actual in enumerate(trace["actual"]):
        if i in changes:
            target, levels, _ = changes[i]
        yield target, levels, i in changes and changes[i][2], actual


class ComboReplayTest(unittest.TestCase):
    def setUp(self):
        self.runs = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(server, "RUNS", self.runs))
        self.config = dict(
            name="双确认",
            method="all",
            members=[member("ma200", period=2), member("channel", entry=3, exit=2)],
        )
        self.prices = [100, 101, 102, 103, 102, 101, 100, 99, 103]

    def replay(self, *, prices=None, p=None, **kw):
        return server.run(
            dict(
                prices=sample(prices or self.prices),
                rules=["combo1"],
                strategy_params={"combo1": p or self.config},
                **kw,
            )
        )

    def test_hold_vote_survives_neutral_and_target_precedes_fill(self):
        result = self.replay()
        ticks = list(frames(result, "combo1"))
        self.assertEqual(len(ticks), len(result["dates"]))
        self.assertEqual(ticks[0], (None, [None, None], False, 0))
        self.assertEqual(ticks[2], (None, [10000, None], False, 0))
        self.assertEqual(ticks[3], (10000, [10000, 10000], True, 0))
        self.assertEqual(ticks[4][:3], (0, [0, 10000], True))
        self.assertGreater(ticks[4][3], 9000)
        self.assertEqual(ticks[5], (0, [0, 0], False, 0))
        self.assertEqual(ticks[-1], (10000, [10000, 10000], True, 0))
        self.assertEqual(len([x for x in ticks if x[2]]), 3)
        self.assertEqual(len([f for f in result["fills"] if f["rule"] == "combo1"]), 2)

    def test_cash_limits_and_execution_lag_change_exposure_only(self):
        a = list(frames(self.replay(), "combo1"))
        b = list(frames(self.replay(scenario="lag"), "combo1"))
        c = list(frames(self.replay(capital=1), "combo1"))
        for trial in (b, c):
            self.assertEqual([x[:3] for x in trial], [x[:3] for x in a])
        self.assertEqual(b[4][3], 0)
        self.assertGreater(b[5][3], 0)
        self.assertTrue(all(row[3] == 0 for row in c))

    def test_weighted_no_directional_rows_and_export_match_ledger(self):
        combo = dict(
            name="固定配比",
            method="weighted",
            members=[
                dict(member("hold", allocation=30), weight=2),
                dict(member("w75", weight=90, mode="bars", interval=2), weight=1),
            ],
        )
        result = self.replay(p=combo)
        trace = result["chart"]["combinations"]["combo1"]
        self.assertEqual(trace["changes"], [[0, 5000, [3000, 9000], True]])
        self.assertTrue(all(row["reference"] for row in result["chart"]["rows"]))
        folder = self.runs / result["id"]
        with (folder / "daily.csv").open(encoding="utf-8-sig") as f:
            known = [
                round(int(row["exposure"]) * 10000 / int(row["equity"]))
                for row in csv.DictReader(f)
                if row["rule"] == "combo1"
            ]
        self.assertEqual(trace["actual"], known)
        self.assertGreater(len(set(known)), 2)
        self.assertNotIn("chart", json.loads((folder / "summary.json").read_text()))

    def test_prefix_no_future_changes_and_combos_independent(self):
        original = self.replay()
        longer = self.replay(prices=self.prices + [200, 130, 199])
        self.assertEqual(
            list(frames(original, "combo1")), list(frames(longer, "combo1"))[: len(self.prices)]
        )
        pair = server.run(
            dict(
                prices=sample(self.prices),
                rules=["combo1", "combo2"],
                strategy_params={
                    "combo1": self.config,
                    "combo2": dict(self.config, name="任选", method="any"),
                },
            )
        )
        self.assertEqual(list(frames(original, "combo1")), list(frames(pair, "combo1")))
        self.assertNotEqual(list(frames(pair, "combo1")), list(frames(pair, "combo2")))
