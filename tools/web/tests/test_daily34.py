"""Round 34 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily34 as batch
from import_daily32 import FILES, signal
from import_daily34 import PROJECTS, RULES


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily34(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "1c284a04c8894474e2cd030b7e8bb75615e8d6290bf4accac1d738872b2b5f56",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 54)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 1220)
        self.assertEqual({r["entry"].split("_", 1)[1] for r in rows}, set(RULES))
        for row in rows:
            owner = row["sourceUrl"].split("/")[3]
            repo, sha, license_hash, author, license_id, framework = PROJECTS[owner]
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{sha}/{row['path']}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (license_id, author, framework)
            )
            self.assertEqual(
                set(row["sourceFiles"]),
                set(FILES[owner]) | {row["path"]},
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][row["path"]])
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertIn(author, row["code"])
            name = row["entry"].split("_", 1)[1]

            self.assertIn(signal(name, RULES[name][-1]), row["code"])
            self.assertIn("原成本及收益不可直接比较", row["note"])
            self.assertIn("不模拟滑点、借券和强平", row["note"])
            self.assertIn("正负一股或空仓", row["note"])

            self.assertIn("五组回放均无拒单或非正权益", row["note"])
            probes = [row["prefixChecks"][m]["fills"] for m in ("trend", "cycle", "shock")]
            self.assertIn("分别成交" + "、".join(map(str, probes)) + "笔", row["note"])
            if min(*probes, row["fills"]) < 10:
                self.assertIn("样本稀疏", row["note"])
            if name in {"EarningsMomentum", "DispersionTrading", "MeanFieldArb", "GARCHVol"}:
                self.assertEqual(row["status"], "no_trades")
                self.assertIn("两档演示均无成交", row["note"])
            else:
                self.assertGreater(row["fills"], 0)
                self.assertIn(f"两档演示各成交{row['fills']}笔", row["note"])
            for mode, tape in data[row["id"]].items():
                req = batch.bt.market(mode, 768)
                ledger = batch.bt.ledger(req, tape, allow_short=True)
                self.assertGreater(min(ledger["equity"]), 0)
                self.assertEqual(ledger["rejected"], 0)
                stream = self.stream(name)
                held = 0
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    target = stream.step(
                        date.fromisoformat(bar["Date"]),
                        *(float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")),
                    )
                    self.assertIn(target, (-1, 0, 1))
                    self.assertEqual(target - held, delta)
                    held = target
        self.assertEqual(sum(r["rejected"] for r in rows), 0)
        self.assertEqual(
            sum(probe["fills"] for r in rows for probe in r["prefixChecks"].values()), 4333
        )

    def stream(self, name):
        # Execute only the locally written implementation, never the upstream project.
        import numpy as np

        space = {"np": np}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_reference_rejects_stats_dependency(self):
        path = batch.ROOT + "strategies/stat_arb/copula_arb.py"
        line = "from scipy import stats\n"
        self.assertEqual(batch.reference_source(path, line + "x = 2"), "\nx = 2")
        for source in ("", line + "x = stats.rankdata(r)", line * 2):
            with self.assertRaises(ValueError):
                batch.reference_source(path, source)

    def test_garch_seed_deferred_and_today_excluded(self):
        a, b = self.stream("GARCHVol"), self.stream("GARCHVol")
        for i in range(60):
            c = 100 + i % 4
            for s in (a, b):
                self.assertEqual(s.step(None, c, c, c, c, 1), 0)
                self.assertEqual(s.slow, [])
        self.assertEqual(a.step(None, 100, 100, 100, 100, 1), b.step(None, 200, 200, 200, 200, 1))
        self.assertEqual(len(a.slow), 60)
        self.assertEqual(a.slow, b.slow)
        for s in (a, b):
            s.step(None, 100, 100, 100, 100, 1)
        self.assertNotEqual(a.slow[-1], b.slow[-1])

    def test_historical_rank_warmup_and_ties(self):
        s = self.stream("CrossSectionalMomentum")
        for _ in range(312):
            self.assertEqual(s.step(None, 100, 100, 100, 100, 1), 0)
        self.assertEqual(s.step(None, 110, 110, 110, 110, 1), 1)
        self.assertEqual(s.step(None, 90, 90, 90, 90, 1), -1)

    def test_cloud_uses_first_available_line(self):
        s = self.stream("Ichimoku")
        for c in range(100, 125):
            self.assertEqual(s.step(None, c, c, c, c, 1), 0)
        self.assertEqual(s.step(None, 125, 125, 125, 125, 1), 1)

    def test_volume_trigger_and_flat(self):
        s = self.stream("EarningsMomentum")
        for _ in range(19):
            self.assertEqual(s.step(None, 100, 100, 100, 100, 1), 0)
        self.assertEqual(s.step(None, 110, 110, 110, 110, 5), 1)
        self.assertEqual(s.step(None, 110, 110, 110, 110, 1), 0)
