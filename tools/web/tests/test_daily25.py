"""Round 25 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily25 as batch
from import_daily25 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily25(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "b36a774719ab9a6d04635a183ef91e4082163219db4d3c943ae8352664fe45cc",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 12)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 642)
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
            self.assertEqual(set(row["sourceFiles"]), set(FILES[framework]))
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
                target = 0
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    target += delta
                    self.assertIn(abs(target), (0, 100 if framework == "Quantdom" else 1))
                    self.assertEqual(
                        target,
                        stream.step(
                            None,
                            *(float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")),
                        ),
                    )

    def test_two_tickets_and_doji(self):
        space = {}
        exec(signal("ThreeBarStrategy", RULES["ThreeBarStrategy"][-1]), space)  # noqa: S102
        stream = space["DailySignal"]()
        self.assertEqual(
            [stream.step(None, 10, 11, 9, p, 1) for p in [11] * 6 + [10] * 3],
            [0, 0, 100, 100, 100, 100, 100, 100, -100],
        )
        fills = batch.tickets(batch.bt.market("cycle", 4), [100, -200, 0, 0])["fills"]
        self.assertEqual([f[:2] for f in fills], [[1, 100], [2, -100], [2, -100]])
