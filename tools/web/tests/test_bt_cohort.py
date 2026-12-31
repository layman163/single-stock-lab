"""Pinned order, license, minimum notional and short-account regressions."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_bt_cohort as cohort
import verify_daily_bt as bt
from import_bt_cohort import BENCH, BIT, COMMISSION, DIP, FIN, PROJECTS, RULES


def tapes():
    data = {}
    for line in cohort.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [float(v or 0) for v in values.split(",")]
    return data


class PinnedCohort(unittest.TestCase):
    def test_ledger_and_source(self):
        data = tapes()
        self.assertEqual(
            hashlib.sha256(cohort.ORDERS.read_text().encode()).hexdigest(),
            "64df84d9a2c69209c29f5e98017be1ba525dbfcb1fcc624037f07cf6c47093d6",
        )
        self.assertEqual(cohort.verify(data), 54)
        rows = [r for r in bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual({r["entry"].split("_", 1)[1] for r in rows}, set(RULES))
        self.assertEqual(sum(r["fills"] for r in rows), 1090)
        for row in rows:
            owner = row["sourceUrl"].split("/")[3]
            repo, commit, license_hash, author, _, framework = PROJECTS[owner]
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), ("MIT", author, framework)
            )
            self.assertIn("Permission is hereby granted", row["code"])
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{row['path']}"
            )
            sizes = [abs(x) for series in data[row["id"]].values() for x in series if x]
            if owner == BENCH:
                self.assertEqual(set(sizes), {1})
            elif owner == BIT:
                self.assertTrue(any(not x.is_integer() for x in sizes))
                self.assertIn(COMMISSION, row["sourceFiles"])
                self.assertIn("abs(delta) >= 5000", row["code"])
            elif owner == FIN:
                self.assertEqual(row["params"], DIP)
                self.assertEqual(row["rejected"], 39)
            else:
                self.assertTrue(all(x.is_integer() and x >= 100 for x in sizes))

    def test_short_account_opt_in(self):
        req = bt.market("cycle", 5)
        tape = [-1, 0, 1, 0, 0]
        with self.assertRaisesRegex(ValueError, "Uncovered sell"):
            bt.ledger(req, tape)
        account = bt.ledger(req, tape, allow_short=True)
        self.assertEqual(account["shortBars"], 2)
        with self.assertRaisesRegex(ValueError, "short positions differ"):
            bt.compare(account, {**account, "shortBars": 0})
