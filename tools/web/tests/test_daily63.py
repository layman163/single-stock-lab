"""Check pinned upstream record target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily63 as source
import verify_daily63 as batch
from import_daily_systems import signal
from near_duplicates import identity


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily63(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "230c87a59ae3d96993748eb7e54253c7516a8ac573269ff6d1bc933450d5a53b",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 51)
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
            set(),
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 941)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 2322)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 2421)
        self.assertEqual(sum(c["rejected"] for c in probes), 4495)

        self.assertEqual(len({identity(r) for r in rows.values()}), 17)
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
            self.assertEqual(
                row["sourceFunction"], name[1:] + ("_strategy" if owner == source.L else "")
            )
            for phrase in (
                note,
                source.DISCLOSURES[name],
                "可能与其他策略相似",
                "不模拟借券、强平",
            ):
                self.assertIn(phrase, row["note"])
            for m, market in bars.items():
                live = make_stream(name)
                targets = [live.step(date.fromisoformat(day), *prices) for day, *prices in market]
                self.assertEqual(targets, data[row["id"]][m])

        self.assertEqual(sum(v.kind == "events" for v in source.SPECS.values()), 8)
        self.assertIn("15/267", rows["Qkeltner_breakout"]["note"])
        self.assertIn("13034", rows["Qcci_reversion"]["note"])

    def test_prior_high_and_current_bar(self):
        rule = make_stream("Qdonchian")
        for _ in range(55):
            self.assertEqual(rule.step(None, 99, 100, 98, 99, 1), 0)
        self.assertEqual(rule.step(None, 99, 105, 98, 103, 1), 1)
        self.assertEqual(rule.step(None, 99, 105, 95, 97, 1), 0)
