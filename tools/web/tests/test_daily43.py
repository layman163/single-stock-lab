"""Round 43 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily43 as batch
from import_daily43 import BOOK, EXCLUDED, FILES, PROJECTS, RULES
from import_daily_systems import signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily43(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "3b8bba113364d3eb40d70ead22fc0f1e0f5ffa1d4c54a082e9455cb423c75b43",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 36)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 454)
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
            start, end = row["sourceLines"]
            self.assertLess(start, end)
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn(f"第{start}–{end}行", row["note"])
            if not row["fills"]:
                self.assertIn("仅探针有成交", row["note"])
            self.assertIn(author, row["code"])
            name = row["entry"].split("_", 1)[1]
            logic = signal(name, RULES[name][-1]) + BOOK[owner]
            self.assertIn(logic, row["code"])
            import numpy as np

            space = {"np": np}
            # Only locally authored streaming logic, never the upstream source.
            exec(logic, space)  # noqa: S102
            for mode, tape in data[row["id"]].items():
                req = batch.bt.market(mode, 768)
                stream = space["DailySignal"]()
                self.assertIn("原成本及收益不可直接比较", row["note"])

                self.assertIn("1万演示未成交", row["note"])
                counts = [row["prefixChecks"][k] for k in ("trend", "cycle", "shock")]
                expected = "、".join(f"{a['fills']}/{a['rejected']}" for a in [row, *counts])
                self.assertIn(expected, row["note"])
                if min(a["fills"] for a in [row, *counts]) < 10:
                    self.assertIn("样本成交稀疏", row["note"])
                if any(a["rejected"] > a["fills"] for a in [row, *counts]):
                    self.assertIn("拒单多于成交", row["note"])
                ledger = batch.bt.ledger(req, tape)
                self.assertGreater(min(ledger["equity"]), 0)
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    o, h, l, c, v = (
                        float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")
                    )
                    self.assertEqual(
                        delta, stream.order(100000, date.fromisoformat(bar["Date"]), o, h, l, c, v)
                    )
        self.assertEqual(sum(r["rejected"] for r in rows), 0)
        self.assertEqual(sum(r["status"] == "no_trades" for r in rows), 3)
        probes = [v for r in rows for v in r["prefixChecks"].values()]
        self.assertEqual(sum(v["fills"] for v in probes), 1124)
        self.assertEqual(sum(v["rejected"] for v in probes), 0)

    def test_source_account_and_lot_boundary(self):
        # Feed known entry and exit events to the local sizing function in isolation.
        scope = {}
        exec(signal("test", "return int(v)") + BOOK["ClayDong"], scope)  # noqa: S102
        account = scope["DailySignal"]()

        def order(price, event):
            return account.order(10000, date(2025, 1, 1), price, price, price, price, event)

        self.assertEqual(order(30, 1), 0)  # adverse slippage makes one lot unaffordable
        self.assertEqual(order(29, 1), 100)
        cash = 10000 - 2900 * 1.001 * 1.0003
        self.assertAlmostEqual(account.cash, cash)
        self.assertEqual(order(25, 1), 0)
        self.assertEqual(order(27, 0), 0)
        self.assertEqual(order(31, -1), -100)
        self.assertAlmostEqual(account.cash, cash + 3100 * 0.999 * (1 - 0.0003 - 0.0005))
        self.assertEqual(order(30, 1), 100)  # realized gain affects the following lot
        self.assertEqual(order(25, -1), -100)
        self.assertEqual(order(25, -1), 0)

    def test_screening(self):
        self.assertEqual(len(EXCLUDED), 17)
        self.assertFalse(set(EXCLUDED) & {k[1:] for k in RULES})
        self.assertIn("Gap", EXCLUDED)
        self.assertIn("SentimentCycle", EXCLUDED)
        self.assertIn("DualThrust", EXCLUDED)
        self.assertIn("Turtle", EXCLUDED)
        self.assertIn("没有周线", RULES["MMACDMultiTimeframe"][3])
        self.assertIn("没有真实板块", RULES["MSectorRotation"][3])
