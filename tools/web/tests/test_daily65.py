"""Check pinned upstream record target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily65 as source
import verify_daily65 as batch
from import_daily_systems import signal
from near_duplicates import identity


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily65(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "79541e071f936004fa54169a22b374cf1e0ebb9bf57be619138db840ca97a9b1",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 72)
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
            {"XVolumeBreakout", "XTransformerOptimized"},
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 5582)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 2700)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 12781)
        self.assertEqual(sum(c["rejected"] for c in probes), 5661)

        self.assertEqual(len({identity(r) for r in rows.values()}), 24)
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
                row["sourceClass" if owner == source.X else "sourceFunction"], name[1:]
            )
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

        self.assertIn("52、66", rows["XLatencyArbitrage"]["note"])
        self.assertIn("仅探针有成交", rows["XTransformerOptimized"]["note"])
        self.assertIn("拒单多于成交", rows["Vmomentum"]["note"])

    @staticmethod
    def prices(key, prices):
        rule = make_stream(key)
        return [rule.step(None, c, 500, 1, c, 10) for c in prices]

    def test_viprasol_boundaries(self):
        # Seed alone gives 33 1/3. Re-applying the final -3 leads to entry.
        closes = [100, 101, 102, 103, 104, 105, 104, 103, 102, 101, 100, 99, 98, 98, 95]
        self.assertEqual(self.prices("Vrsi_reversion", closes), [0] * 14 + [1])
        self.assertEqual(
            self.prices("Vdonchian_breakout", [100] * 20 + [101, 100, 99])[-3:], [1, 1, 0]
        )
        self.assertEqual(self.prices("Vmomentum", [100] * 20 + [100, 101])[-2:], [0, 1])
        # Four equal high closes give exactly mean + 2 population SD.
        self.assertEqual(self.prices("Vbollinger_breakout", [100] * 16 + [110] * 4)[-1], 0)
        self.assertEqual(self.prices("Vbollinger_breakout", [100] * 19 + [110, 100])[-2:], [1, 0])

    def test_virtual_entry_is_not_account_feedback(self):
        for price in (95, 110):
            self.assertEqual(self.prices("XSMACross", [99] * 30 + [100, price])[-2:], [1, -1])
        self.assertEqual(self.prices("XSMACross", [99] * 30 + [100, 101])[-2:], [1, 0])
