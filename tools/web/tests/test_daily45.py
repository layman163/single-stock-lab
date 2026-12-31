"""Check Backtest-lab target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily45 as source
import verify_daily45 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily45(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "3d63296eecdfad436209fd95f48231852bfef9d30f06e99373b291bfa77a00c6",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 27)
        bars = {
            m: batch.prior.studio.history({**batch.bt.market(m, 768), "years": 0})[1]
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
            {"BIchimokuCloud"},
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 1038)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 101)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 2406)
        self.assertEqual(sum(c["rejected"] for c in probes), 209)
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

        self.assertIn("10万演示无成交", rows["BIchimokuCloud"]["note"])
        self.assertIn("24/46", rows["BVolatilityFilter"]["note"])
        self.assertIn("1998", rows["BStochasticReversion"]["note"])

    def test_no_retry_until_target_changes(self):
        bars = [(None, p, p, p, p, 1) for p in (100, 120, 80, 80, 80)]
        states, _, _, fills, rejected, _ = batch.account(bars, [1, 1, 1, 0.5, 0.5], 10050)
        self.assertEqual([q for q, _ in states], [0, 0, 0, 0, 62])
        self.assertEqual(rejected, 1)
        self.assertEqual(fills, [[4, 62, 80, 2.48, "Market"]])

    def test_faber_ignores_current_month(self):
        for price in (1, 10000):
            live = make_stream("BFaberTiming")
            for month in range(1, 11):
                for _ in range(26):
                    live.step(date(2020, month, 1), 0, 0, 0, month, 1)
            self.assertEqual(live.step(date(2020, 11, 1), 0, 0, 0, price, 1), 1)
