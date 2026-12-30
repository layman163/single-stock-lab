from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from stocklab import random_data
from stocklab.market import read_market
from stocklab.research import Study


class RandomDataTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(random_data.parse("randmu2.5d1.2"), (Decimal("2.5"), Decimal("1.2")))
        for bad in ("RANDMU-2D1", "RANDMU2D-1", "RANDMU2D100", "RANDMU101D1",
                    "RANDMU2", "RANDMU2D1X", "RANDMU123456789D1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                random_data.parse(bad)

    def test_returns_and_initial_price(self):
        rows = random_data.rows("RANDMU2D1")
        self.assertEqual(rows[0][2:6], (Decimal(100),) * 4)
        for a,b in zip(rows, rows[1:]):
            r = b[5] / a[5] - 1
            self.assertLessEqual(r, Decimal(".02"))
            self.assertGreaterEqual(r, Decimal("-.01"))
            self.assertEqual(b[2], a[5])
            self.assertEqual((b[3], b[4]), (max(b[2], b[5]), min(b[2], b[5])))
        self.assertTrue(all(r[6:] == (100000,1,0,"") for r in rows))

    def test_seed_prefix_and_zero_bound(self):
        symbol="RANDMU2D1"
        a=random_data.rows(symbol,end="2021-04-30")
        b=random_data.rows(symbol,end="2021-05-31")
        self.assertEqual(a,b[:len(a)])
        self.assertNotEqual(a,random_data.rows(symbol,end="2021-04-30",seed=43))
        self.assertEqual({r[5] for r in random_data.rows("RANDMU0D0")},{Decimal(100)})
        up=random_data.rows("RANDMU1D0")
        down=random_data.rows("RANDMU0D1")
        self.assertTrue(all(a[5]<=b[5] for a,b in zip(up,up[1:])))
        self.assertTrue(all(a[5]>=b[5] for a,b in zip(down,down[1:])))

    def test_native_export_and_backtest(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"random"
            random_data.export(folder,"RANDMU2D1")
            symbol,bars=read_market(folder/"RANDMU2D1.csv")
            bench,reference=read_market(folder/"RANDINDEX.csv")
            self.assertEqual((symbol,bench),("RANDMU2D1","RANDINDEX"))
            self.assertEqual([a.day for a in bars],[a.day for a in reference])
            self.assertNotEqual([a.close for a in bars],[a.close for a in reference])
            books=Study(symbol,bars,reference).compare(["hold","ma200","market"])
            self.assertGreater(len(books["hold"].fills),0)
            self.assertEqual(len(books["hold"].path),len(bars))
            with self.assertRaises(FileExistsError):
                random_data.export(folder,"RANDMU2D1")
