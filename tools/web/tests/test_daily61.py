"""Check independently recorded weight-based orders, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily61 as source
import verify_daily61 as batch


class Daily61(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "2eb413e0912bfb210620461c19594cfac429f1f3dc64fbfc9891bd19ca7302b4",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [int(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 15)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {k for k, r in rows.items() if not r["fills"]}, {"Breakout", "DoubleBottom"}
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 534)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 1068)
        self.assertEqual(sum(c["rejected"] for c in checks), 0)
        seen = set()
        for name, row in rows.items():
            module, _, note, _, _ = source.RULES[name]
            owner, path = source.A, "tradebot/strategies/" + module + ".py"
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]

            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            for f in (
                "tests/conftest.py",
                "tests/test_reversal.py",
                "tradebot/backtest/engine.py",
                "tradebot/strategies/indicators.py",
                "tradebot/strategies/swing.py",
            ):
                self.assertRegex(row["sourceFiles"][f], r"^[0-9a-f]{64}$")
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("Copyright (c) 2026 Swing Agent authors", row["code"])
            for phrase in [note, source.COMMON, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            self.assertIn("无SPY", row["note"])
            self.assertIn("20%", row["note"])
            self.assertEqual("仅探针有成交" in row["note"], name in {"Breakout", "DoubleBottom"})
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 0)
        self.assertEqual(raw, batch.bt.encode(data))

    def test_signal_boundaries(self):
        def rule(name):
            scope = {}
            _, _, _, mult, body = source.RULES[name]
            # Repository-authored adapter constants only.
            exec(source.logic_for(name, mult, body), scope)  # noqa: S102
            return scope["DailySignal"]()

        breakout = rule("Breakout")
        for _ in range(99):
            self.assertEqual(breakout.step(101, 99, 100, 100), 0)
        self.assertEqual(breakout.step(103, 101, 102, 200), 0.2)
        self.assertEqual(breakout.step(103, 100, 101, 100), 0.2)
        # Low crosses the threshold despite the close above it.
        self.assertEqual(breakout.step(102, 90, 101, 100), 0)
        recovery = rule("BottomRecovery")
        for low in [99] * 5 + [90] + [99] * 4:
            recovery.step(101, low, 100, 100)
        self.assertEqual(recovery.bottom, 0)
        recovery.step(101, 99, 100, 100)
        self.assertEqual(recovery.bottom, 90)
