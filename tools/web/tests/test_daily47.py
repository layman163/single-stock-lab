"""Check Calendar, volume and risk target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily47 as source
import verify_daily47 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily47(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "f1131306ac4e2ea42ce9aa168625403a8447811c45ffa5e479532438bfbe82aa",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 12)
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
        self.assertEqual(sum(r["fills"] for r in rows.values()), 143)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 256)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 349)
        self.assertEqual(sum(c["rejected"] for c in probes), 571)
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

        self.assertIn("0/23", rows["BCMFTrend"]["note"])
        self.assertIn("拒单后不补单", rows["BCMFTrend"]["note"])
        first, second = (data[rows[k]["id"]] for k in ("Avol_managed_regime", "Atrend_ladder_vt"))
        for m, direction, partial in (("trend", 57, 20), ("cycle", 40, 48), ("shock", 54, 4)):
            pairs = list(zip(first[m], second[m], strict=True))
            self.assertEqual(sum((x > 0) != (y > 0) for x, y in pairs), direction)
            self.assertEqual(sum(0 < x < 1 and y == 1 for x, y in pairs), partial)
            self.assertTrue(all(x == y == 0 for x, y in pairs[:504]))
        for key in ("Avol_managed_regime", "Atrend_ladder_vt"):
            self.assertIn("不能代表原组合", rows[key]["note"])

    def test_calendar_is_not_an_observation_counter(self):
        live = make_stream("Qturn_of_month")
        days = [date(2024, 2, day) for day in (14, 27, 28, 29)] + [
            date(2024, 3, 1),
            date(2024, 3, 4),
        ]
        self.assertEqual([live.step(day, 1, 1, 1, 1, 1) for day in days], [0, 0, 1, 1, 1, 0])

    def test_money_flow_is_volume_weighted(self):
        live = make_stream("BCMFTrend")
        for _ in range(19):
            self.assertEqual(live.step(None, 2, 3, 1, 3, 1), 0)
        self.assertEqual(live.step(None, 2, 2, 2, 2, 200), 1)
        self.assertEqual(live.step(None, 2, 3, 1, 1, 20), 0)
