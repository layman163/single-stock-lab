"""Round 66 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily66 as batch
from import_daily32 import FILES, signal
from import_daily66 import PROJECTS, RULES


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily66(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "614d1b0242e1ebe1b2ffca15a5ffeae5bdbe33c96e441b5166ed4e24ad22371c",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 87)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 2351)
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

            self.assertIn("资金利用率很低", row["note"])
            self.assertEqual(row["sourceClass"], name)
            self.assertIn("#L{}-L{}".format(*row["sourceLines"]), row["code"])
            probes = [row["prefixChecks"][m]["fills"] for m in ("trend", "cycle", "shock")]
            self.assertGreater(sum(probes), 0)
            self.assertIn(
                "、".join(f"{n}/0" for n in (row["fills"], row["fills"], *probes)), row["note"]
            )
            if min(*probes, row["fills"]) < 10:
                self.assertIn("成交稀疏", row["note"])
            if name in {"MoneyFlow", "VolRiskPremium"}:
                self.assertEqual(row["status"], "no_trades")
                self.assertIn("仅探针有成交", row["note"])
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
            sum(probe["fills"] for r in rows for probe in r["prefixChecks"].values()), 6114
        )

    def stream(self, name):
        # Execute only the locally written implementation, never the upstream project.
        import numpy as np

        space = {"np": np}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_both_channels_use_entry_period(self):
        s = self.stream("TurtleTrading")
        for i in range(20):
            self.assertEqual(s.step(None, 100, 105, 80 if i == 0 else 95, 100, 1), 0)
        self.assertEqual(s.step(None, 94, 96, 93, 94, 1), 0)
        self.assertEqual(s.step(None, 93, 96, 92, 93, 1), -1)
        self.assertEqual(s.step(None, 105, 106, 103, 105, 1), 1)

    def test_recurrent_excludes_current_return(self):
        s = self.stream("RecurrentWeightedStrategy")
        for i in range(120):
            self.assertEqual(s.step(None, 100, 100, 100, 100, 1), 0)
        self.assertEqual(s.step(None, 120, 120, 120, 120, 1), 0)
        self.assertEqual(s.step(None, 60, 60, 60, 60, 1), 1)

    def test_definition_filter(self):
        code = batch.definitions(b"raise RuntimeError()\nclass Demo: pass\nAlias = Demo")
        self.assertEqual(code, "class Demo:\n    pass")
