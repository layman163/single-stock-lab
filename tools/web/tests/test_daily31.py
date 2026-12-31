"""Round 31 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily31 as batch
from import_daily31 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily31(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "72bdfb6317e0d5f72f69ba225e6f6189b416af96c8bc2b7e497afb96de9ad1bd",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 30)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 246)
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
            logic = signal(name, RULES[name][-1])
            self.assertIn(logic, row["code"])
            space = {}
            # Only locally authored streaming logic, never the upstream source.
            exec(logic, space)  # noqa: S102
            for mode, tape in data[row["id"]].items():
                req = batch.bt.market(mode, 768)
                stream = space["DailySignal"]()
                self.assertIn("原成本及收益不可直接比较", row["note"])

                if framework == "Monagan":
                    self.assertIn("每笔100股", row["note"])
                    self.assertIn("self.rule.active=bool(self.position.size)", row["code"])
                if framework == "HuyQuant":
                    self.assertIn("不模拟借券和强平", row["note"])
                for key, rejected in (
                    ("StochasticOscillatorStrategy", 15),
                    ("CciStrategy", 14),
                    ("VwapMeanReversionStrategy", 60),
                ):
                    if name == key:
                        self.assertIn(f"1万资金演示拒单{rejected}次", row["note"])
                account = batch.bt.ledger(req, tape, allow_short=framework == "HuyQuant")
                self.assertGreater(min(account["equity"]), 0)
                self.assertEqual(account["rejected"], 0)
                held = 0
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    if framework == "Monagan":
                        stream.active = bool(held)
                    target = stream.step(
                        date.fromisoformat(bar["Date"]),
                        *(float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")),
                    )
                    self.assertIn(
                        target,
                        {"Monagan": (0, 100), "Voleti": (0, 1), "HuyQuant": (-1, 0, 1)}[framework],
                    )
                    self.assertEqual(target - held, delta)
                    held = target
        self.assertEqual(sum(r["rejected"] for r in rows), 0)
        self.assertEqual(
            sum(probe["fills"] for r in rows for probe in r["prefixChecks"].values()), 723
        )

    def stream(self, name):
        space = {}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_rejected_cross_does_not_retry_without_new_cross(self):
        stream = self.stream("StochasticOscillatorStrategy")
        for _ in range(14):
            self.assertEqual(stream.step(None, 2, 10, 0, 2, 5), 0)
        self.assertEqual(stream.step(None, 3, 10, 0, 3, 5), 100)
        stream.active = False
        self.assertEqual(stream.step(None, 4, 10, 0, 4, 5), 0)

    def test_trail_checks_close_only(self):
        stream = self.stream("AtrTrailingBreakoutStrategy")
        for _ in range(20):
            self.assertEqual(stream.step(None, 10, 11, 9, 10, 1), 0)
        self.assertEqual(stream.step(None, 11, 13, 11, 12, 1), 100)
        self.assertEqual(stream.step(None, 12, 13, 1, 12, 1), 100)
        self.assertEqual(stream.step(None, 2, 2, 1, 1, 1), 0)

    def test_cloud_requires_78_bars(self):
        stream = self.stream("IchimokuCloudStrategy")
        self.assertEqual([stream.step(None, p, p, p, p, 1) for p in range(1, 79)], [0] * 77 + [100])
