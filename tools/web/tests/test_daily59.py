"""Check independently recorded weight-based orders, costs and disclosures."""

import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily59 as source
import verify_daily59 as batch


class Daily59(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "92ca77065e7854f3a84c0ca6a35a35deb50d3edcd8b83a23a64605271bc9fc9a",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [int(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 6)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(rows["hammer_pattern"]["fills"], 0)
        self.assertEqual(sum(r["fills"] for r in rows.values()), 21)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 256)
        self.assertEqual(sum(c["rejected"] for c in checks), 561)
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
            for f in (
                "configs/research.yaml",
                "src/features/library.py",
                "src/backtesting/engine.py",
                "src/analysis/global_report.py",
            ):
                self.assertRegex(row["sourceFiles"][f], r"^[0-9a-f]{64}$")
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertIn("Copyright (c) 2026 Quant Research Contributors", row["code"])
            for phrase in [note, source.COMMON, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            self.assertIn("拒单多于成交", row["note"])
            if name == "hammer_pattern":
                self.assertIn("仅探针有成交", row["note"])
                self.assertIn("29921", row["note"])
            else:
                self.assertIn("实际不要求覆盖", row["note"])
                self.assertIn("57899", row["note"])
        self.assertEqual(sum(r["rejected"] for r in rows.values()), 66)
        self.assertEqual(raw, batch.bt.encode(data))

    def test_signal_boundaries(self):
        def replay(name, bars):
            scope = {}
            # Only the two repository-authored adapter constants, no external source.
            exec(source.logic_for(source.RULES[name][-1]), scope)  # noqa: S102
            step = scope["DailySignal"]().step
            return [step(*bar) for bar in bars]

        # No range containment. Equal to 1.2x does not qualify.
        self.assertEqual(
            replay(
                "engulfing",
                [
                    (25, 25, 20, 20),
                    (10, 16, 10, 16),
                    (16, 16, 15, 15),
                    (20, 22, 20, 22),
                    (21, 21, 20, 20),
                    (20, 21, 20, 21),
                    (20, 20, 18, 18),
                ],
            ),
            [0, 0, 0, 1, 1, 1, 0],
        )
        # Long wick equality qualifies, opposite wick must be strictly shorter.
        self.assertEqual(
            replay(
                "hammer_pattern",
                [(10, 12, 8, 11), (11, 11, 8, 10), (11, 11, 11, 11), (10, 13, 10, 11)],
            ),
            [0, 1, 1, 0],
        )
