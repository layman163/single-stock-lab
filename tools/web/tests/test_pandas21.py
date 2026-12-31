"""Pinned order, license, no-fill and quantity regressions."""

import csv
import hashlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily_bt as bt
import verify_pandas21 as batch21
from import_pandas21 import PROJECTS, RULES


def tapes():
    data = {}
    for line in batch21.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [float(v or 0) for v in values.split(",")]
    return data


class PinnedBatch21(unittest.TestCase):
    def test_ledger_and_source(self):
        data = tapes()
        self.assertEqual(
            hashlib.sha256(batch21.ORDERS.read_text().encode()).hexdigest(),
            "6c64f11c60b5145aff9aec25c0198546b9927faf19ebf9b9cb8d960701f0081d",
        )
        self.assertEqual(batch21.verify(data), 9)
        rows = [r for r in bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(
            {r["entry"].split("_", 1)[1] for r in rows}, {x[0] for x in RULES.values()}
        )
        self.assertEqual(sum(r["fills"] for r in rows), 55)
        for row in rows:
            owner = row["sourceUrl"].split("/")[3]
            repo, commit, license_hash, framework = PROJECTS[owner]
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), ("MIT", owner, framework)
            )
            self.assertIn("Permission is hereby granted", row["code"])
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{row['path']}"
            )
            sizes = [abs(x) for series in data[row["id"]].values() for x in series if x]
            self.assertTrue(sizes)

            self.assertEqual(
                set(row["sourceFiles"]), {"LICENSE", "src/indicators.py", "src/backtester.py"}
            )
            for mode, tape in data[row["id"]].items():
                req = bt.market(mode, 768)
                bars = list(csv.DictReader(io.StringIO(req["prices"])))
                cash, held = 100000, 0
                for i, order in enumerate(tape):
                    price = float(bars[i]["Close"])
                    if order:
                        self.assertEqual(order, -held if held else int(cash / price))
                    if order and i + 1 < len(tape):
                        op = float(bars[i + 1]["Open"])
                        if order < 0 or cash >= max(price, op) * order * 1.0005:
                            cash -= op * order + abs(op * order) * 0.0005
                            held += order
        custom = next(r for r in rows if r["entry"] == "Terminal_custom")
        self.assertEqual(custom["fills"], 0)
        self.assertEqual(custom["prefixChecks"]["trend"]["fills"], 4)
        self.assertEqual(custom["prefixChecks"]["shock"]["rejected"], 2)
