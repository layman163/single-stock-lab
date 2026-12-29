"""Offline test suite, using only disposable databases."""

from datetime import datetime
from decimal import Decimal as D
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import barstore

A, B, C, E = "2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08"


def bar(day, close="4.10000000000000000001200", vol=1000):
    return (day, D("4.350"), D("5.00"), D("3.75"), D(close), vol, {"FHcontent": "0.01美元"})


class TestStore(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(folder.cleanup)
        p = patch.object(barstore, "DB_PATH", Path(folder.name) / "db" / "daily.sqlite3")
        p.start()
        self.addCleanup(p.stop)
        self.assertIsNone(barstore.get("ABC", "sip"))
        self.rows = [bar(A), bar(B), bar(C)]
        self.pay = {A: (B, "Alpaca"), C: (E, "Alpaca")}
        self.fetched = barstore.update("ABC", "sip", self.rows, self.pay, "第一批", C)
        self.initial = barstore.get("ABC", "sip")

    def test_precision_feed_and_symbol(self):
        self.assertEqual(
            self.initial,
            dict(rows=self.rows, pay=self.pay, note="第一批", cutoff=C, fetched=self.fetched),
        )
        self.assertIsNotNone(datetime.fromisoformat(self.fetched).tzinfo)
        self.assertEqual(str(self.initial["rows"][0][4]), str(self.rows[0][4]))
        self.assertIsNone(barstore.get("ABC", "iex"))
        self.assertIsNone(barstore.get("XYZ", "sip"))
        barstore.update("ABC", "iex", [bar(B, "4.25")], {}, "iex", B)
        barstore.update("XYZ", "sip", [bar(B, "4.50")], {}, "xyz", B)
        self.assertEqual(barstore.get("ABC", "sip"), self.initial)
        self.assertEqual(barstore.get("ABC", "iex")["note"], "iex")
        self.assertEqual(barstore.get("XYZ", "sip")["note"], "xyz")

    def test_tail_and_reset(self):
        tail = [bar(B, "4.50"), bar(C, "4.75"), bar(E)]
        barstore.update("ABC", "sip", tail, {}, "增量", E, replace_from=B)
        series = barstore.get("ABC", "sip")
        self.assertEqual(series["rows"], [bar(A)] + tail)
        self.assertEqual(series["pay"], {A: self.pay[A]})
        self.assertEqual(series["cutoff"], E)
        barstore.update("ABC", "sip", tail, {}, "完整", E)
        self.assertEqual(barstore.get("ABC", "sip")["rows"], tail)

    def test_validation_preserves_previous_snapshot(self):
        for rows in (
            [],
            [bar(B), bar(E)],
            [bar(C)],
            [bar(C), bar(B)],
            [bar(B), bar(B)],
            [bar(B), bar(C, "6")],
            [bar(B), bar(C, "NaN")],
            [bar(B), bar(C, vol=-1)],
            [bar(B), bar(C, vol=2.5)],
            [bar("2026-02-30")],
            [bar(A), bar(B), bar(C)],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                barstore.update("ABC", "sip", rows, {}, "错误", E, replace_from=B)
            self.assertEqual(barstore.get("ABC", "sip"), self.initial)
        with self.assertRaises(ValueError):
            barstore.update("ABC", "sip", self.rows, {C: (B, "Alpaca")}, "", C)
        with self.assertRaises(ValueError):
            barstore.update("ABC", "sip", [bar(A), bar(C)], {}, "", C)
        with self.assertRaises(ValueError):
            barstore.update("ABC", "sip", [bar(A), bar(B)], {}, "", B)
        self.assertEqual(barstore.get("ABC", "sip"), self.initial)

    def test_transaction_rolls_back(self):
        db = sqlite3.connect(barstore.DB_PATH)
        db.execute("""CREATE TRIGGER failwrite BEFORE INSERT ON bars
                      WHEN NEW.day='2026-01-08' BEGIN SELECT RAISE(ABORT, 'test'); END""")
        db.close()
        with self.assertRaises(sqlite3.IntegrityError):
            barstore.update("ABC", "sip", [bar(C, "4.25"), bar(E)], {}, "失败", E, replace_from=C)
        self.assertEqual(barstore.get("ABC", "sip"), self.initial)


if __name__ == "__main__":
    unittest.main()
