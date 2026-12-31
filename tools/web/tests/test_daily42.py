"""Check QuantSim and StocksX target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily42 as source
import verify_daily42 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily42(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "ae7915d37ff6598e8441f189a45bff62eef2cd454c3243398a33dfa6d6eb8c51",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 48)
        bars = {
            m: batch.prior.studio.history({**batch.bt.market(m, 768), "years": 0})[1]
            for m in batch.bt.MODES
        }
        rows = {
            r["entry"].split("_", 1)[1]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {n for n, r in rows.items() if not r["fills"]},
            {"XSniperStrategy", "XSupertrend", "XWaveletAnalysis"},
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 1528)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 1041)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 4534)
        self.assertEqual(sum(c["rejected"] for c in probes), 1452)
        signatures = set()
        for name, row in rows.items():
            with self.subTest(name=name):
                owner, path, _, description, step = source.RULES[name]
                repo, sha, license_hash, author, license_id, framework = source.PROJECTS[owner]
                self.assertEqual(
                    row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{sha}/{path}"
                )
                self.assertEqual(
                    (row["license"], row["author"], row["framework"]),
                    (license_id, author, framework),
                )
                self.assertEqual(set(row["sourceFiles"]), set(source.FILES[owner]) | {path})
                self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
                self.assertEqual(row["sourceFiles"][path], row["sourceSha256"])
                start, end = row["sourceLines"]
                self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
                self.assertIn(signal(name, step), row["code"])
                for phrase in (
                    description,
                    source.COSTS[owner],
                    "原成本及收益不可直接比较",
                    source.DISCLOSURES[name],
                ):
                    self.assertIn(phrase, row["note"])
                signature = []
                for m, market in bars.items():
                    live = make_stream(name)
                    targets = [
                        live.step(date.fromisoformat(day), *prices) for day, *prices in market
                    ]
                    self.assertEqual(targets, data[row["id"]][m])
                    self.assertTrue(all(-1 <= v <= 1 for v in targets))
                    if owner == source.X:
                        self.assertTrue(set(targets) <= {-1, 0, 1})
                    signature.extend(targets)
                self.assertNotIn(tuple(signature), signatures)
                signatures.add(tuple(signature))
        for n, phrase in (
            ("QMomentumStrategy", "52/329"),
            ("QTurtleStrategy", "无盘中保护单"),
            ("XWaveletAnalysis", "仅探针有成交"),
            ("XNR7", "成交稀疏"),
            ("XElderRay", "无法触发"),
            ("XVWAPReversion", "权益不足"),
        ):
            self.assertIn(phrase, rows[n]["note"])

    def test_continuous_grid_and_expiry(self):
        def tape(name, prices):
            live = make_stream(name)
            return [live.step(date(2024, 1, 1), x, x, x, x, 100) for x in prices]

        self.assertEqual(tape("QGridStrategy", [100, 99, 130, 40]), [0.5, 0.55, 0.0, 1.0])
        self.assertEqual(
            tape("QMomentumStrategy", list(range(1, 73))), [0] * 60 + [1] * 10 + [0, 1]
        )

    def test_turtle_close_only(self):
        live = make_stream("QTurtleStrategy")

        def bar(c, l):
            return live.step(date(2024, 1, 1), c, c + 1, l, c, 100)

        for _ in range(20):
            self.assertEqual(bar(100, 99), 0)
        self.assertGreater(bar(101, 100), 0)
        self.assertGreater(bar(101, 80), 0)
        self.assertEqual(bar(97, 96), 0)
