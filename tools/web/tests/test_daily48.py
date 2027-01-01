"""Check Fixed-hold breakout target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily48 as source
import verify_daily48 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily48(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "5075266b01e75f5c05fd535abc5fd076fbd4c050c4f05187d9179be23be58e4f",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 6)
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
        self.assertEqual(sum(r["fills"] for r in rows.values()), 474)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 153)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 1022)
        self.assertEqual(sum(c["rejected"] for c in probes), 476)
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
                    self.assertTrue(all(v in (-1, 0, 1) for v in targets))
                    signature.extend(targets)
                self.assertNotIn(tuple(signature), signatures)
                signatures.add(tuple(signature))

    def test_expiry_ignores_opposite_cross_and_requires_a_flat_bar(self):
        for name in source.RULES:
            live = make_stream(name)
            closes = [100] * 50 + [101] + list(range(99, 88, -1))
            tape = [live.step(None, c, c, c, c, 1) for c in closes]
            self.assertEqual(tape[:50], [0] * 50)
            self.assertEqual(tape[50:61], [1] * 10 + [0])
            self.assertEqual(tape[61], -1 if name == "BTRB" else 0)

    def test_breakout_does_not_follow_a_cross_inside_the_range(self):
        for name in source.RULES:
            live = make_stream(name)
            for c in [99, 110] + [100] * 48:
                self.assertEqual(live.step(None, c, c, c, c, 1), 0)
            self.assertEqual(live.step(None, 102, 102, 102, 102, 1), int(name == "BFMA"))
