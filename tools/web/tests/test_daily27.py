"""Round 27 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily27 as batch
from import_daily27 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily27(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "e80616e081d613b502e090d008d40eb5d0184d6b11275ea05663fde17a29d9de",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 9)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 1022)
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
                set(FILES),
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
                cash, held, pending, prior = 100000.0, 0, 0, 0
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    o, h, l, c, v = (
                        float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")
                    )
                    if pending and (pending < 0 or cash >= max(prior, o) * pending * 1.0005):
                        cash -= pending * o + abs(pending) * o * 0.0005
                        held += pending
                    w = stream.step(None, o, h, l, c, v)
                    if name != "volatility_targeting":
                        self.assertIn(w, (-1, 0, 1))
                        pending = w - held
                    else:
                        self.assertTrue(0 <= w <= 1)
                        pending = int((cash + held * c) * w / c) - held
                    prior = c
                    self.assertEqual(delta, pending)
        self.assertEqual(sum(r["rejected"] for r in rows), 0)

    def stream(self, name):
        space = {}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_weight_lag(self):
        strategy = self.stream("volatility_targeting")
        self.assertEqual([strategy.step(None, 1, 1, 1, 1, 100) for _ in range(21)], [0] * 21)
        self.assertEqual(strategy.step(None, 2, 2, 2, 2, 100), 1)
        self.assertAlmostEqual(strategy.step(None, 2, 2, 2, 2, 100), 0.15 / (252 / 20) ** 0.5)

    def test_volume_and_reversal(self):
        strategy = self.stream("breakout")
        for _ in range(20):
            self.assertEqual(strategy.step(None, 10, 10, 10, 10, 100), 0)
        self.assertEqual(strategy.step(None, 11, 11, 11, 11, 100), 0)
        self.assertEqual(strategy.step(None, 12, 12, 12, 12, 101), 1)
        self.assertEqual(strategy.step(None, 9, 9, 9, 9, 102), -1)

    def test_neutral_exit(self):
        strategy = self.stream("mean_reversion")
        prices = [10] * 19 + [8, 10, 12, 10]
        self.assertEqual([strategy.step(None, p, p, p, p, 100) for p in prices][-4:], [1, 0, -1, 0])
