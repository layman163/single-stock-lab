"""Round 33 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily33 as batch
from import_daily32 import FILES, signal
from import_daily33 import PROJECTS, RULES


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily33(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "e38300d8ac2f8dabe53d84830978c1cd4589d380f2e03132221920745e33d011",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 69)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 1468)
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

            probes = [row["prefixChecks"][m]["fills"] for m in ("trend", "cycle", "shock")]
            self.assertIn("分别成交" + "、".join(map(str, probes)) + "笔", row["note"])
            if min(*probes, row["fills"]) < 10:
                self.assertIn("样本稀疏", row["note"])
            if name in {"EntropyReversion", "VarianceRatio", "VolTargeting", "SmartBeta"}:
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
            sum(probe["fills"] for r in rows for probe in r["prefixChecks"].values()), 3559
        )

    def stream(self, name):
        # Execute only the locally written implementation, never the upstream project.
        import numpy as np

        space = {"np": np}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_filter_updates_from_first_bar_and_flattens(self):
        s = self.stream("KalmanFilterMR")
        self.assertEqual([s.step(None, c, c, c, c, 1) for c in (100, 110, 104, 80)], [0, -1, 0, 1])

    def test_half_life_needs_ten_prior_differences(self):
        s = self.stream("HalfLifeMR")
        for i in range(130):
            c = 100 + i % 3
            self.assertEqual(s.step(None, c, c, c, c, 1), 0)
        self.assertEqual(len(s.slow), 11)

    def test_sar_prior_low_clamp_strict_and_reversal(self):
        s = self.stream("ParabolicSAR")
        self.assertEqual(
            [s.step(None, 10, h, l, 10, 1) for h, l in ((12, 8), (13, 8), (11, 7), (14, 9))],
            [1, 1, -1, 1],
        )

    def test_size_ties_keep_average_percentile(self):
        s = self.stream("SizeFactor")
        for i in range(118):
            self.assertEqual(s.step(None, 200, 201, 50, 200 - i, 1), 0)
        # 60 identical trailing volumes have mean rank 30.5/60 > 0.5.
        self.assertEqual(s.step(None, 200, 201, 50, 82, 1), -1)

    def test_zero_volume_and_zero_variance(self):
        for name in (
            "VarianceRatio",
            "EntropyReversion",
            "ADFBased",
            "AccrualsFactor",
            "FundamentalFactor",
            "MicrostructureArb",
        ):
            s = self.stream(name)
            self.assertFalse(any(s.step(None, 100, 100, 100, 100, 0) for _ in range(150)), name)
