"""StocksX score path, direction evidence, and scope of execution claims."""

import hashlib
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily40 as source
import verify_daily40 as batch
from import_daily_systems import signal


class Daily40(unittest.TestCase):
    def test_source_targets_and_ledger(self):
        text = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(text.encode()).hexdigest(),
            "0511a50a8c65b7f2a41592f6dea935c1a4a1bc5b9225652d68751d124b18ec48",
        )
        data = {}
        for line in text.splitlines():
            key, mode, raw = line.split(":")
            self.assertNotIn(mode, data.setdefault(key, {}))
            data[key][mode] = [int(v or 0) for v in raw.split(",")]
        self.assertEqual(batch.verify(data), 66)
        rows = {
            r["entry"].split("_", 1)[1]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {k for k, r in rows.items() if not r["fills"]},
            {"XBollingerSqueeze", "XFlashCrashDetection", "XPOVStrategy"},
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 4857)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 2756)
        probes = [p for r in rows.values() for p in r["prefixChecks"].values()]
        self.assertEqual(sum(p["fills"] for p in probes), 11894)
        self.assertEqual(sum(p["rejected"] for p in probes), 5757)
        markets = {
            m: batch.prior.studio.history({**batch.bt.market(m, 768), "years": 0})[1]
            for m in batch.bt.MODES
        }
        signatures = set()
        for name, row in rows.items():
            with self.subTest(name=name):
                owner, path, _, note, step = source.RULES[name]
                repo, sha, license_hash, author, license_id, framework = source.PROJECTS[owner]
                self.assertEqual(
                    (row["license"], row["author"], row["framework"]),
                    (license_id, author, framework),
                )
                self.assertEqual(
                    row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{sha}/{path}"
                )
                self.assertEqual(set(row["sourceFiles"]), set(source.prior.FILES[owner]) | {path})
                self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
                self.assertEqual(row["sourceFiles"][path], row["sourceSha256"])
                start, end = row["sourceLines"]
                self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
                for phrase in (
                    note,
                    "StrategyScorer",
                    "原成本及收益不可直接比较",
                    "手续费只扣一次",
                    source.DISCLOSURES[name],
                ):
                    self.assertIn(phrase, row["note"])
                if not row["fills"]:
                    self.assertIn("仅探针有成交", row["note"])
                logic = signal(name, step)
                self.assertIn(logic, row["code"])
                space = {"np": np}
                # Only the locally authored incremental calculation. Never execute upstream here.
                exec(logic, space)  # noqa: S102
                signature = []
                for m, bars in markets.items():
                    stream = space["DailySignal"]()
                    targets = [stream.step(*bar) for bar in bars]
                    self.assertTrue(set(targets) <= {-1, 0, 1})
                    self.assertEqual(data[row["id"]][m], targets)
                    signature.extend(targets)
                self.assertNotIn(tuple(signature), signatures)
                signatures.add(tuple(signature))
        self.assertIn("无真实报价", rows["XMarketMaking"]["note"])
        self.assertIn("无配对", rows["XCointegrationPair"]["note"])
        self.assertIn("未使用参与率", rows["XPOVStrategy"]["note"])
        self.assertIn("最低权益约442、7474", rows["XARFIMA"]["note"])
        self.assertIn("6笔、拒单246次", rows["XImplementationShortfallEnhanced"]["note"])

    def test_sparse_reverse_branches(self):
        import math

        for name, index, expected in (
            ("XBollingerSqueeze", 100, [1]),
            ("XFlashCrashDetection", 200, [1, -1]),
        ):
            space = {"np": np}
            exec(signal(name, source.RULES[name][-1]), space)  # noqa: S102
            live = space["DailySignal"]()
            values = []
            for i in range(257):
                p = {100: 115, 200: 90, 201: 94}.get(i, 100 + 0.1 * math.sin(i))
                values.append(live.step(None, p, p + 1, p - 1, p, 1000))
            self.assertEqual(values[index : index + len(expected)], expected)
