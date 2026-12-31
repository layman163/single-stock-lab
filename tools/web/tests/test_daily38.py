"""Round 38 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily38 as batch
from import_daily38 import FILES, PROJECTS, RULES, R, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily38(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "db0c361a30cd6c1c6b2253915045cda9b295efff0712cca15699323d66c3c81e",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 39)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 1106)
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

                self.assertIn("原版多空" if owner == R else "收盘全额", row["note"])
                counts = [row["prefixChecks"][k] for k in ("trend", "cycle", "shock")]
                expected = "、".join(f"{a['fills']}/{a['rejected']}" for a in [row, *counts])
                self.assertIn(expected, row["note"])
                if min(a["fills"] for a in [row, *counts]) < 10:
                    self.assertIn("样本成交稀疏", row["note"])
                if any(a["rejected"] > a["fills"] for a in [row, *counts]):
                    self.assertIn("拒单多于成交", row["note"])
                ledger = batch.bt.ledger(req, tape, allow_short=owner == R)
                self.assertGreater(min(ledger["equity"]), 0)
                cash, held, pending, prior = 100000.0, 0, 0, 0
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    o, h, l, c, v = (
                        float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")
                    )
                    if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                        cash -= pending * o + abs(pending) * o * 0.0005
                        held += pending
                    w = stream.step(date.fromisoformat(bar["Date"]), o, h, l, c, v)
                    self.assertTrue((-1 if owner == R else 0) <= w <= 1)
                    self.assertEqual(delta, int((cash + held * c) * w / c) - held)
                    pending, prior = delta, c
        self.assertEqual(sum(r["rejected"] for r in rows), 1184)

        probes = [v for r in rows for v in r["prefixChecks"].values()]
        self.assertEqual(sum(v["fills"] for v in probes), 3057)
        self.assertEqual(sum(v["rejected"] for v in probes), 2489)
        self.assertEqual(sum(r["status"] == "no_trades" for r in rows), 2)

    def test_retreat_to_flat_and_persistent_orch(self):
        import numpy as np

        def play(name, prices):
            scope = {"np": np}
            exec(signal(name, RULES[name][-1]), scope)  # noqa: S102
            rule = scope["DailySignal"]()
            return [rule.step(None, c, c, c, c, 1) for c in prices]

        self.assertEqual(play("VThreeBarReversal", [1, 2, 3, 4, 3, 2, 1]), [0, 0, 0, -1, 0, 0, 1])
        self.assertEqual(
            play("ADualMomentum", [10] * 90 + [11] + [9] * 21), [0] * 90 + [1] * 21 + [0]
        )
        self.assertEqual(play("VDojiReversal", [10, 11, 11, 11]), [0, 0, -1, 0])
        self.assertNotIn("VTimeSeriesMomentum", RULES)

    def test_risk_text(self):
        from import_daily38 import DISCLOSURES

        self.assertEqual(set(DISCLOSURES), set(RULES))
        self.assertIn("最低权益约70、625", DISCLOSURES["VThreeBarReversal"])
        self.assertIn("14/367", DISCLOSURES["AHeikinAshi"])

    def test_both_demo_budgets_have_complete_fills(self):
        import numpy as np
        import studio
        from import_daily38 import DISCLOSURES

        _, rows, _ = studio.history({"source": "demo", "years": 0})
        bars = [
            dict(zip(("Date", "Open", "High", "Low", "Close", "Volume"), row, strict=True))
            for row in rows
        ]
        for k, v in RULES.items():
            d = {"np": np}
            exec(signal(k, v[-1]), d)  # noqa: S102
            counts = []
            lows = []
            for initial in (10000, 100000):
                cash, held, pending, prior = initial, 0, 0, 0
                s = d["DailySignal"]()
                fills = rejected = 0
                low = initial
                for b in bars:
                    o, h, l, c, vol = [
                        float(b[x]) for x in ("Open", "High", "Low", "Close", "Volume")
                    ]
                    self.assertFalse(
                        pending > -held > 0
                        and prior * pending * 1.0005 <= cash < o * pending * 1.0005,
                        (k, initial, b["Date"]),
                    )
                    if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                        cash -= pending * o + abs(pending) * o * 0.0005
                        held += pending
                        fills += 1
                    elif pending:
                        rejected += 1
                    w = s.step(date.fromisoformat(b["Date"]), o, h, l, c, vol)
                    low = min(low, cash + held * c)
                    pending = int((cash + held * c) * w / c) - held
                    prior = c
                counts.append(f"{fills}/{rejected}")
                lows.append(f"{low:.0f}")
            self.assertIn("分别为" + "、".join(counts) + "、", DISCLOSURES[k])
            self.assertIn("最低权益约" + "、".join(lows) + "，", DISCLOSURES[k])
