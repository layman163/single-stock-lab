"""Default sizing and signed order regressions for pinned Backtrader ports."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily_bt as bt
from import_daily_bt import PROJECTS, RULES, SOLO


def tapes():
    data = {}
    for line in bt.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [float(v or 0) for v in values.split(",")]
    return data


class PinnedBacktrader(unittest.TestCase):
    def test_ledger_and_default_sizes(self):
        data = tapes()
        self.assertEqual(
            hashlib.sha256(bt.ORDERS.read_text().encode()).hexdigest(),
            "d3589ac74c2d237680e11c5be5be2e74e815cfc0baa2e517a1929b6540dbb612",
        )
        self.assertEqual(bt.verify(data), 21)
        rows = [r for r in bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(len(rows), len(RULES))
        for row in rows:
            repo, commit, license_hash, _ = PROJECTS[row["author"]]
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertEqual(row["license"], "MIT")
            self.assertIn("Permission is hereby granted", row["code"])
            self.assertEqual(
                row["sourceUrl"],
                f"https://github.com/{row['author']}/{repo}/blob/{commit}/{row['path']}",
            )
            sizes = [abs(x) for series in data[row["id"]].values() for x in series if x]
            if row["author"] != SOLO:
                self.assertEqual(set(sizes), {1})
            elif row["entry"] in {"Solo_DeepGridStrategy", "Solo_QuantumVolatilityStrategy"}:
                self.assertTrue(all(x.is_integer() for x in sizes))
                self.assertGreater(len(set(sizes)), 1)
            else:
                self.assertTrue(any(not x.is_integer() for x in sizes))

    def test_missing_case(self):
        data = tapes()
        next(iter(data.values())).pop("cycle")
        with self.assertRaisesRegex(ValueError, "Missing market"):
            bt.verify(data)
