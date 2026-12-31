"""Check StocksX direction tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily41 as source
import verify_daily41 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily41(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "d8c8981b964d27fc679312d3533867ad5c8b4286bdc292a10e8327c13ae411a8",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [int(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 63)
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
            {n for n, r in rows.items() if not r["fills"]}, {"XVIXTrading", "XEnsembleVotingFinal"}
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 4057)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 2906)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 11197)
        self.assertEqual(sum(c["rejected"] for c in probes), 4320)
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
                self.assertEqual(set(row["sourceFiles"]), set(source.prior.FILES[owner]) | {path})
                self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
                self.assertEqual(row["sourceFiles"][path], row["sourceSha256"])
                start, end = row["sourceLines"]
                self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
                self.assertIn(signal(name, step), row["code"])
                for phrase in (
                    description,
                    "StrategyScorer",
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
                    self.assertTrue(set(targets) <= {-1, 0, 1})
                    signature.extend(targets)
                self.assertNotIn(tuple(signature), signatures)
                signatures.add(tuple(signature))
        for n, phrase in (
            ("XLevel2Analysis", "不读盘口"),
            ("XTransformerPredict", "无神经网络"),
            ("XVIXTrading", "无外部"),
            ("XKellyCriterion", "20/133"),
            ("XYieldCurve", "最低约2433"),
        ):
            self.assertIn(phrase, rows[n]["note"])

    def test_calendar_uses_dates_not_row_offset(self):
        live = make_stream("XSeasonalStrategy")
        self.assertEqual(
            [live.step(date(2024, m, 1), 100, 101, 99, 100, 1) for m in range(1, 13)],
            [1, 0, 0, 1, -1, -1, -1, -1, -1, 0, 1, 1],
        )
