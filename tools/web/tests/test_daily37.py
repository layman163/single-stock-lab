"""Round 37 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily37 as batch
from import_daily37 import BOOK, FILES, PROJECTS, RULES, R, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily37(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "5634e295d2072737fa256c345ffc3d41335fbcc16363dc128cb9162aae0cee76",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 60)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 594)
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

                self.assertIn("单边3基点" if owner == R else "按剩余现金10%", row["note"])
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
        self.assertEqual(sum(r["status"] == "no_trades" for r in rows), 7)
        probes = [v for r in rows for v in r["prefixChecks"].values()]
        self.assertEqual(sum(v["fills"] for v in probes), 1973)
        self.assertEqual(sum(v["rejected"] for v in probes), 0)

    def test_original_sale_fee_on_requested_quantity(self):
        space = {}
        exec(signal("test", "return 1 if i==0 else -1") + BOOK["harshith8gowda"], space)  # noqa: S102
        rule = space["DailySignal"]()
        self.assertEqual(rule.order(10000, None, 100, 100, 100, 100, 1), 10)
        before = rule.cash
        self.assertEqual(rule.order(10000, None, 10, 10, 10, 10, 1), -10)
        self.assertAlmostEqual(rule.cash, before + 10 * 9.995 - 89 * 9.995 * 0.001)
        self.assertEqual(rule.qty, 0)

    def test_no_loss_rsi_and_close_only_exit(self):
        import numpy as np

        scope = {"np": np}
        exec(signal("test", RULES["RMomentumExplosion"][-1]) + BOOK[R], scope)  # noqa: S102
        rule = scope["DailySignal"]()
        for price in range(100, 170):
            self.assertEqual(rule.order(100000, None, price, price, price, price, 100), 0)
        exec(signal("test", RULES["RVolatilityBreakout"][-1]) + BOOK[R], scope)  # noqa: S102
        rule = scope["DailySignal"]()
        for _ in range(20):
            rule.order(100000, None, 100, 101, 99, 100, 100)
        self.assertEqual(rule.order(100000, None, 100, 103, 99, 102, 100), 98)
        self.assertEqual(rule.order(100000, None, 102, 104, 40, 101, 100), 0)
        self.assertEqual(rule.order(100000, None, 100, 101, 49, 50, 100), -98)
