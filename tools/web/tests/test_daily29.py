"""Round 29 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily29 as batch
from import_daily29 import FILES, PROJECTS, RULES, signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily29(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "e4ed04466f3523eaba38362472f4911ed8ef8227b5b440dfc91716dbaf01e308",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 15)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 85)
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
            self.assertIn(author, row["code"])
            name = row["entry"].split("_", 1)[1]
            logic = signal(name, RULES[name][-1])
            self.assertIn(logic, row["code"])
            space = {}
            # Only locally authored streaming logic, never the upstream source.
            exec(logic, space)  # noqa: S102
            for mode, tape in data[row["id"]].items():
                req = batch.bt.market(mode, 768)
                stream = space["DailySignal"]()
                self.assertIn("原成本及收益不可直接比较", row["note"])
                if owner != "xozai":
                    self.assertIn("不模拟借券和强平", row["note"])
                held = 0
                ledger = batch.bt.ledger(req, tape, allow_short=owner != "xozai")
                self.assertGreater(min(ledger["equity"]), 0)
                self.assertEqual(ledger["rejected"], 0)
                for bar, delta in zip(
                    csv.DictReader(io.StringIO(req["prices"])), tape, strict=True
                ):
                    held += delta
                    self.assertIn(held, (0, 1) if owner == "xozai" else (-1, 0, 1))
                    self.assertEqual(
                        held,
                        stream.step(
                            date.fromisoformat(bar["Date"]),
                            *(float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")),
                        ),
                    )
        self.assertEqual(sum(r["rejected"] for r in rows), 0)

    def stream(self, name):
        space = {}
        exec(signal(name, RULES[name][-1]), space)  # noqa: S102
        return space["DailySignal"]()

    def test_weekly_confirmation_lag_and_close_exit(self):
        s = self.stream("donchian")
        start = date(2024, 1, 1)
        for i in range(100):
            day = start + timedelta(days=i // 5 * 7 + i % 5)
            self.assertEqual(s.step(day, 10, 10, 9, 10, 100), 0)
        monday = start + timedelta(weeks=20)
        # Monday observes Friday's weekly level, which still has only 19 weeks.
        self.assertEqual(s.step(monday, 10, 11, 10, 11, 100), 0)
        self.assertEqual(s.step(monday + timedelta(days=1), 11, 12, 11, 12, 100), 1)
        self.assertEqual(s.step(monday + timedelta(days=2), 12, 12, 4, 12, 100), 1)
        self.assertEqual(s.step(monday + timedelta(days=3), 12, 12, 4, 4, 100), 0)

    def test_monthly_lag_and_hold(self):
        s = self.stream("TimeSeriesMomentum")
        prices = [10] * 252 + [11] + [9] * 22
        self.assertEqual([s.step(None, p, p, p, p, 1) for p in prices], [0] * 253 + [1] * 21 + [-1])

    def test_breakout_retains_direction(self):
        s = self.stream("BollingerBreakout")
        prices = [10] * 19 + [12, 10, 8, 10]
        self.assertEqual([s.step(None, p, p, p, p, 1) for p in prices][-4:], [1, 1, -1, -1])
