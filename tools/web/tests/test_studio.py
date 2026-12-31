"""Offline checks for the Backtrader editor and its isolated worker."""

import json
import os
import sys
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from stocklab import technical, technical_params
from stocklab.market import Bar

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
import studio

BARS = """Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate
AB,2024-03-01,20,21,19,20,12,1,0,
AB,2024-03-04,11,13,10,12,10,2,0,
AB,2024-03-05,13,15,12,14,16,1,1,2024-03-06
AB,2024-03-06,12,13,10,11,20,1,0,
"""
STRATEGY = """import backtrader as bt
class Buy(bt.Strategy):
    params = dict(day=1, enabled=True)
    def next(self):
        if len(self) == self.p.day and self.p.enabled:
            self.buy()
"""


def run_csv(code=STRATEGY, **options):
    return studio.handle(
        dict(action="run", code=code, source="csv", prices=BARS, cash=100, years=0, **options)
    )


class EditorTests(unittest.TestCase):
    def test_price_only_and_interval_splits(self):
        payload = {"source": "csv", "prices": BARS}
        symbol, rows, extra = studio.history(payload)
        self.assertEqual(symbol, "AB")
        self.assertEqual(rows[0], ["2024-03-01", 10, 10.5, 9.5, 10, 24])
        self.assertEqual(rows[2][4], 14)
        self.assertTrue(any("现金分红" in s for s in extra["notes"]))
        with self.assertRaises(studio.StudioError):
            studio.history(dict(payload, start="2024-03-04", end="2024-03-04"))
        with self.assertRaises(studio.StudioError):
            studio.history(dict(payload, prices="unknown"))
        with self.assertRaises(studio.StudioError):
            run_csv(fee=-1)

    def test_no_unsandboxed_fallback(self):
        with (
            patch.object(studio, "available", return_value=False),
            self.assertRaisesRegex(studio.StudioError, "Bubblewrap"),
        ):
            run_csv()

    def test_post_requires_same_origin_and_editor_header(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
            thread = Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                origin = "http://127.0.0.1:" + str(httpd.server_port)
                for host, header, status in [
                    (origin, "", 403),
                    ("https://example.org", "1", 403),
                    (origin, "1", 200),
                ]:
                    with patch.object(studio, "handle", return_value={"classes": []}) as action:
                        conn = HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
                        headers = {
                            "Origin": host,
                            "X-StockLab-Studio": header,
                            "Content-Type": "application/json",
                        }
                        conn.request(
                            "POST", "/api/studio", json.dumps({"action": "inspect"}), headers
                        )
                        response = conn.getresponse()
                        response.read()
                        conn.close()
                        self.assertEqual(response.status, status)
                        self.assertEqual(action.called, status == 200)
            finally:
                httpd.shutdown()
                thread.join()


@unittest.skipUnless(studio.available(), "requires Linux with Bubblewrap and the studio extra")
class WorkerTests(unittest.TestCase):
    def test_signal_aliases_parameters_and_next_open(self):
        code = """import backtrader as bt, unused_launcher
from backtrader import Strategy as Base, Indicator as Metric
from stocklab.btkit import LabSignal

class Sample(Metric):
    lines = ('value',)

class Direction(Base):
    params = dict(fast=2, slow=3)
    def __init__(self):
        self.state = LabSignal(self.data, rule='cross', fast=self.p.fast, slow=self.p.slow)
    def next(self):
        if self.state[0] > 0 and not self.position:
            self.buy()
"""
        info = studio.handle({"action": "inspect", "code": code})
        self.assertEqual(info["indicators"], ["Sample"])
        self.assertEqual(info["skipped"], ["unused_launcher"])
        self.assertEqual(info["classes"], [{"name": "Direction", "params": {"fast": 2, "slow": 3}}])
        self.assertEqual(run_csv(code, fee=0)["fills"], [[3, 1, 12, 0, "Market"]])
        with self.assertRaisesRegex(studio.StudioError, "短期均线须小于"):
            run_csv(code, params={"fast": 4})

    def test_all_workbench_directions_and_warmup_match_on_identical_prices(self):
        request = {"source": "demo", "years": 1}
        _, rows, _ = studio.history(request)
        bars = [Bar(*row, 1, 0, "", False, row[4], 0) for row in rows]
        names = list(technical_params.SCHEMA)
        self.assertEqual(set(names), set(server.intraday.PERIOD_NAMES))
        expected = {
            rule: technical.signals(bars, rule, technical_params.resolve(rule, {}))
            for rule in names
        }
        code = f"""from stocklab.btkit import LabSignal
expected = {expected!r}
class CheckDaily(bt.Strategy):
    def __init__(self):
        self.series = {{name: LabSignal(self.data, rule=name) for name in expected}}
    def next(self):
        for name, line in self.series.items():
            if line[0] != expected[name][len(self)-1]:
                raise ValueError(name + ' mismatch on bar ' + str(len(self)))
"""
        result = studio.handle({**request, "action": "run", "code": code})
        self.assertEqual(len(result["equity"]), len(rows))

    def test_inspect_does_not_execute_and_finds_multiple_entries(self):
        code = (
            STRATEGY
            + """
import project_only
class Another(Buy):
    raise ValueError('must not execute during inspection')
    params = (('period', 12), ('levels', [10,20]))
class MyIndicator(bt.Indicator):
    pass
"""
        )
        info = studio.handle({"action": "inspect", "code": code})
        self.assertEqual([c["name"] for c in info["classes"]], ["Buy", "Another"])
        self.assertEqual(
            info["classes"][1]["params"],
            {"day": 1, "enabled": True, "period": 12, "levels": [10, 20]},
        )
        self.assertEqual(info["indicators"], ["MyIndicator"])
        self.assertEqual(info["skipped"], ["project_only"])
        with self.assertRaisesRegex(studio.StudioError, "第 1 行"):
            studio.handle({"action": "inspect", "code": "class Bad(bt.Strategy)"})

    def test_fills_start_next_open_and_include_fees(self):
        result = run_csv(stake=2, fee=1, params={"day": 2})
        self.assertEqual(result["fills"], [[2, 2, 13, 0.26, "Market"]])
        self.assertEqual(result["equity"], [100, 100, 101.74, 95.74])
        self.assertAlmostEqual(result["baseline"][1], 108.01)
        self.assertEqual(result["rejected"], 0)
        self.assertEqual(result["shortBars"], 0)
        with self.assertRaisesRegex(studio.StudioError, "类型"):
            run_csv(params={"day": True})

    def test_import_saved_indicator_and_library(self):
        code = """from stocklab.custom import Up
from stocklab.btkit import RiskExit, target
class Own(bt.Strategy):
    def __init__(self):
        self.up = Up(self.data)
        self.exit = RiskExit(loss=0, profit=0.05)
    def next(self):
        if self.exit.triggered(self):
            self.close()
        elif self.up[0] and not self.position:
            target(self, 0.5)
"""
        module = """class Up(bt.Indicator):
    lines = ('signal',)
    def __init__(self):
        self.lines.signal = self.data.close > self.data.close(-1)
"""
        result = run_csv(code, modules={"Up": module}, fee=0)
        self.assertEqual(result["fills"], [[2, 4, 13, 0, "Market"], [3, -4, 12, 0, "Market"]])
        with self.assertRaisesRegex(studio.StudioError, "缺少 Up"):
            run_csv(code)

    def test_job_does_not_inherit_host_environment(self):
        code = """class Check(bt.Strategy):
    def next(self):
        import os
        if os.getenv('STOCKLAB_TEST_MARKER') or os.getenv('APCA_API_KEY_ID'):
            raise ValueError('unexpected environment')
        if len(self)==1:
            self.buy(size=9999)
"""
        with patch.dict(os.environ, STOCKLAB_TEST_MARKER="yes"):
            result = run_csv(code)
        self.assertEqual(result["rejected"], 1)
        self.assertFalse(result["fills"])

    def test_worker_denies_network_and_host_paths(self):
        code = """class Probe(bt.Strategy):
    def next(self):
        import os, socket
        for path in ('/workspace', '/proc/self/environ', '/etc/passwd', '/home/agent'):
            if os.path.exists(path):
                raise ValueError('host path visible')
        try:
            sock = socket.socket()
        except PermissionError:
            pass
        else:
            sock.close()
            raise ValueError('network syscall permitted')
        if len(self) == 1:
            self.buy()
"""
        self.assertEqual(len(run_csv(code)["fills"]), 1)

    def test_initialization_has_no_price(self):
        with self.assertRaisesRegex(studio.StudioError, "第 3 行.*next"):
            run_csv(
                "class Early(bt.Strategy):\n    def __init__(self):\n        self.x=self.data.close[0]\n"
            )


@unittest.skipUnless(studio.local_available(), "requires isolated Backtrader")
class ReversalTests(unittest.TestCase):
    def replay(self, opening, buy):
        rows = BARS.splitlines()
        bars = [rows[0]]
        for i, price in enumerate((100, 100, opening, 125)):
            bars.append(f"AB,2024-03-0{i + 4},{price},{price},{price},{price},20,1,0,")
        code = f"""import backtrader as bt
class Flip(bt.Strategy):
    def next(self):
        if len(self)==1: self.sell(size=5)
        if len(self)==2: self.buy(size={buy})
"""
        return studio.handle(
            {
                "action": "run",
                "code": code,
                "entry": "Flip",
                "cash": 1000,
                "fee": 0.05,
                "years": 0,
                "source": "csv",
                "prices": "\n".join(bars),
            }
        )

    def test_only_cover_executes_before_margin(self):
        for opening in (120, 400):
            with self.subTest(opening=opening):
                r = self.replay(opening, 14)
                net = 1499.75 - 5 * opening * 1.0005
                self.assertEqual(
                    r["fills"],
                    [[1, -5, 100, 0.25, "Market"], [2, 5, opening, 5 * opening * 0.0005, "Market"]],
                )
                self.assertEqual(r["equity"], [1000, 999.75, round(net, 6), round(net, 6)])
                self.assertEqual((r["rejected"], r["cancelled"], r["shortBars"]), (1, 0, 1))

    def test_completed_reversal_and_rejection_before_execution(self):
        done = self.replay(100, 14)
        self.assertEqual(done["fills"], [[1, -5, 100, 0.25, "Market"], [2, 14, 100, 0.7, "Market"]])
        self.assertEqual(done["rejected"], 0)
        self.assertEqual(done["equity"][-1], 1224.05)
        refused = self.replay(120, 15)
        self.assertEqual(refused["fills"], [[1, -5, 100, 0.25, "Market"]])
        self.assertEqual((refused["rejected"], refused["shortBars"]), (1, 3))
        self.assertEqual(refused["equity"][-1], 874.75)

    def test_studio_metrics_count_cover_in_both_versions(self):
        import evaluation

        plan = {"source": "demo", "capital": 100000, "stake": 1}
        bars, _, prices, _ = evaluation.load_data(plan, "DEMO", False)
        code = """import backtrader as bt
class Flip(bt.Strategy):
    def next(self):
        if len(self)==1: self.sell(size=1000)
        if len(self)==2: self.buy(size=2920)
"""
        strategy = {"entry": "Flip", "modules": {}, "params": {}, "code": code}
        for version in (False, True):
            metrics, _ = evaluation.studio_case(
                strategy, {**plan, "v2": version}, prices, bars, "base"
            )
            self.assertEqual(
                (metrics["fills"], metrics["rejected"], metrics["short_bars"]), (2, 1, 1)
            )
            end = 100000 + 1000 * (50.60 - 51.67) - 1000 * (50.60 + 51.67) * 0.0005
            avg = (
                100000 + (100000 + 1000 * (50.60 - 51.365) - 25.30) + (len(bars) - 2) * end
            ) / len(bars)
            self.assertAlmostEqual(metrics["turnover"], 1000 * (50.60 + 51.67) / avg)
            self.assertAlmostEqual(metrics["ret"], end / 100000 - 1)
