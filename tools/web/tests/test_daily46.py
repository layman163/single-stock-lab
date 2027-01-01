"""Check Ludoon and Backtest-lab target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily46 as source
import verify_daily46 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily46(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "fe99e2f028cf027790abc036aad9534a43bceb86f27390c8afc9315ba6871517",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 24)
        bars = {
            m: batch.lab.studio.history({**batch.bt.market(m, 768), "years": 0})[1]
            for m in batch.bt.MODES
        }
        rows = {
            r["entry"].split("_", 1)[1]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {n for n, r in rows.items() if not r["fills"]},
            set(),
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 239)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 883)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 789)
        self.assertEqual(sum(c["rejected"] for c in probes), 1154)
        signatures = set()
        for name, row in rows.items():
            with self.subTest(name=name):
                owner, path, _, description, step = source.RULES[name]
                repo, sha, license_hash, author, license_id, framework = source.PROJECTS[owner]
                self.assertEqual(
                    row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{sha}/{path}"
                )
                self.assertEqual(
                    (row["license"], row["author"], row["framework"]),
                    (license_id, author, framework),
                )
                self.assertEqual(set(row["sourceFiles"]), set(source.FILES[owner]) | {path})
                self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
                self.assertEqual(row["sourceFiles"][path], row["sourceSha256"])
                start, end = row["sourceLines"]
                self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
                self.assertIn(signal(name, step), row["code"])
                for phrase in (
                    description,
                    source.COSTS[owner],
                    "原成本及收益不可直接比较",
                    source.DISCLOSURES[name],
                ):
                    self.assertIn(phrase, row["note"])
                signature = []
                for m, market in bars.items():
                    live = make_stream(name)
                    targets = [
                        live.step(date.fromisoformat(day), *prices) for day, *prices in market
                    ]
                    np.testing.assert_allclose(targets, data[row["id"]][m], atol=1e-12, rtol=0)
                    self.assertTrue(all(0 <= v <= 1 for v in targets))
                    signature.extend(targets)
                self.assertNotIn(tuple(signature), signatures)
                signatures.add(tuple(signature))

        self.assertIn("17759", rows["Qma_slope"]["note"])
        self.assertIn("30/304", rows["Qtrend_with_stop"]["note"])
        self.assertIn("拒单后不补单", rows["BTurtle"]["note"])

    def test_rejected_order_retry_depends_on_rebalancing(self):
        bars = [(None, p, p, p, p, 1) for p in (100, 120, 80, 80, 80)]

        def run(framework):
            return batch.account_for({"framework": framework})(bars, [1, 1, 1, 0.5, 0.5], 10050)

        states, _, _, fills, rejected, _ = run("LabGuards")
        self.assertEqual([q for q, _ in states], [0, 0, 0, 0, 62])
        self.assertEqual(rejected, 1)
        self.assertEqual(fills, [[4, 62, 80, 2.48, "Market"]])
        self.assertEqual(run("Ludoon")[3][0], [2, 83, 80, 3.32, "Market"])

    def test_slope_has_a_flat_exit(self):
        live = make_stream("Qma_slope")
        tape = [live.step(None, p, p, p, p, 1) for p in [100] * 109 + [110] + [90] * 2]
        self.assertEqual(tape[-4:], [0, 1, 0, 0])

    def test_weekday_and_season_are_signal_dates(self):
        for name, expected in [("Qsell_in_may", [1, 0, 0]), ("BWeekdayEffect", [0, 1, 0])]:
            live = make_stream(name)
            self.assertEqual(
                [
                    live.step(day, 1, 1, 1, 1, 1)
                    for day in [date(2020, 4, 30), date(2020, 5, 1), date(2020, 5, 4)]
                ],
                expected,
            )
