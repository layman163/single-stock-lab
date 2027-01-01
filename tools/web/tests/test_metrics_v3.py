import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import behavior
import diagnostics as d
import offline_v3
import stress
import studio

from stocklab.market import FIELDS
from tools.web.tests.test_evaluation_quality import bar


class Diagnostics(unittest.TestCase):
    def test_actual_stock_dividend_split_and_open_cycle(self):
        from stocklab.ledger import Ledger

        bars = [
            bar(0, 100),
            bar(1, 100),
            bar(2, 50)._replace(split=2, dividend=1, pay=bar(3).day),
            bar(3, 50),
            bar(4, 50),
        ]
        account = Ledger(1000000, bars[0].day, "test", 5)
        for i, state in enumerate([0.49, 0, -1, 1], 1):
            account.execute(i, bars[i - 1], bars[i], state)
        exposure, cycles = d.native_book(account.verify(), [b.day for b in bars])
        self.assertEqual(cycles, [(93.10, 2)])
        self.assertEqual(exposure[2], 4900)
        self.assertGreater(exposure[-1], 0)

    def test_limits(self):
        for p in [
            {},
            {"slippage": 0},
            {"slippage": 101},
            {"slippage": True},
            {"sensitivity": ["x", float("inf")]},
            {"fee": 4},
        ]:
            with self.assertRaises(ValueError):
                stress.validate(p)
        stress.validate({"slippage": 10, "sensitivity": ["period", 45]})

    def test_tail_drawdown_relative(self):
        equity = [100, 80, 100] + [100] * 98
        result = d.calculate(equity, equity, lambda: ([0] * 101, []))
        self.assertAlmostEqual(result["cvar95"]["value"], 0.04)
        self.assertAlmostEqual(result["ulcer"]["value"], 0.2 / math.sqrt(101))
        self.assertAlmostEqual(result["beta"]["value"], 1)
        self.assertAlmostEqual(result["alpha"]["value"], 0)
        self.assertIsNone(result["ir"]["value"])
        self.assertIsNone(result["hac"]["value"])
        self.assertIsNone(
            d.calculate(equity[:100], equity[:100], lambda: ([0] * 100, []))["cvar95"]["value"]
        )
        self.assertIsNone(
            d.calculate(equity, [100] * 101, lambda: ([0] * 101, []))["beta"]["value"]
        )
        self.assertTrue(
            all(v["value"] is None for v in d.diagnose([100, -1], [100, 90], None).values())
        )
        walk = [100 + i * 0.01 + math.sin(i) for i in range(260)]
        self.assertIsNotNone(
            d.calculate(walk, [100] * 260, lambda: ([0] * 260, []))["hac"]["value"]
        )

    def test_scale_reverse_cover_open_and_fees(self):
        # 2@10 then sell 1@14, flip to -2@13 then cover @15. Last long is unclosed.
        fills = [
            [0, 2, 10, 0.2],
            [1, -1, 14, 0.1],
            [2, -3, 13, 0.3],
            [3, 2, 15, 0.2],
            [4, 1, 15, 0.1],
        ]
        eq = [99.8, 107.7, 106.4, 102.2, 102.1]

        def book():
            return d.studio_book(eq, fills, [10, 14, 13, 15, 15], 100)

        exposure, trades = book()
        self.assertEqual(exposure, [20, 14, 26, 0, 15])
        self.assertEqual(len(trades), 2)
        out = d.diagnose(eq, eq, book)
        self.assertAlmostEqual(out["pf"]["value"], 6.6 / 4.4)
        self.assertAlmostEqual(out["payoff"]["value"], 1.5)
        self.assertEqual(out["duration"]["value"], 1.5)
        eq[-1] += 1
        self.assertIsNone(d.diagnose(eq, eq, book)["pf"]["value"])

    @unittest.skipUnless(studio.local_available(), "needs isolated worker")
    def test_two_real_open_stresses_and_series(self):
        bars = tuple(bar(i, 100)._replace(high=101, low=99) for i in range(90))
        prices = (
            ",".join(FIELDS)
            + "\n"
            + "".join(f"DEMO,{b.day},100,101,99,100,1000,1,0,\n" for b in bars)
        )
        native = {
            "engine": "native",
            "id": "w50",
            "params": {"weight": 10, "mode": "bars", "interval": 100},
        }
        code = """import backtrader as bt
from stocklab.series import compute
class Buy(bt.Strategy):
    def next(self):
        if len(self)==1 and compute('obv',[100],volume=[10])[0]==10:
            self.buy(size=10)
"""
        bt = {"engine": "studio", "code": code, "entry": "Buy", "params": {}, "modules": {}}
        for s in (native, bt):
            # $100 -> $100.10 actual fill. Native commission is rounded to cents.
            result = stress.extra(
                s, {"capital": 10000, "stake": 1}, bars, (), prices, 10, "slippage", -0.00005
            )
            self.assertEqual(result["fills"], 1)
            self.assertAlmostEqual(result["value"], -0.0001, places=6)
        self.assertEqual(native["params"]["weight"], 10)

    def test_probe_budget_unsupported_and_decay(self):
        with self.assertRaises(ValueError):
            stress.extra({"params": {}}, {}, (), (), "", ["missing", 1], "sensitivity", 0)
        rows = [
            {
                "engine": "x",
                "id": "a",
                "symbol": "Z",
                "window": k,
                "scenario": "base",
                "status": "ok",
                "metrics": {"diagnostics": {"x": 1}, "insolvent": False},
                "actual_start": "2022-01-01",
                "actual_end": "2023-01-01",
                "ret": r,
                "baseline": {"ret": 0},
            }
            for k, r in [("full", 0), ("research", 0.2), ("holdout", 0.1)]
        ]
        d.add_decay(rows)
        self.assertAlmostEqual(
            rows[0]["metrics"]["diagnostics"]["decay"]["value"],
            1.2 ** (365.2425 / 365) - 1.1 ** (365.2425 / 365),
        )
        d.add_decay(rows[:-1])
        self.assertIsNone(rows[0]["metrics"]["diagnostics"]["decay"]["value"])


class Behavior(unittest.TestCase):
    def test_board(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("optional numpy")
        symbols = list(range(10))
        dates = {s: [bar(i).day for i in range(80)] for s in symbols}
        summaries = {u: {"eligible": u != "f", "basis": "y" if u == "e" else "x"} for u in "abcdef"}

        def get(uid, s):
            active = uid != "c" and s < (7 if uid == "d" else 8)
            return {
                "dates": dates[s],
                "equity": [100 + math.sin(i) if active else 100 for i in range(80)],
                "fills": [[0, 1]] if active else [],
                "metrics": [0.1, -0.1, 0.1, -0.1],
            }

        result = behavior.compare(symbols, summaries, get, dates)
        self.assertEqual(
            (result["possible"], result["comparable"], result["groups"]), (15, 1, [["a", "b"]])
        )
        self.assertEqual(result["candidates"][0]["active"], 8)
        self.assertEqual(behavior.complete_links("abc", {("a", "b"), ("b", "c")}), [["a", "b"]])
        for change in [
            {"fills": [[0, -1]]},
            {"metrics": [-0.5, -0.2, 0.3, 0]},
            {"equity": [100 + 2 * math.sin(i) for i in range(80)]},
        ]:

            def altered(uid, s, change=change):
                item = get(uid, s)
                if uid == "b":
                    item.update(change)
                return item

            self.assertFalse(behavior.compare(symbols, summaries, altered, dates)["candidates"])
        with self.assertRaises(ValueError):
            behavior.compare(symbols[:9], summaries, get, dates)

    def test_selection_risk(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("optional numpy")
        self.assertIsNone(behavior.selection_risk(np.ones((19, 8)))["value"])
        self.assertIsNone(behavior.selection_risk(np.ones((20, 8)))["value"])
        self.assertEqual(
            behavior.selection_risk(np.tile(np.arange(20)[:, None], (1, 8)))["value"], 0
        )
        self.assertEqual(
            behavior.selection_risk(
                np.arange(20)[:, None] * np.array([1, 2, 4, 8, 16, 32, 64, -127])
            )["value"],
            1,
        )


def synthetic_board():
    scope = {
        "source": "ticker",
        "symbols": list("ABCDEFGHIJ"),
        "start": bar(0).day,
        "split": bar(70).day,
        "end": bar(139).day,
        "rolling": False,
        "reference": False,
        "version": 1,
    }
    records = {}
    for j, s in enumerate(scope["symbols"]):
        prices = ",".join(FIELDS) + "\n"
        for i in range(140):
            x = 100 + round(8 * math.sin(i / 8 + j), 2)
            prices += f"{s},{bar(i).day},{x},{x + 1},{x - 1},{x},1000,1,0,\n"
        records[s] = {
            "prices": prices,
            "benchmark": None,
            "meta": {
                "symbol": s,
                "synthetic": True,
                "provider": "fixture",
                "currency": "USD",
                "prices_sha256": offline_v3.inputs.sha(prices.encode()),
                "reference_sha256": None,
            },
        }
    return json.dumps({"scope": scope, "records": records}).encode()


@unittest.skipUnless(sys.platform == "linux", "Linux process runner")
class Offline(unittest.TestCase):
    def test_resume_frozen_and_integrity(self):
        import sqlite3
        import subprocess
        import tempfile
        from contextlib import closing

        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("optional numpy")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "board"
            path = Path(tmp) / "snapshot"
            raw = synthetic_board()
            path.write_bytes(raw)
            cmd = [
                sys.executable,
                "-m",
                "tools.web.offline_v3",
                str(root),
                "--workers",
                "2",
                "--snapshot",
                str(path),
                "--sha256",
                offline_v3.inputs.sha(raw),
                "--uid",
                "native:w75",
                "--uid",
                "native:w50",
                "--uid",
                "native:w90",
                "--all-pairs",
                "--cpu-limit",
                "1",
            ]

            def call(*extra, ok=True):
                p = subprocess.run(
                    cmd + list(extra), capture_output=True, text=True, timeout=90, check=False
                )
                self.assertEqual(p.returncode == 0, ok, p.stderr[-700:])
                return json.loads((root / "board.json").read_text())

            import time
            import gzip
            import csv

            def progress():
                return json.loads((root / "progress.json").read_text())

            with subprocess.Popen(
                cmd + ["--reserve-mib", "999999999"], stdout=subprocess.PIPE, stderr=subprocess.PIPE
            ) as process:
                try:
                    for _ in range(400):
                        if (root / "progress.json").exists() and progress()[
                            "state"
                        ] == "memory_wait":
                            break
                        if process.poll() is not None:
                            self.fail(process.stderr.read())
                        time.sleep(0.1)
                    self.assertEqual(progress()["active"], [])
                    self.assertEqual(progress()["state"], "memory_wait")
                finally:
                    (root / "STOP").touch()
                    process.wait(timeout=30)
            self.assertEqual(progress()["state"], "paused")
            self.assertEqual(progress()["completed"], 0)
            self.assertFalse((root / "board.json").exists())
            (root / "STOP").unlink()
            (root / "runner.log").touch()
            first = call("--limit", "1")
            self.assertEqual(progress()["state"], "paused")
            self.assertEqual(len(progress()["affinity"]), 1)
            self.assertEqual(first["complete"], 1)
            self.assertNotIn("behavior", first)
            with closing(sqlite3.connect(root / "board.db")) as db:
                query = "SELECT body FROM results WHERE uid='native:w75'"
                saved = db.execute(query).fetchone()[0]
                board = call()
                self.assertEqual(board["behavior"]["possible"], 3)
                self.assertEqual(board["behavior"]["comparable"], 3)
                self.assertEqual(board["complete"], 3)
                self.assertEqual(progress()["completed"], 3)
                self.assertEqual(progress()["state"], "complete")
                with gzip.open(root / "all-pairs.csv.gz", "rt", encoding="utf-8-sig") as f:
                    rows = list(csv.DictReader(f))
                    self.assertEqual(len(rows), 3)
                    self.assertTrue(all(r["multi_12"] for r in rows))
                self.assertEqual(db.execute("SELECT count(*) FROM traces").fetchone()[0], 30)
                self.assertEqual(db.execute(query).fetchone()[0], saved)
                self.assertNotIn("equity", json.dumps(board))
                self.assertNotIn("Symbol,Date", json.dumps(board))
                call("--capital", "50000", ok=False)
                path.write_bytes(raw + b" ")
                call(ok=False)
                self.assertEqual(db.execute(query).fetchone()[0], saved)


class OfflineArtifacts(unittest.TestCase):
    def test_export_semantics(self):
        import csv, gzip, tempfile

        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("optional numpy")
        from pair_export import Writer

        dates = {s: [f"{i:03}" for i in range(100)] for s in range(10)}
        data = {
            uid: dict(eligible=uid != "N", basis="other" if uid == "X" else "same", title=" =1")
            for uid in "ABCEMNX"
        }

        def read(uid, s):
            if uid == "E" and s == 1:
                return None
            return dict(
                dates=dates[s],
                equity=[100 + math.sin(i) for i in range(100)],
                fills=[] if uid == "C" else [[1, 1]],
                metrics=[0.2] * 4,
                multi=None if uid == "M" else [0 if uid == "A" else 0.05] * 12,
            )

        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            result = behavior.compare(list(dates), data, read, dates, writer=Writer(root, data))
            self.assertEqual(result, behavior.compare(list(dates), data, read, dates))
            with gzip.open(root / "all-pairs.csv.gz", "rt", encoding="utf-8-sig") as f:
                pairs = {(r["uid"], r["other_uid"]): r for r in csv.DictReader(f)}
            self.assertEqual(len(pairs), 21)
            first = pairs["A", "B"]
            self.assertTrue(first["title"].startswith("'"))
            self.assertEqual(first["candidate_v3"], "1")
            self.assertEqual(first["passes_with_multi_12"], "0")
            self.assertAlmostEqual(float(first["multi_12"]), 1 / (1 + 2.8 / 6))
            self.assertEqual(pairs["A", "M"]["multi_12"], "")
            for uid in "CENX":
                self.assertTrue(pairs["A", uid]["reason"])
            self.assertEqual(result["groups"], [["A", "B", "M"]])
            with (root / "strategy-nearest-neighbor.csv").open(encoding="utf-8-sig") as f:
                neighbors = {r["uid"]: r["other_uid"] for r in csv.DictReader(f)}
            self.assertEqual(neighbors["A"], "B")
            self.assertFalse(neighbors["X"])

    def test_ready(self):
        import tempfile
        import freeze_market as fm

        try:
            import pandas_market_calendars  # noqa: F401
        except ImportError:
            self.skipTest("optional calendar")
        start, end = "2024-06-03", "2025-06-02"
        days = sorted(fm.exchange_days("NYSE", start, end))
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "market").mkdir()

            def write(sym, name, labels):
                data = (
                    ",".join(FIELDS)
                    + "\n"
                    + "".join(f"{sym},{d},100,101,99,100,1000,1,0,\n" for d in labels)
                ).encode()
                (root / "market" / name).write_bytes(data)
                return fm.inputs.sha(data)

            rows = {
                s: dict(
                    provider="fixture",
                    currency="USD",
                    benchmark_provider="index-fixture",
                    prices_sha256=write(s, s + ".csv", days),
                    reference_sha256=write("SPX", s + "-benchmark.csv", days),
                )
                for s in fm.STOCKS
            }

            def run():
                (root / "market-ready.json").write_text(
                    json.dumps(dict(records=rows, start=start, end=end, split=fm.SPLIT))
                )
                return fm.convert(root, start, end, "fixture", "index-fixture")

            self.assertEqual(json.loads(run())["scope"]["symbols"], fm.STOCKS)
            s = fm.STOCKS[0]
            for key, value in (
                ("currency", "EUR"),
                ("provider", "wrong"),
                ("prices_sha256", "bad"),
                ("reference_sha256", "bad"),
            ):
                old = rows[s][key]
                rows[s][key] = value
                with self.assertRaises(ValueError):
                    run()
                rows[s][key] = old
            rows[s]["reference_sha256"] = write("QQQ", s + "-benchmark.csv", days)
            with self.assertRaises(ValueError):
                run()
            rows[s]["reference_sha256"] = write("SPX", s + "-benchmark.csv", days[:24] + days[25:])
            with self.assertRaises(ValueError):
                run()
