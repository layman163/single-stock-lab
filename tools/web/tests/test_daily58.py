"""Check independently recorded weight-based orders, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily58 as source
import verify_daily58 as batch


class Daily58(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "60f44ba3c63dbab35f9166eb04486023af045a422931d89f746a26ae40b051d0",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [int(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 6)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertTrue(all(r["fills"] for r in rows.values()))
        self.assertEqual(sum(r["fills"] for r in rows.values()), 970)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 2101)
        self.assertEqual(sum(c["rejected"] for c in checks), 57)
        seen = set()
        for name, row in rows.items():
            owner, path, _, note, _ = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]

            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            if owner == source.A:
                for f in (
                    "assets/spy.yaml",
                    "engine.py",
                    "regimes.py",
                    "metrics.py",
                    "strategies/base.py",
                ):
                    self.assertRegex(row["sourceFiles"][source.BASE + f], r"^[0-9a-f]{64}$")
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("Copyright (c) 2026", row["code"])
            for phrase in [note, source.COSTS[owner], source.COMMON, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            if owner == source.A:
                self.assertIn("0/43", row["note"])
                self.assertIn("冲击场景无成交", row["note"])
                self.assertIn("拒单多于成交", row["note"])
            else:
                self.assertIn("64859", row["note"])
                self.assertIn("换手频繁", row["note"])
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 150)
        self.assertEqual(raw, batch.bt.encode(data))

    def test_zero_weight_and_gap_refusal(self):
        # A rejected full-weight entry leaves cash available for a smaller retry.
        req = {"prices": "Open,High,Low,Close\n10,10,10,10\n11,11,10,10\n10,10,9,9\n9,9,8,8\n"}
        result = batch.ledger(req, [10, 5, -5, 0], framework="QuantVol", initial=100)
        self.assertEqual(result["rejected"], 1)
        self.assertEqual([f[1] for f in result["fills"]], [5, -5])
        self.assertAlmostEqual(result["equity"][-1], 94.9525)
