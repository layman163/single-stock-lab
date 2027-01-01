"""Check pinned upstream record target tapes, declarations and execution limits."""

import hashlib
import sys
import unittest
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily62 as source
import verify_daily62 as batch
from import_daily_systems import signal
from near_duplicates import identity, screen
from verify_causal_ports import check_distinct


def make_stream(name):
    # Only local incremental formulas. The upstream sources require the isolated runner.
    scope = {"np": np}
    exec(signal(name, source.RULES[name][-1]), scope)  # noqa: S102
    return scope["DailySignal"]()


class Daily62(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "dfc98390bbf062e3170cbc487810f7203390f4e9e3e1660380a3dd811b7a7067",
        )
        data = {}
        for line in raw.splitlines():
            key, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(key, {}))
            data[key][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 24)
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
        self.assertEqual(sum(r["fills"] for r in rows.values()), 376)
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 863)
        probes = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in probes), 1600)
        self.assertEqual(sum(c["rejected"] for c in probes), 1390)

        self.assertEqual(len({identity(r) for r in rows.values()}), 8)
        for name, row in rows.items():
            owner, path, _, note, _ = source.RULES[name]
            repo, commit, license_hash, author, spdx, framework = source.PROJECTS[owner]
            self.assertEqual(row["framework"], framework)
            self.assertEqual(row["author"], author)
            self.assertEqual(row["license"], spdx)
            self.assertEqual(row["sourceFiles"]["LICENSE"], license_hash)
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertTrue(screen(row).startswith("similar:"))
            for phrase in (
                note,
                source.DISCLOSURES[name],
                "可能与其他策略相似",
                "不模拟借券、强平",
            ):
                self.assertIn(phrase, row["note"])
            for m, market in bars.items():
                live = make_stream(name)
                targets = [live.step(date.fromisoformat(day), *prices) for day, *prices in market]
                self.assertEqual(targets, data[row["id"]][m])
        self.assertIn("501、36461", rows["Qibs_reversion"]["note"])
        self.assertIn("18/298", rows["Qrsi_trend"]["note"])

    def test_same_trace_allowed_but_inactive_or_altered_still_blocked(self):
        traces = {mode: {"directions": "same", "fills": 1} for mode in batch.bt.MODES}
        row = {"entry": "example", "prefixChecks": traces}
        seen = set()
        for _ in range(2):
            check_distinct(row, traces, seen)
        for fills in (0, 2):
            with self.assertRaises(ValueError):
                check_distinct(row, {k: dict(v, fills=fills) for k, v in traces.items()}, seen)

    def test_source_identity(self):
        row = {
            "path": "strategy.py",
            "sourceUrl": "https://github.com/a/b/blob/v/strategy.py",
            "entry": "old",
            "sourceSha256": "a" * 64,
            "sourceLines": [1, 10],
        }
        self.assertEqual(identity(row), identity(dict(row, entry="renamed", id="other")))
        self.assertNotEqual(identity(row), identity(dict(row, sourceLines=[12, 30])))
        self.assertNotEqual(
            identity(row),
            identity(dict(row, sourceUrl="https://github.com/a/c/blob/v/strategy.py")),
        )
