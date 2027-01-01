"""Check pinned upstream record target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily64 as source
import verify_daily64 as batch
from import_daily_systems import signal
from near_duplicates import identity


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily64(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "38ac73a5708d20c7ba8d873338ef89adae4f07eb71c5c5a8df36a5fef407a453",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 66)
        bars = {
            m: batch.prior.studio.history({**batch.bt.market(m, 768), "years": 0})[1]
            for m in batch.bt.MODES
        }
        rows = {
            r["entry"].split("_", 1)[1]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {n for n, r in rows.items() if not r["fills"]},
            {"XVolumeBreakout"},
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 4887)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 2522)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 10277)
        self.assertEqual(sum(c["rejected"] for c in probes), 5036)

        self.assertEqual(len({identity(r) for r in rows.values()}), 22)
        for name, row in rows.items():
            owner, path, _, note, _ = source.RULES[name]
            repo, commit, license_hash, author, spdx, framework = source.PROJECTS[owner]
            self.assertEqual(row["framework"], framework)
            self.assertEqual(row["author"], author)
            self.assertEqual(row["license"], spdx)
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(row["sourceClass"], name[1:])
            for phrase in (
                note,
                source.DISCLOSURES[name],
                "允许同类上游记录",
                "不模拟借券、强平",
            ):
                self.assertIn(phrase, row["note"])
            for m, market in bars.items():
                live = make_stream(name)
                targets = [live.step(date.fromisoformat(day), *prices) for day, *prices in market]
                self.assertEqual(targets, data[row["id"]][m])

        self.assertIn("255、2698", rows["XFixedRatio"]["note"])
        self.assertIn("仅探针有成交", rows["XVolumeBreakout"]["note"])
        self.assertIn("未使用黄金", rows["XGoldRealRate"]["note"])

    def test_double_touch_and_flat(self):
        for name in ("XOpeningRangeBreakout", "XTTOOpeningRange"):
            rule = make_stream(name)
            self.assertEqual(rule.step(None, 100, 101, 99, 100, 1), 0)
            self.assertEqual(rule.step(None, 100, 105, 95, 100, 1), -1)
            self.assertEqual(rule.step(None, 100, 101, 99, 100, 1), 0)

    def test_prior_high_excludes_today(self):
        rule = make_stream("XDonchianChannel")
        for _ in range(20):
            self.assertEqual(rule.step(None, 99, 100, 98, 99, 1), 0)
        self.assertEqual(rule.step(None, 99, 105, 98, 103, 1), 1)
        self.assertEqual(rule.step(None, 99, 105, 95, 97, 1), -1)
