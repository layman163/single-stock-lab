"""Check independently recorded fractional shares, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily52 as source
import verify_daily52 as batch


class Daily52(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "1b7cdde51226a3c52cc5f67bcf38689fd22de12abfbe9811d6292355688443cd",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 12)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual({k for k, r in rows.items() if not r["fills"]}, set())
        self.assertEqual(sum(r["fills"] for r in rows.values()), 111)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 69)
        self.assertEqual(sum(c["rejected"] for c in checks), 0)
        seen = set()
        for name, row in rows.items():
            owner, module, _, note, ind = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]
            path = (
                (source.BASE + "classic/" if owner == source.A else "strategies/") + module + ".py"
            )
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            self.assertEqual(bool(ind), source.IND in row["sourceFiles"])
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("PercentSizer(percents=95)", row["code"])
            for phrase in [note, source.COSTS[owner], source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            self.assertEqual(
                any(q % 1 for tape in data[row["id"]].values() for q in tape), owner == source.A
            )

    def test_breakout_sizing(self):
        for spread, cash, size in [(2, 10000, 16), (0.02, 10000, 95), (2, 200, 1), (2, 50, 0)]:
            prices = (
                "Open,High,Low,Close\n" + f"100,{100 + spread / 2},{100 - spread / 2},100\n" * 21
            )
            trace = [[0, cash, 0, cash, 0, 0, 0, 0] for _ in range(21)]
            trace[-1][0] = size
            batch.account(prices, trace, cash, 0.001, "PGTrendBreakoutATR")
            trace[-1][0] += 1
            with self.assertRaises(ValueError):
                batch.account(prices, trace, cash, 0.001, "PGTrendBreakoutATR")

    def test_fees_change_cash_without_changing_first_order(self):
        prices = "Open,Close\n100,100\n101,101\n"
        for rate in (0.0005, 0.001425):
            cost = 959.5 * rate
            trace = [
                [9.5, 1000, 0, 1000, 0, 0, 0, 0],
                [-9.5, 40.5 - cost, 9.5, 1000 - cost, 9.5, 101, cost, 0],
            ]
            batch.account(prices, trace, 1000, rate, "TripleRsiStrategy")
            trace[-1][6] = 0
            with self.assertRaises(ValueError):
                batch.account(prices, trace, 1000, rate, "TripleRsiStrategy")
