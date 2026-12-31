"""Round 35 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily35 as batch
from import_daily35 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily35(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "83a8c69734459ea7c5fe2e7351d97cfe93dd2f0987c69038f9968ac15744abb5",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 75)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 2774)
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
            import numpy as np

            space = {"np": np}
            # Only locally authored streaming logic, never the upstream source.
            exec(logic, space)  # noqa: S102
            for mode, tape in data[row["id"]].items():
                req = batch.bt.market(mode, 768)
                stream = space["DailySignal"]()
                self.assertIn("原成本及收益不可直接比较", row["note"])

                self.assertIn("持续偏离目标", row["note"])
                counts = [row["prefixChecks"][k] for k in ("trend", "cycle", "shock")]
                expected = "、".join(f"{a['fills']}/{a['rejected']}" for a in [row, *counts])
                self.assertIn(expected, row["note"])
                if min(a["fills"] for a in [row, *counts]) < 10:
                    self.assertIn("样本成交稀疏", row["note"])
                if any(a["rejected"] > a["fills"] for a in [row, *counts]):
                    self.assertIn("拒单多于成交", row["note"])
                ledger = batch.bt.ledger(req, tape, allow_short=owner == "4realinsane300")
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
                    self.assertTrue((-1 if owner == "4realinsane300" else 0) <= w <= 1)
                    self.assertEqual(delta, int((cash + held * c) * w / c) - held)
                    pending, prior = delta, c
        self.assertEqual(sum(r["rejected"] for r in rows), 3134)

        probes = [v for r in rows for v in r["prefixChecks"].values()]
        self.assertEqual(sum(v["fills"] for v in probes), 7541)
        self.assertEqual(sum(v["rejected"] for v in probes), 5275)
        self.assertEqual(sum(r["status"] == "no_trades" for r in rows), 2)

    def stream(self, name):
        import numpy as np

        space = {"np": np}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_skip_last_month(self):
        s = self.stream("ts_momentum")
        for i in range(252):
            c = 101 if i == 231 else 100
            self.assertEqual(s.step(None, c, c, c, c, 1), 0)
        self.assertEqual(s.step(None, 80, 80, 80, 80, 1), 1)

    def test_monday_target_uses_last_seen_friday(self):
        s = self.stream("s14_monday_reversal")
        results = [
            s.step(date(2024, 1, d), c, c, c, c, 1)
            for d, c in ((4, 100), (5, 99), (8, 101), (9, 102), (15, 103))
        ]
        self.assertEqual(results, [0, 0, 1, 0, 1])

    def test_fade_excludes_spike_day(self):
        s = self.stream("s10_attention_decay")
        for _ in range(19):
            self.assertEqual(s.step(None, 10, 10, 10, 10, 1), 1)
        self.assertEqual(
            [s.step(None, 11, 11, 11, 11, v) for v in [10, 1, 1, 1, 1]], [1, 0, 0, 0, 1]
        )

    def test_month_starts_with_first_observation(self):
        s = self.stream("s39_payday_effect")
        seen = [
            s.step(date(2024, m, d), 10, 10, 10, 10, 1)
            for m, d in [(1, 24), (1, 25), (1, 26), (1, 29), (1, 30), (1, 31), (2, 1)]
        ]
        self.assertEqual(seen, [1, 1, 1, 1, 1, 0, 1])

    def test_ou_does_not_fit_early(self):
        s = self.stream("ou_reversion")
        for i in range(120):
            c = 100 + i % 4
            self.assertEqual(s.step(None, c, c, c, c, 1), 0)
