"""Round 36 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import re
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily36 as batch
from import_daily36 import BOOK, FILES, OWNER, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily36(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "f9a1f6b7917590045eecefcc572c9d0a8f79a2f4e75d592f827dc6d28bc054c4",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 45)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 652)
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
            logic = signal(name, RULES[name][-1]) + (BOOK if owner == OWNER else "")
            self.assertIn(logic, row["code"])
            import numpy as np

            space = {"np": np}
            # Only locally authored streaming logic, never the upstream source.
            exec(logic, space)  # noqa: S102
            for mode, tape in data[row["id"]].items():
                req = batch.bt.market(mode, 768)
                stream = space["DailySignal"]()
                self.assertIn("原成本及收益不可直接比较", row["note"])

                self.assertIn("初始资金2%" if owner == OWNER else "持续偏离目标", row["note"])
                counts = [row["prefixChecks"][k] for k in ("trend", "cycle", "shock")]
                expected = "、".join(f"{a['fills']}/{a['rejected']}" for a in [row, *counts])
                self.assertIn(expected, row["note"])
                if min(a["fills"] for a in [row, *counts]) < 10:
                    self.assertIn("样本成交稀疏", row["note"])
                if any(a["rejected"] > a["fills"] for a in [row, *counts]):
                    self.assertIn("拒单多于成交", row["note"])
                ledger = batch.bt.ledger(req, tape)
                self.assertGreater(min(ledger["equity"]), 0)
                cash, held, pending, prior = 100000.0, 0, 0, 0
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    o, h, l, c, v = (
                        float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")
                    )
                    if owner == OWNER:
                        self.assertEqual(
                            delta,
                            stream.order(100000, date.fromisoformat(bar["Date"]), o, h, l, c, v),
                        )
                        continue
                    if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                        cash -= pending * o + abs(pending) * o * 0.0005
                        held += pending
                    w = stream.step(date.fromisoformat(bar["Date"]), o, h, l, c, v)
                    self.assertTrue(0 <= w <= 1)
                    self.assertEqual(delta, int((cash + held * c) * w / c) - held)
                    pending, prior = delta, c
        self.assertEqual(sum(r["rejected"] for r in rows), 553)

        probes = [v for r in rows for v in r["prefixChecks"].values()]
        self.assertEqual(sum(v["fills"] for v in probes), 1391)
        self.assertEqual(sum(v["rejected"] for v in probes), 1021)
        self.assertEqual(sum(r["status"] == "no_trades" for r in rows), 0)

    def test_original_budget_is_not_compounded(self):
        space = {}
        exec(signal("test", "return 1 if i%2==0 else -1") + BOOK, space)  # noqa: S102
        stream = space["DailySignal"]()

        def order(price):
            return stream.order(10000, None, price, price, price, price, 100)

        self.assertEqual([order(x) for x in (10, 510, 10, 8, 300)], [20, -20, 20, -20, 1])

    def test_round35_pinned_links(self):
        root = Path(__file__).resolve().parents[3]
        report = (root / "docs/oss-round35.md").read_text(encoding="utf8")
        links = dict(re.findall(r"\| \[([^\]]+)\]\((https://github.com/[^)]+)\)", report))
        rows = [
            r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["framework"] in ("Ozsoy", "QSP", "QuantiHack")
        ]
        self.assertEqual(len(rows), 25)
        for row in rows:
            self.assertEqual(links[row["entry"]].split("#")[0], row["sourceUrl"])
        self.assertTrue(links["QuantiHack_s30_vol_weighted_rsi"].endswith("#L984-L992"))
        self.assertTrue(links["QuantiHack_s39_payday_effect"].endswith("#L1155-L1164"))
