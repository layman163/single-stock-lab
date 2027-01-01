"""Check TrendLab Rust target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily49 as source
import verify_daily49 as batch
from import_daily_systems import signal


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily49(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "a4a319839786c3eacb57d5a1bcc57abfb0396cd217f73e2cbf4d0c79224bce5a",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 27)
        bars = {
            m: batch.studio.history({**batch.bt.market(m, 768), "years": 0})[1]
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
        self.assertEqual(sum(r["fills"] for r in rows.values()), 503)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 0)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 1052)
        self.assertEqual(sum(c["rejected"] for c in probes), 0)

        seen = set()
        for name, r in rows.items():
            with self.subTest(name=name):
                self.assertEqual(r["sourceFiles"], source.HASHES)
                self.assertEqual(r["sourceSha256"], source.HASHES[source.PATH])
                self.assertEqual(r["license"], "MIT")
                self.assertEqual(r["author"], source.AUTHOR)
                self.assertEqual(r["sourceClass"], name + "Strategy")
                self.assertEqual(
                    r["sourceUrl"], source.REPO + "/blob/" + source.REV + "/" + source.PATH
                )
                start, end = r["sourceLines"]
                self.assertIn(r["sourceUrl"] + f"#L{start}-L{end}", r["code"])
                self.assertIn("Copyright (c) 2024 TrendLab Contributors", r["code"])
                self.assertIn(source.RISK, r["note"])
                self.assertIn(source.DISCLOSURES[name], r["note"])
                self.assertIn(signal(name, source.RULES[name][-1]), r["code"])
                path = []
                for mode, market in bars.items():
                    tape = list(batch.stream(name, market))
                    self.assertEqual(tape, data[r["id"]][mode])
                    self.assertTrue(set(tape) <= {-1, 0, 1})
                    path.extend(tape)
                self.assertNotIn(tuple(path), seen)
                seen.add(tuple(path))
        self.assertIn("成交稀疏", rows["DarvasBox"]["note"])
        self.assertIn("成交稀疏", rows["Ichimoku"]["note"])

    def test_rust_account_detects_bad_price_fee_holding_and_cash(self):
        rows = [(0, 98, 102, 90, 100, 1), (1, 110, 120, 99, 115, 1)]
        tape = [[1, 1000, 0, 1000, 0, 0, 0], [0, 889.945, 1, 1004.945, 1, 110, 0.055]]
        batch.check_account(rows, tape, 1000, 5, 0)
        for i in range(1, 7):
            changed = tape[1].copy()
            changed[i] += 1
            with self.assertRaises(ValueError):
                batch.check_account(rows, [tape[0], changed], 1000, 5, 0)

    def test_larry_requires_close_not_a_wick(self):
        live = make_stream("LarryWilliams")
        for _ in range(14):
            self.assertEqual(live.step(None, 100, 101, 99, 100, 1), (False, False))
        self.assertFalse(live.step(None, 100, 110, 99, 100, 1)[0])
        self.assertTrue(live.step(None, 100, 110, 99, 106, 1)[0])
