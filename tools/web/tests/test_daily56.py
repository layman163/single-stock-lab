"""Check independently recorded fractional and fixed sizes, costs and disclosures."""

import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily56 as source
import verify_daily56 as batch


class Daily56(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "9547dfb283d304c53f8671330763e277c8be2fa70047676f5f8762c7172b36e4",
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
        self.assertTrue(all(r["fills"] for r in rows.values()))
        self.assertEqual(sum(r["fills"] for r in rows.values()), 621)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 1142)
        self.assertEqual(sum(c["rejected"] for c in checks), 0)
        seen = set()
        for name, row in rows.items():
            owner, index, _, note = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]
            path = source.FILES[owner]
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            if index is not None:
                self.assertEqual(row["sourceCell"], index)
                self.assertRegex(row["cellSha256"], r"^[a-f0-9]{64}$")
            else:
                self.assertNotIn("cellSha256", row)
                self.assertIn("Sculping_MACD/main.py", row["sourceFiles"])
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertNotIn("setcommission", row["code"])
            for phrase in [note, source.RISKS[owner], source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            tapes = data[row["id"]]
            self.assertTrue(any(q for t in tapes.values() for q in t))
            orders = [q for t in tapes.values() for q in t if q]
            if owner == source.A:
                self.assertEqual(set(map(abs, orders)), {1})
            elif owner == source.D:
                self.assertTrue(all(q.is_integer() for q in orders))
            else:
                self.assertTrue(any(not q.is_integer() for q in orders))
            if owner == source.B:
                self.assertIn("5060", row["note"])

    def test_cell_identity(self):
        cell = {"cell_type": "code", "source": ["class Example(bt.Strategy):\n", "    pass"]}

        def raw():
            return json.dumps({"cells": [cell]}, indent=2).encode()

        cls, lines, sha = source.cell_class(raw(), 0, "Example")
        self.assertEqual(cls.name, "Example")
        self.assertEqual(lines[1] - lines[0], 1)
        self.assertEqual(sha, hashlib.sha256("".join(cell["source"]).encode()).hexdigest())
        with self.assertRaises(ValueError):
            source.cell_class(raw(), 0, "Other")
        cell["cell_type"] = "markdown"
        with self.assertRaises(ValueError):
            source.cell_class(raw(), 0, "Example")
