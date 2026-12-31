"""Check Devin Liang target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily44 as source
import verify_daily44 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily44(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "6f944816dd529ebc60f8f969d477ef0d17d365d56a9f0971cc46180011d431b0",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 15)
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
            set(),
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 1849)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 428)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 4605)
        self.assertEqual(sum(c["rejected"] for c in probes), 247)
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
                    self.assertTrue(all(0 <= v <= 1 for v in targets))
                    signature.extend(targets)
                self.assertNotIn(tuple(signature), signatures)
                signatures.add(tuple(signature))
        self.assertIn("52/358", rows["Lzscore"]["note"])
        self.assertIn("成交稀疏", rows["Lewma"]["note"])
        self.assertIn("23708", rows["Lrsi"]["note"])

    def test_default_cap_and_warmup(self):
        for name in ("Lrsi", "Lzscore"):
            stream = make_stream(name)
            values = [stream.step(None, c, c, c, c, 100) for c in [100] * 25 + [40, 181]]
            self.assertEqual(values[:-1], [1] * 26)
            self.assertEqual(values[-1], 0 if name == "Lzscore" else 0.2)

    def test_rsi_exactly_seventy_keeps_full_weight(self):
        stream = make_stream("Lrsi")
        for price in [100] * 25 + [40, 180]:
            weight = stream.step(None, price, price, price, price, 100)
        self.assertEqual(weight, 1)
