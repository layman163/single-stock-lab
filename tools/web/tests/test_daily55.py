"""Check independently recorded fractional and fixed sizes, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily55 as source
import verify_daily55 as batch


class Daily55(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "64ef6e7881410c0d7c5bf78bf54f6f0c6905f2b7c81a24bd813eddf334a02e1e",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 24)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {k for k, r in rows.items() if not r["fills"]},
            {"VolumeSpikeStrategy"},
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 162)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 654)
        self.assertEqual(sum(c["rejected"] for c in checks), 1)
        seen = set()
        for name, row in rows.items():
            owner = source.EXTRA.get(name, (source.A,))[0]
            module, _, note = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]
            path = f"strategy/experiment/{module}.py" if owner == source.A else module
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            self.assertEqual(set(row["sourceFiles"]), {"LICENSE", path, *source.FILES[owner]})
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertNotIn("setcommission", row["code"])
            self.assertEqual("set_slippage" in row["code"], owner == source.A)
            for phrase in [note, source.RISKS[owner], source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            tapes = data[row["id"]]
            self.assertTrue(any(q for t in tapes.values() for q in t))
            orders = [q for t in tapes.values() for q in t if q]
            if owner in (source.B, source.C):
                self.assertEqual(set(map(abs, orders)), {1})
            else:
                self.assertTrue(any(not q.is_integer() for q in orders))
            if owner == source.D:
                self.assertIn("35973", row["note"])
                self.assertIn("拒单", row["note"])
                self.assertIn("超卖成空头", row["note"])
            if not row["fills"]:
                self.assertIn("仅探针有成交", row["note"])

    def test_fractional_gap_and_clipping(self):
        request = {"prices": "Open,High,Low,Close\n10,10,10,10\n11,11.005,10,11\n10,11,9.995,10\n"}
        tape = [3.25, -3.25, 0]
        slipped = batch.ledger(request, tape, framework="TradeBotResearch", initial=100)
        self.assertEqual([f[2] for f in slipped["fills"]], [11.005, 9.995])
        plain = batch.ledger(request, tape, framework="HimDaily", initial=100)
        self.assertEqual([f[2] for f in plain["fills"]], [11, 10])
        gap = batch.ledger(request, [9.9, 0, 0], framework="HimDaily", initial=100)
        self.assertEqual((gap["fills"], gap["rejected"], gap["equity"]), ([], 1, [100] * 3))
