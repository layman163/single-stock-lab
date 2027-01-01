"""Round 39 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily39 as batch
from import_daily39 import FILES, PROJECTS, RULES, R
from import_daily_systems import signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily39(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "35878a24f2b3f37f2fb80b0607d7defa2862fb1bf44b883095509c683809484d",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 69)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 4097)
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

                self.assertIn("原版按前日" if owner == R else "StrategyScorer", row["note"])
                counts = [row["prefixChecks"][k] for k in ("trend", "cycle", "shock")]
                expected = "、".join(f"{a['fills']}/{a['rejected']}" for a in [row, *counts])
                self.assertIn(expected, row["note"])
                if min(a["fills"] for a in [row, *counts]) < 10:
                    self.assertIn("样本成交稀疏", row["note"])
                if any(a["rejected"] > a["fills"] for a in [row, *counts]):
                    self.assertIn("拒单多于成交", row["note"])
                self.assertIn("手续费只扣一次", row["note"])
                ledger = batch.ledger(req, tape)
                if min(ledger["equity"]) < 70000:
                    self.assertIn("七成", row["note"])
                for bar, target in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    o, h, l, c, v = (
                        float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")
                    )
                    w = stream.step(date.fromisoformat(bar["Date"]), o, h, l, c, v)
                    self.assertIn(w, (-1, 0, 1))
                    self.assertEqual(w, target)
        self.assertEqual(sum(r["rejected"] for r in rows), 2393)
        probes = [v for r in rows for v in r["prefixChecks"].values()]
        self.assertEqual(sum(v["fills"] for v in probes), 10958)
        self.assertEqual(sum(v["rejected"] for v in probes), 4282)
        self.assertEqual([r["entry"] for r in rows if not r["fills"]], ["StocksX_XFlagPennant"])

    def test_partial_cover_account(self):
        data = tapes()
        ids = {r["entry"]: r["id"] for r in batch.oss_catalog.load()["entries"]}
        for name, mode, old, new, refused in (
            ("VGapAndGo", "trend", 254, 255, 118),
            ("VHurstExponent", "trend", 362, 364, 228),
            ("VHurstExponent", "cycle", 374, 381, 23),
        ):
            rows = batch.studio.history({**batch.market(mode, 768), "years": 0})[1]
            weights = data[ids["FinlibDaily_" + name]][mode]
            states, equity, legacy, fills, rejected, _ = batch.account(rows, weights, 100000.0)
            self.assertEqual((len(legacy), len(fills), rejected), (old, new, refused))
            for i, size, price, fee, kind in fills:
                if [i, size, price, fee, kind] not in legacy:
                    self.assertEqual(states[i - 1][0], -size)
                    self.assertEqual(states[i][0], 0)
                    self.assertAlmostEqual(
                        equity[i], states[i - 1][1] - price * size - fee, places=6
                    )
