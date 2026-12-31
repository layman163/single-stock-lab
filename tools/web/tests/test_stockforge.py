"""Pinned order, license, exposure and quantity regressions."""

import csv
import hashlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily_bt as bt
import verify_stockforge as batch24
from import_stockforge import FILES, PROJECTS, RULES


def tapes():
    data = {}
    for line in batch24.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [float(v or 0) for v in values.split(",")]
    return data


class PinnedBatch24(unittest.TestCase):
    def test_ledger_and_source(self):
        data = tapes()
        self.assertEqual(
            hashlib.sha256(batch24.ORDERS.read_text().encode()).hexdigest(),
            "cbecbb7fb3198713f12085d226ffd220b6593c963e7da90e781608fc36e4882e",
        )
        self.assertEqual(batch24.verify(data), 12)
        rows = [r for r in bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual({r["entry"].split("_", 1)[1] for r in rows}, set(RULES))
        self.assertEqual(sum(r["fills"] for r in rows), 635)
        fractional = False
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

            self.assertEqual(set(row["sourceFiles"]), set(FILES))
            for mode, tape in data[row["id"]].items():
                req = bt.market(mode, 768)
                bars = list(csv.DictReader(io.StringIO(req["prices"])))
                cash, held = 100000, 0
                for i, order in enumerate(tape):
                    price = float(bars[i]["Close"])
                    target = held + order
                    maximum = int((cash + held * price) / price)
                    self.assertTrue(0 <= target <= maximum)
                    if row["entry"].endswith("vol10"):
                        if 0 < target < maximum:
                            fractional = True
                    else:
                        self.assertIn(target, (0, maximum))
                    if order and i + 1 < len(tape):
                        op = float(bars[i + 1]["Open"])
                        if order < 0 or cash >= max(price, op) * order * 1.0005:
                            cash -= op * order + abs(op * order) * 0.0005
                            held += order
        self.assertTrue(fractional)
        skip = next(r for r in rows if r["entry"].endswith("_12_1"))
        for mode, tape in data[skip["id"]].items():
            self.assertFalse(any(tape[:252]))
            bars = list(csv.DictReader(io.StringIO(bt.market(mode, 768)["prices"])))
            close = [float(b["Close"]) for b in bars]
            first = next(
                (i for i in range(252, len(close)) if close[i - 21] > close[i - 252]), None
            )
            self.assertEqual(next((i for i, v in enumerate(tape) if v), None), first)

    def test_catalog_retains_aggregate_limit(self):
        from unittest.mock import patch

        with (
            patch.object(bt.oss_catalog, "MAX_SHARD_BYTES", 1),
            self.assertRaisesRegex(ValueError, "byte budget"),
        ):
            bt.oss_catalog.load()
        with (
            patch.object(bt.oss_catalog, "MAX_SHARDS", 32),
            self.assertRaisesRegex(ValueError, "shard list"),
        ):
            bt.oss_catalog.load()
