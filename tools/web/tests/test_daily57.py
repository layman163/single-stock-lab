"""Check independently recorded weight-based orders, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily57 as source
import verify_daily57 as batch


class Daily57(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "06fa84abf1eca7070b7f0fffeec269a10893de91213d2ffb9e09b345de400cb2",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [int(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 12)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertTrue(all(r["fills"] for r in rows.values()))
        self.assertEqual(sum(r["fills"] for r in rows.values()), 1168)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 2175)
        self.assertEqual(sum(c["rejected"] for c in checks), 106)
        seen = set()
        for name, row in rows.items():
            owner = source.A
            module, _, note, _ = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]
            path = source.BASE + "strategies/" + module + ".py"
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            for file in ("compare", "yearly", "engine"):
                self.assertRegex(
                    row["sourceFiles"][source.BASE + "backtest/" + file + ".py"], r"^[0-9a-f]{64}$"
                )
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("Copyright (c) 2026 Aleksandr Kovalko", row["code"])
            for phrase in [note, source.COMMON, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            if module == "regime_sma_cross":
                self.assertIn("3/52", row["note"])
                self.assertIn("拒单多于成交", row["note"])
                self.assertNotIn("25%目标波动", row["note"])
            else:
                self.assertIn("25%目标波动", row["note"])
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 108)
        self.assertEqual(raw, batch.bt.encode(data))

    def test_zero_weight_and_gap_refusal(self):
        # A rejected full-weight entry leaves cash available for a smaller retry.
        req = {"prices": "Open,High,Low,Close\n10,10,10,10\n11,11,10,10\n10,10,9,9\n9,9,8,8\n"}
        result = batch.ledger(req, [10, 5, -5, 0], framework="TradeLab", initial=100)
        self.assertEqual(result["rejected"], 1)
        self.assertEqual([f[1] for f in result["fills"]], [5, -5])
        self.assertAlmostEqual(result["equity"][-1], 94.9525)
