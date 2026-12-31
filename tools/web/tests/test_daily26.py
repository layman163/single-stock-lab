"""Round 26 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily26 as batch
from import_daily26 import MODULES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily26(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "fe104679fd691712ed418738b2463faa29a038b6786e032122cb11abc7406f67",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 15)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 1027)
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
                {"LICENSE", row["path"]}
                if framework == "Eterna"
                else {"LICENSE", "scripts/run_backtests.py", *(f"src/{m}.py" for m in MODULES)},
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][row["path"]])
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertIn(author, row["code"])
            name = row["entry"].split("_", 1)[1]
            logic = signal(
                name,
                RULES[name][-1] + ("\nreturn int(buy)-int(sell)" if framework == "Eterna" else ""),
            )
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
                    if framework == "Eterna":
                        self.assertIn(w, (-1, 0, 1))
                        pending = int(cash // c) * w if not held else (-held if held * w < 0 else 0)
                    else:
                        self.assertTrue(0 <= w <= 1)
                        pending = int((cash + held * c) * w / c) - held
                    prior = c
                    self.assertEqual(delta, pending)
        self.assertEqual(sum(r["rejected"] for r in rows), 21)
        self.assertEqual([r["entry"] for r in rows if not r["fills"]], ["Eterna_mfi_strategy"])

    def test_weight_warmup_and_cap(self):
        space = {}
        name = "volatility_targeting"
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        stream = space["DailySignal"]()
        self.assertEqual([stream.step(None, 1, 1, 1, 1, 100) for _ in range(21)], [0] * 20 + [1])
        self.assertAlmostEqual(stream.step(None, 2, 2, 2, 2, 100), 0.15 / (0.06 * 252) ** 0.5)
