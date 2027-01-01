"""Check independently recorded whole shares, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily53 as source
import verify_daily53 as batch


class Daily53(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "c517ed015e20b879de772337339e9dcde529bb2345994d9a6a13c446a3b20337",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 42)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual({k for k, r in rows.items() if not r["fills"]}, set())
        self.assertEqual(sum(r["fills"] for r in rows.values()), 608)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 1314)
        self.assertEqual(sum(c["rejected"] for c in checks), 0)
        seen = set()
        for name, row in rows.items():
            owner = source.A
            module, _, note = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]
            path = "strategy/" + module + ".py"
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            self.assertTrue(
                {source.MOVE, source.CONFIG, source.PARENT, "backtest/backtest.py"}
                <= row["sourceFiles"].keys()
            )
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("self.broker.set_slippage_perc(perc=0.001)", row["code"])
            for phrase in [note, source.RISK, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            self.assertFalse(any(q % 1 for tape in data[row["id"]].values() for q in tape))
            self.assertIn("Copyright (c) 2025 Shaowu", row["code"])
            self.assertEqual(row["params"]["risk_per_trade"], 0.8)
            self.assertEqual(row["rejected"], 0)
            self.assertIn(f"、{row['fills']}/0、", row["note"])

    def test_clipping_both_directions_and_margin(self):
        req = {
            "prices": "Open,High,Low,Close\n100,101,99,100\n110,110.01,109,110\n90,91,89.99,90\n130,131,129,130\n"
        }
        result = batch.ledger(req, [80, -80, 80, 0], initial=10000)
        self.assertEqual([f[2] for f in result["fills"]], [110.01, 89.99])
        self.assertEqual(result["rejected"], 1)
        self.assertAlmostEqual(result["equity"][-1], 10000 - 80 * 20.02 - 80 * 200 * 0.0005)
        self.assertAlmostEqual(batch.fill_price({"Open": 100, "High": 110}, 1), 100.1)
        self.assertAlmostEqual(batch.fill_price({"Open": 100, "Low": 90}, -1), 99.9)

    def test_reject_wrong_quantity(self):
        with self.assertRaises(ValueError):
            batch.account(
                "Open,High,Low,Close\n100,101,99,100\n",
                [[81, 10000, 0, 10000, 0, 0, 0, 0]],
                10000,
                0.001,
                "sizing",
            )
