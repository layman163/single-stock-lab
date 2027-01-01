"""Round 67 archived upstream tapes, attribution and causal position regressions."""

import csv
import hashlib
import io
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily67 as batch
from import_daily67 import FILES, PROJECTS, RULES, M, Q, ming
from import_daily_systems import signal


def tapes():
    data = {}
    for line in batch.ORDERS.read_text().splitlines():
        key, mode, values = line.split(":")
        data.setdefault(key, {})[mode] = [int(v or 0) for v in values.split(",")]
    return data


class Daily67(unittest.TestCase):
    def test_daily_targets(self):
        self.assertEqual(
            hashlib.sha256(batch.ORDERS.read_text().encode()).hexdigest(),
            "869adc7b1c58eb555cffbc1d0a7858462437c82ecfa3e84fca02ba3b8ad1f462",
        )
        data = tapes()
        self.assertEqual(batch.verify(data), 54)
        rows = [r for r in batch.bt.oss_catalog.load()["entries"] if r["id"] in data]
        self.assertEqual(sum(r["fills"] for r in rows), 1360)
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

            self.assertIn(signal(name, RULES[name][-1]), row["code"])
            self.assertIn("原成本及收益不可直接比较", row["note"])
            self.assertIn("不代表可投资业绩", row["note"])
            if owner == M:
                self.assertEqual(row["sourceClass"], name[1:] + "Strategy")
                self.assertIn("低资金", row["note"])
            else:
                self.assertEqual(row["sourceFunction"], name[1:])
                self.assertIn("拒单", row["note"])
            for mode, tape in data[row["id"]].items():
                stream = self.stream(name)
                for bar, want in zip(
                    csv.DictReader(io.StringIO(batch.bt.market(mode, 768)["prices"])),
                    tape,
                    strict=True,
                ):
                    args = (
                        date.fromisoformat(bar["Date"]),
                        *(float(bar[k]) for k in ("Open", "High", "Low", "Close", "Volume")),
                    )
                    if owner == M:
                        actual = stream.order(100000, *args)
                        self.assertEqual(actual % 100, 0)
                    else:
                        actual = stream.step(*args)
                        self.assertIn(actual, (-1, 0, 1) if owner == Q else (0, 1))
                    self.assertEqual(actual, want)
        self.assertEqual(sum(r["rejected"] for r in rows), 1949)
        self.assertEqual(sum(r["fills"] == 0 for r in rows), 2)
        self.assertEqual(len({(r["sourceUrl"], tuple(r["sourceLines"])) for r in rows}), 18)

    def stream(self, name):
        import numpy as np

        space = {"np": np}
        body = signal(name, RULES[name][-1])
        if RULES[name][0] == M:
            body += ming.BOOK[M]
        exec(body, space)  # noqa: S102
        return space["DailySignal"]()

    def test_short_history_and_direction(self):
        self.assertNotIn("MMACD", RULES)
        for name, start, after in (
            ("Qma_crossover", 199, -1),
            ("Vmoving_average_crossover", 29, 1),
            ("Egenerate_moving_average_signals", 49, 1),
        ):
            s = self.stream(name)
            for i in range(start + 1):
                c = 100 if after < 0 else i + 1
                self.assertEqual(s.step(None, c, c, c, c, 1), 0 if i < start else after)

    def test_low_cash_cannot_buy_a_lot(self):
        for capital, expected in ((10000, 0), (100000, 200)):
            s = self.stream("MMomentum")
            for _ in range(20):
                self.assertEqual(s.order(capital, None, 100, 100, 100, 100, 1), 0)
            self.assertEqual(s.order(capital, None, 110, 110, 110, 110, 1), expected)
            self.assertEqual(s.event, 1)
