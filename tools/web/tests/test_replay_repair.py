"""Only the confined worker executes strategy source, including the pinned reference."""

import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import studio
import evaluation
import offline_v3

BASE = json.loads((HERE.parent / "static/opensource-strategies.json").read_text(encoding="utf8"))
ROWS = {r["id"]: r for r in BASE["entries"]}
TD = ROWS["14aa38bc408e701c"]


def tape(n, kind="cycle"):
    out = []
    for i in range(n):
        x = 100 + 8 * math.sin(i / 7) + 4 * math.sin(i / 3)
        if kind == "trend":
            x = 50 + abs(i % 80 - 40)
        if kind == "ninth":
            x = 120 - i % 20
        if kind == "crash":
            x = 110 - i % 31 if i % 70 < 45 else 51 + i % 25
        if kind == "gaps":
            x = 90 + (i % 40 if i % 40 < 20 else 40 - i % 40) * 0.8 + (-1) ** i * 2
        if kind == "ties":
            x = 75 + int(i / 6) % 13
        o = x + (i % 7 - 3) * 0.3
        out.append(
            [
                (dt.date(2018, 1, 1) + dt.timedelta(i)).isoformat(),
                o,
                max(o, x) + i % 3,
                min(o, x) - i % 4,
                x,
                1000,
            ]
        )
    if kind == "ninth":
        # Eighth low equals seventh (not below either); ninth alone breaks.
        for i in range(11, n, 20):
            out[i - 2][3] = out[i - 1][3] = out[i][3] = out[i][4] - 1
            out[i + 1][3] = out[i][3] - 2
    return out


def replay(r, rows, fee=0.0005):
    return studio.local_sandbox(
        dict(
            action="run",
            code=r["code"],
            entry=r["entry"],
            modules={},
            params=r["params"],
            symbol="SIM",
            rows=rows,
            cash=100000,
            fee=fee,
            stake=1,
        )
    )


@unittest.skipUnless(studio.local_available(), "requires isolated Linux worker")
class Replays(unittest.TestCase):
    def test_td_step_and_orders(self):
        old = "".join(json.loads((HERE / "fixtures/td-232b137.txt").read_text(encoding="utf8")))
        self.assertEqual(
            hashlib.sha256(old.encode()).hexdigest(),
            "3163acb5b635747400c9a2bfaa192d2154c12295e408a115b015d91a86420245",
        )
        marker = "        if self.position and (exit_"
        new = TD["code"]
        self.assertEqual(old[old.index(marker) :], new[new.index(marker) :])
        # Run both decisions together on every actionable bar, then use the
        # unmodified order tail. Reconstruct cash/position from reference fills.
        check = old[: old.index("class FT_TD")] + new[new.index("class FT_TD") :]
        check = check.replace(
            "        self._buy = self._sell = 0",
            "        self._buy = self._sell = 0\n        self._bars = []\n        self._logic = _SourceSignals({})",
        )
        calc = old[old.index("        self._bars.append") : old.index(marker)]
        check = (
            check[: check.index("        if len(self)<30")]
            + "        pair = enter, exit_\n"
            + calc
            + "        assert pair == (enter, exit_)\n"
            + new[new.index(marker) :]
        )
        for kind in ("cycle", "trend", "gaps", "crash", "ties", "ninth"):
            with self.subTest(kind=kind):
                rows = tape(165, kind)[5:]
                fee = 0.001 if kind in ("gaps", "crash") else 0.0005
                reference = replay(dict(TD, code=old), rows, fee)
                cash, pos = 100000, 0
                book = []
                for i in range(len(rows)):
                    for day, q, p, c, _ in reference["fills"]:
                        if day == i:
                            cash -= q * p + c
                            pos += q
                    book.append((pos, cash))
                test = check.replace(
                    "        pair = enter, exit_",
                    f"        size, cash = {book!r}[len(self)-1]\n        assert self.position.size == size and abs(self.broker.getcash()-cash) < .001\n        pair = enter, exit_",
                )
                self.assertEqual(reference, replay(dict(TD, code=test), rows, fee))
                self.assertEqual(reference, replay(TD, rows, fee))
                prefix = replay(TD, rows[:103], fee)
                self.assertTrue(
                    evaluation.prefix_equal(
                        reference["equity"],
                        reference["fills"],
                        prefix["equity"],
                        prefix["fills"],
                        103,
                    )
                )

    def test_long_signals_after_execution(self):
        # Post-run oracle only. Nothing from the vector reference drives the broker.
        old = "".join(json.loads((HERE / "fixtures/td-232b137.txt").read_text(encoding="utf8")))
        new = TD["code"]
        check = old[: old.index("class FT_TD")] + new[new.index("class FT_TD") :]
        check = check.replace(
            "        self._order = None\n",
            "        self._history, self._seen = [], []\n        self._order = None\n",
            1,
        )
        check = check.replace(
            "        enter, exit_ = self.signals()",
            """        enter, exit_ = self.signals()
        self._seen.append((enter, exit_))
        self._history.append((self.data.datetime.date(0), self.data.open[0], self.data.high[0], self.data.low[0], self.data.close[0], self.data.volume[0]))""",
        )
        check += """
    def stop(self):
        frame = pd.DataFrame(self._history,columns=['date','open','high','low','close','volume'])
        frame['date'] = pd.to_datetime(frame['date'])
        source = _SourceSignals({})
        frame = source.populate_indicators(frame,{})
        frame = source.populate_entry_trend(frame,{})
        frame = source.populate_exit_trend(frame,{})
        assert list(zip(frame['enter_long'],frame['exit_long'])) == self._seen
"""
        rows = tape(1505)
        result = replay(TD, rows)
        self.assertEqual(result, replay(dict(TD, code=check), rows))
        self.assertEqual(len(result["fills"]), 98)
        prefix = replay(TD, rows[:1003])
        self.assertTrue(
            evaluation.prefix_equal(
                result["equity"], result["fills"], prefix["equity"], prefix["fills"], 1003
            )
        )

    def test_repeat_baselines(self):
        for key in ("65994c8ec9858be3", "f1ffbb68272528fb"):
            r = ROWS[key]
            rows = tape(150)
            ref = replay(r, rows)
            self.assertTrue(ref["fills"])
            self.assertEqual(ref, replay(r, rows))
            for n in (75, 103):
                prefix = replay(r, rows[:n])
                self.assertTrue(
                    evaluation.prefix_equal(
                        ref["equity"], ref["fills"], prefix["equity"], prefix["fills"], n
                    )
                )


class ReplayControls(unittest.TestCase):
    def test_routing(self):
        q = ["light", "heavy2", "heavy1"]
        heavy = {"heavy1", "heavy2"}
        self.assertEqual(offline_v3.next_slot(q, [], heavy, 1), "heavy1")
        self.assertEqual(offline_v3.next_slot(q, ["heavy1"], heavy, 1), "light")
        self.assertIsNone(offline_v3.next_slot(q, ["heavy1"], heavy, 1))
        self.assertEqual(offline_v3.next_slot(q, [], heavy, 1), "heavy2")
        self.assertEqual(
            offline_v3.failure_counts(
                [
                    dict(status="error", error=e)
                    for e in (
                        "运行超时。请检查循环",
                        "隔离进程未正常结束，请检查运行环境",
                        "代码错误",
                    )
                ]
            ),
            dict(wall_timeout=1, abnormal_exit_unknown=1, other_error=1),
        )

    def test_pinned(self):
        import tempfile

        path = HERE.parents[2] / "docs/replay-v3-14.json"
        doc = json.loads(path.read_text())
        catalog = offline_v3.hub.originals()[0]

        def select(target):
            return offline_v3.pinned_selection(
                target, catalog, doc["snapshot"], 100000, 1, offline_v3.scoring.VERSION
            )

        entries = select(path)
        self.assertEqual(len(entries), 14)
        self.assertEqual(sum(catalog[u]["tags"][0].startswith("Freqtrade") for u in entries), 12)
        for key in ("65994c8ec9858be3", "f1ffbb68272528fb"):
            self.assertIn("oss:" + key, entries)
            self.assertIn(ROWS[key]["baselineSeedPrefix"], ROWS[key]["code"])
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "manifest"
            for key, value in (
                ("snapshot", "old"),
                ("capital", 1),
                ("version", "2"),
                ("count", 13),
                ("records", [doc["records"][0]] * 14),
                ("records", [dict(r, hash="changed") for r in doc["records"]]),
            ):
                target.write_text(json.dumps({**doc, key: value}))
                with self.assertRaises(ValueError):
                    select(target)
