"""Check independently recorded weight-based orders, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily60 as source
import verify_daily60 as batch


class Daily60(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "7c7baaf4c77adb081a98a9f14caef13f70507f6543664baf072b55110161d0be",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [int(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 9)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(rows["s3_momentum_signal"]["fills"], 7)
        self.assertEqual(sum(r["fills"] for r in rows.values()), 107)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 190)
        self.assertEqual(sum(c["rejected"] for c in checks), 0)
        seen = set()
        for name, row in rows.items():
            owner, path = source.A, source.SCRIPT
            _, note, _ = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]

            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            self.assertRegex(row["sourceFiles"]["scripts/report.py"], r"^[0-9a-f]{64}$")
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("Copyright (c) 2026 yudabitrends", row["code"])
            for phrase in [note, source.COMMON, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            self.assertIn("资金利用率可能极低", row["note"])
            if name == "s3_momentum_signal":
                self.assertIn("周期探针无成交", row["note"])
                self.assertIn("成交稀疏", row["note"])
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 0)
        self.assertEqual(raw, batch.bt.encode(data))

    @staticmethod
    def signal(name):
        scope = {}
        # Only the adapter constants authored here, never downloaded upstream code.
        exec(source.logic_for(source.RULES[name][-1]), scope)  # noqa: S102
        return scope["DailySignal"]().step

    def test_signal_warmup_and_cooldown(self):
        step = self.signal("s1_trend_signal")
        self.assertEqual([step(c, 1) for c in range(100, 130)], [0] * 29 + [1])
        self.assertEqual(step(30, 2), 0)
        self.assertEqual([step(150, 2) for _ in range(7)], [0] * 6 + [1])

    def test_month_change_and_early_internal_state(self):
        step = self.signal("s3_momentum_signal")
        # First eligible month transition precedes the first public signal.
        prices = [100] * 231 + [110] * 21
        self.assertEqual([step(c, 1) for c in prices], [0] * 252)
        self.assertEqual([step(110, 2) for _ in range(8)], [0] * 7 + [1])
        self.assertEqual(step(50, 2), 1)
        self.assertEqual(step(50, 3), 0)

    def test_score_exit_uses_signal_close(self):
        step = self.signal("s2_score_signal")
        states = [step(100 if i < 259 else 110, 1) for i in range(260)]
        self.assertEqual(states, [0] * 259 + [1])
        self.assertEqual(step(101, 1), 0)
