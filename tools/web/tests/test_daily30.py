"""Round 30 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily30 as batch
from import_daily30 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily30(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "e69fec0aa5552adf360e39aa26d7def0f913d8467bf13dd9dd53e2f37f7f4b30",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 6)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 475)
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

                if owner == "wrgdevs":
                    self.assertIn("仅3笔成交", row["note"])
                    self.assertIn("10、57、75", row["note"])
                ledger = batch.bt.ledger(req, tape)
                self.assertGreater(min(ledger["equity"]), 0)
                cash, held, pending, prior = 100000.0, 0, 0, 0
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    o, h, l, c, v = (
                        float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")
                    )
                    if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                        cash -= pending * o + abs(pending) * o * 0.0005
                        held += pending
                    w = stream.step(date.fromisoformat(bar["Date"]), o, h, l, c, v)
                    self.assertTrue(0 <= w <= 1)
                    self.assertEqual(delta, int((cash + held * c) * w / c) - held)
                    pending, prior = delta, c
        self.assertEqual(sum(r["rejected"] for r in rows), 42)

    def test_momentum_gate_and_current_volatility(self):
        for name in RULES:
            space = {}
            exec(signal(name, RULES[name][-1]), space)  # noqa: S102
            stream = space["DailySignal"]()
            # Final close beats SMA but falls short of price 63 days ago.
            prices = [1] * 136 + [12] + [10] * 62 + [11]
            values = [stream.step(None, p, p, p, p, 1) for p in prices]
            self.assertEqual(values[:199], [0] * 199)
            if name == "TrendVolTarget":
                self.assertAlmostEqual(values[-1], 0.15 / (252 / 20) ** 0.5 / 0.1)
            else:
                self.assertEqual(values[-1], 0)
                self.assertEqual(stream.step(None, 11, 11, 11, 11, 1), 1)
