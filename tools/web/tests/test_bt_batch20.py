"""Pinned order, license, no-fill and quantity regressions."""

import csv
import hashlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_bt_batch20 as batch20
import verify_daily_bt as bt
from import_bt_batch20 import PROJECTS, RULES


def tapes():
    data = {}
    for line in batch20.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [float(v or 0) for v in values.split(",")]
    return data


class PinnedBatch20(unittest.TestCase):
    def test_ledger_and_source(self):
        data = tapes()
        self.assertEqual(
            hashlib.sha256(batch20.ORDERS.read_text().encode()).hexdigest(),
            "cb82656148fa0b2e527e00be2dbb78f8b99661f0a4c73a183dda2c6aa2f7940f",
        )
        self.assertEqual(batch20.verify(data), 27)
        rows = [r for r in bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual({r["entry"].split("_", 1)[1] for r in rows}, set(RULES))
        self.assertEqual(sum(r["fills"] for r in rows), 243)
        for row in rows:
            owner = row["sourceUrl"].split("/")[3]
            repo, commit, license_hash, author, _, _, framework = PROJECTS[owner]
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), ("MIT", author, framework)
            )
            self.assertIn("Permission is hereby granted", row["code"])
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{row['path']}"
            )
            sizes = [abs(x) for series in data[row["id"]].values() for x in series if x]
            self.assertTrue(sizes)
            if owner == "anson940315":
                self.assertIn("FixedCashSizer", row["code"])
                for mode, tape in data[row["id"]].items():
                    req = bt.market(mode, 768)
                    ledger = bt.ledger(req, tape)
                    bars = list(csv.DictReader(io.StringIO(req["prices"])))
                    fills = {fill[0]: fill for fill in ledger["fills"]}
                    cash = 100000
                    position = 0
                    for i, quantity in enumerate(tape):
                        if i in fills:
                            _, signed, price, fee, _ = fills[i]
                            cash -= signed * price + fee
                            position += signed
                        if quantity > 0:
                            self.assertEqual(
                                quantity, int(min(cash, 10000) // float(bars[i]["Close"]))
                            )
                        elif quantity < 0:
                            self.assertEqual(-quantity, int(position * 0.1))
            elif owner in {"samrendra-singh", "cpucorecore", "Just0sAnd1s", "texmaxcode"}:
                self.assertEqual(set(sizes), {100 if owner == "texmaxcode" else 1})
            else:
                self.assertTrue(all(x.is_integer() for x in sizes))
        self.assertEqual(
            {r["entry"] for r in rows if r["status"] == "no_trades"}, {"MrTrader_MrTraderStrategy"}
        )

    def test_reject_inactive_replay(self):
        data = tapes()
        for mode in bt.MODES:
            next(iter(data.values()))[mode] = [0] * 768
        with self.assertRaisesRegex(ValueError, "Order mismatch"):
            batch20.verify(data)
