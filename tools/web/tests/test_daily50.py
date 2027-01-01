"""Check CrazyAlgo directional target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily50 as source
import verify_daily50 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily50(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "e2c6a8a551ae3d88f7750fe24279f3e7b368ab9c757fb03468c3efcbf64e0e76",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 9)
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
        self.assertEqual(sum(r["fills"] for r in rows.values()), 70)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 38)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 106)
        self.assertEqual(sum(c["rejected"] for c in probes), 26)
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

    def test_strict_gaps_and_touching_bars(self):
        live = make_stream("FullGap")
        bars = [(9, 11), (11, 12), (13, 14), (10, 12), (9, 11)]
        self.assertEqual([live.step(None, l, h, l, h, 1) for l, h in bars], [0, 0, 1, -1, 0])

    def test_cross_is_a_pulse_and_zero_volume_is_undefined(self):
        live = make_stream("VWAPCross")
        bars = [(9, 0), (10, 1), (11, 1), (12, 1), (8, 1)]
        self.assertEqual([live.step(None, c, c, c, c, v) for c, v in bars], [0, 0, 1, 0, -1])

    def test_retest_needs_prior_four_of_five_and_bullish_body(self):
        for prior, opening, expected in [
            ([10, 11, 12, 13, 14], 12, 1),
            ([10, 10, 12, 13, 14], 12, 0),
            ([10, 11, 12, 13, 14], 14, 0),
        ]:
            live = make_stream("VWAPRetest")
            for c in prior:
                self.assertEqual(live.step(None, c, c, c, c, 1), 0)
            self.assertEqual(live.step(None, opening, 15, 9, 14, 1), expected)
