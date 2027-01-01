"""Check independently recorded fractional shares, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily51 as source
import verify_daily51 as batch


class Daily51(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "7c65460cd82bfaf776bb4c3fd9403e646586e72b27ba500a8114593dd80d6896",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 15)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {k for k, r in rows.items() if not r["fills"]}, {"VCPStrategy", "AlphaRSIProStrategy"}
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 69)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 326)
        self.assertEqual(sum(c["rejected"] for c in checks), 0)
        seen = set()
        repo, commit, lic, author, spdx, framework = source.PROJECTS[source.A]
        for name, row in rows.items():
            module, _, note, ind = source.RULES[name]
            path = source.BASE + "classic/" + module + ".py"
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{source.A}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            self.assertEqual(ind is not None, source.IND in row["sourceFiles"])
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("PercentSizer(percents=95)", row["code"])
            for phrase in [note, source.RISK, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            self.assertTrue(any(q % 1 for tape in data[row["id"]].values() for q in tape))

    def test_original_fees_and_gap_rejection(self):
        prices = "Open,Close\n100,100\n110,100\n100,105\n"
        for rate in (0.001425, 0.0005):
            fee = 950 * rate
            trace = [
                [9.5, 1000, 0, 1000, 0, 0, 0, 0],
                [9.5, 1000, 0, 1000, 0, 0, 0, 1],
                [-9.5, 50 - fee, 9.5, 1047.5 - fee, 9.5, 100, fee, 0],
            ]
            batch.account(prices, trace, 1000, rate)
            for j in range(8):
                bad = [row.copy() for row in trace]
                bad[-1][j] += 1
                with self.assertRaises(ValueError):
                    batch.account(prices, bad, 1000, rate)
