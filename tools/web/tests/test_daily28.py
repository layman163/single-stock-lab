"""Round 28 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily28 as batch
from import_daily28 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily28(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "d6ac3f92cac52e47bbf9d7898fdd8f58d9f11da59ba8a874d004343803904848",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 33)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 7363)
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
                set(FILES) | {row["path"]},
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
                    pending = round(100000 * max(-2, min(2, w)) / c) - held
                    prior = c
                    self.assertEqual(delta, pending)
        self.assertEqual(sum(r["rejected"] for r in rows), 2409)

    def stream(self, name):
        space = {}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_flat_price_and_delayed_start(self):
        for name in RULES:
            strategy = self.stream(name)
            values = [strategy.step(None, 10, 10, 10, 10, 100) for _ in range(300)]
            if name == "rsi":
                self.assertEqual(values, [0] + [1.25] * 299)
            else:
                self.assertEqual(values, [0] * 300, name)

    def test_donchian_turn_and_exit(self):
        strategy = self.stream("donchian")
        prices = [10, 12, 9] + [11] * 20 + [11.5, 13]
        values = [strategy.step(None, p, p, p, p, 100) for p in prices]
        self.assertEqual(values[:3], [0, 1, -1])
        self.assertEqual(values[-2:], [0, 1])

    def test_initial_capital_and_sizing(self):
        for row in batch.bt.oss_catalog.load()["entries"]:
            if row["framework"] == "SysStrat":
                self.assertIn("self.base=self.broker.getvalue()", row["code"])
                self.assertIn("round(self.base*max(-2,min(2,w))/c)", row["code"])
                self.assertIn("self.order_target_size(target=target)", row["code"])
