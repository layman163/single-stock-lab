"""Round 32 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily32 as batch
from import_daily32 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily32(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "7f60b559257aabd5222e4cf0fb225a7df14174ed171299ad9bcdd86273c5b7b4",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 60)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 2543)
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
            if name == "VolMomentum":
                self.assertEqual(row["status"], "no_trades")
                self.assertIn("110、116、89", row["note"])
                self.assertEqual(
                    [row["prefixChecks"][m]["fills"] for m in ("trend", "cycle", "shock")],
                    [110, 116, 89],
                )
            else:
                self.assertGreater(row["fills"], 0)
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
            sum(probe["fills"] for r in rows for probe in r["prefixChecks"].values()), 6675
        )

    def stream(self, name):
        # Execute only the locally written implementation, never the upstream project.
        import numpy as np

        space = {"np": np}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_elder_ray_last_assignment_wins(self):
        self.assertEqual(self.stream("ElderRay").step(None, 100, 100.5, 99.5, 100, 1), -1)

    def test_pivot_boundary_returns_flat(self):
        s = self.stream("PivotPoints")
        self.assertEqual([s.step(None, 10, 12, 8, c, 1) for c in (10, 11, 13)], [0, 1, 0])

    def test_heikin_doji_and_first_three_bars(self):
        s = self.stream("HeikinAshi")
        self.assertEqual([s.step(None, 10, 10, 10, 10, 1) for _ in range(4)], [0, 0, 0, -1])

    def test_zero_volatility_and_ties(self):
        for name in (
            "VolMomentum",
            "AdaptiveMomentum",
            "VolRegime",
            "VolMeanReversion",
            "AroonTrend",
            "RiskAdjustedMomentum",
        ):
            s = self.stream(name)
            self.assertEqual([s.step(None, 10, 10, 10, 10, 0) for _ in range(300)], [0] * 300)
