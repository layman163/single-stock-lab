"""Pinned order, license, no-fill and quantity regressions."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_bt_selection as selection
import verify_daily_bt as bt
from import_bt_selection import PROJECTS, RULES


def tapes():
    data = {}
    for line in selection.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [float(v or 0) for v in values.split(",")]
    return data


class PinnedSelection(unittest.TestCase):
    def test_ledger_and_source(self):
        data = tapes()
        self.assertEqual(
            hashlib.sha256(selection.ORDERS.read_text().encode()).hexdigest(),
            "8578e37dc106ce8fb167ca4bfac26eb4f7554411ccb304682b68235cf5ec57ca",
        )
        self.assertEqual(selection.verify(data), 39)
        rows = [r for r in bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual({r["entry"].split("_", 1)[1] for r in rows}, set(RULES))
        self.assertEqual(sum(r["fills"] for r in rows), 1365)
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
            if owner == "krunlp":
                self.assertTrue(all(x.is_integer() for x in sizes))
                self.assertEqual(row["params"]["risk_pct"], 0.9)
                self.assertIn("Jesse.Trade", row["code"])
            elif owner == "KevyQuant":
                self.assertEqual(len(commit), 64)
                self.assertEqual(min(sizes), 50)
                self.assertTrue(all(x % 50 == 0 for x in sizes))
                self.assertEqual(row["params"]["fee_margin"], 0.0024)
                self.assertNotIn("save_condition_to_json", row["code"])
            elif owner == "xiaxiaxiamagic":
                self.assertTrue(any(not x.is_integer() for x in sizes))
                self.assertNotIn("save_trade_log_to_csv", row["code"])
            else:
                self.assertEqual(set(sizes), {100 if owner == "ran803" else 1})
        self.assertEqual(
            {r["entry"] for r in rows if r["status"] == "no_trades"},
            {"AlgoT_HighWinRateStrategy", "AlgoT_VolumeShockerStrategy"},
        )

    def test_reject_inactive_replay(self):
        data = tapes()
        for mode in bt.MODES:
            next(iter(data.values()))[mode] = [0] * 768
        with self.assertRaisesRegex(ValueError, "Order mismatch"):
            selection.verify(data)
