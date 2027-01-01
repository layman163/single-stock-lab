"""Integration exercises using a temporary deployment folder and loopback adapter."""

import json
import sys
import tempfile
import time
import unittest
from contextlib import closing
from datetime import date, timedelta
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluation
import evaluation_v2 as v2
import hub_adapter
import strategy_hub as hub

CFG = {
    "source": "demo",
    "start": "2021-01-04",
    "split": "2023-01-01",
    "end": "2024-12-31",
    "rolling": False,
}
CODE = "import backtrader as bt\nclass Buy(bt.Strategy):\n    def next(self):\n        if not self.position:\n            self.buy()"
LEGACY = {
    "action": "save",
    "confirmed": True,
    "legacy": "example",
    "code": CODE,
    "title": "Demo",
    "entry": "Buy",
}


class Statistics(unittest.TestCase):
    def test_calendar_drawdown_and_lagged_regime(self):
        d = [(date(2023, 1, 1) + timedelta(days=i)).isoformat() for i in range(23)]
        curve = [100, 80, 90] + [110] * 20
        m = evaluation.curve_metrics(curve, 100, 2, 1)
        v2.enrich(m, curve, [100] * 21 + [80, 81], d, 100)
        self.assertEqual(m["recovery_sessions"], 2)
        self.assertEqual(m["max_underwater"], 2)
        self.assertAlmostEqual(m["annual"], 1.1 ** (365.2425 / 22) - 1)
        self.assertAlmostEqual(m["calmar"], m["annual"] / 0.2)
        self.assertEqual(m["regimes"]["flat"]["sessions"], 1)
        self.assertEqual(m["regimes"]["down"]["sessions"], 1)
        self.assertNotIn("annual", evaluation.curve_metrics(curve, 100, 2, 1))
        m = {"downside": None}
        v2.enrich(m, [100] * 23, [100] * 23, d, 100)
        self.assertIsNone(m["calmar"])
        self.assertIsNone(m["sortino"])
        with self.assertRaises(ValueError):
            v2.weights({**v2.WEIGHTS, "risk": 10})


class Deploy(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name

        def auth(headers):
            return {"session=a": "a", "session=b": "b"}.get(headers.get("Cookie"))

        self.http = hub_adapter.upstream(self.root, "https://lab.example", auth)
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
        Thread(target=self.http.serve_forever, daemon=True).start()

    def post(self, payload, user="a", origin="https://lab.example", path="/api/hub", expected=200):
        with closing(HTTPConnection("127.0.0.1", self.http.server_port, timeout=20)) as c:
            c.request(
                "POST",
                path,
                json.dumps(payload),
                {
                    "Origin": origin,
                    "Host": "lab.example",
                    "Cookie": "session=" + user,
                    "Content-Type": "application/json",
                    "X-StockLab-Hub": "2",
                },
            )
            res = c.getresponse()
            data = json.loads(res.read())
            self.assertEqual(res.status, expected, data.get("error"))
            return data

    def test_isolation_conflict_and_revision(self):
        self.post({**LEGACY, "subject": "a"}, user="none", expected=401)
        self.post(LEGACY, origin="https://wrong.example", expected=403)
        self.post(LEGACY, path="/api/studio", expected=403)
        self.post({**LEGACY, "confirmed": False}, expected=400)
        first = self.post(LEGACY)
        uid = first["uid"]
        self.assertNotIn("code", first)
        self.post(LEGACY, expected=400)
        self.post({"action": "get", "uid": uid}, user="b", expected=400)
        self.assertEqual(self.post({"action": "library"}, user="b")["rows"], [])
        edit = {
            "action": "save",
            "from": uid,
            "base": first["hash"],
            "title": "revision",
            "tags": ["test"],
        }
        new = self.post(edit)
        self.post(edit, expected=400)
        self.assertEqual(new["revision"], 2)
        self.assertEqual(new["codeHash"], first["codeHash"])
        self.assertNotEqual(new["hash"], first["hash"])
        self.assertEqual(
            self.post({"action": "get", "uid": uid, "revision": 1})["row"]["code"], CODE
        )
        self.assertNotIn(uid, json.dumps(self.post({"action": "public"}, user="none")))

    def test_201_frozen_ids_without_execution_or_code_upload(self):
        rows = list(hub.originals()[0].values())[:201]
        selection = [{"uid": r["uid"], "hash": r["hash"]} for r in rows]
        with (
            closing(hub.open_db(self.root, "a")) as db,
            patch.object(hub, "local_worker", return_value=True),
        ):
            job = hub.prepare(db, {**CFG, "selection": selection})
            self.assertEqual(
                db.execute("SELECT count(*) FROM tasks WHERE job=?", (job,)).fetchone()[0], 201
            )
            with self.assertRaises(ValueError):
                hub.prepare(db, {**CFG, "selection": selection * 6})
            with self.assertRaises(ValueError):
                hub.prepare(db, {**CFG, "selection": selection[:1] * 2})

    def test_selection_limit_and_atomic_overflow(self):
        limit = self.post({"action": "public"})["selectionLimit"]
        self.assertEqual(limit, 1280)
        selection = []
        with (
            closing(hub.open_db(self.root, "a")) as db,
            patch.object(hub, "local_worker", return_value=True),
        ):
            for r in hub.originals()[0].values():
                selection.append({"uid": r["uid"], "hash": r["hash"]})
            while len(selection) <= limit:
                row = hub.save(db, {**LEGACY, "legacy": str(len(selection))})
                selection.append({"uid": row["uid"], "hash": row["hash"]})
            req = {**CFG, "action": "start", "selection": selection[: limit + 1]}
            self.assertLess(len(json.dumps(req).encode()), 512 * 1024)
            error = self.post(req, expected=400)["error"]
            self.assertIn(str(limit + 1), error)
            self.assertIn(str(limit), error)
            self.assertEqual(db.execute("SELECT count(*) FROM jobs").fetchone()[0], 0)
            job = hub.prepare(db, {**req, "selection": selection[:limit]})
            actual = db.execute("SELECT uid,hash FROM tasks WHERE job=? ORDER BY seq", (job,))
            self.assertEqual([dict(row) for row in actual], selection[:limit])

    def test_native_versioned_batch(self):
        n = hub.originals()[0]["native:w75"]
        fork = self.post(
            {
                "action": "save",
                "from": n["uid"],
                "title": "custom",
                "base": n["hash"],
                "params": {"weight": 67},
            }
        )
        self.assertNotEqual(n["uid"], fork["uid"])
        self.assertEqual(n["params"]["weight"], 75)
        result = self.run_one(fork)
        self.assertEqual(result["schema"], 2)
        self.assertEqual(result["plan"]["strategies"][0]["hash"], fork["hash"])
        self.assertEqual(result["plan"]["strategies"][0]["params"]["weight"], 67)
        self.assertTrue(result["summaries"][0]["eligible"])

    def run_one(self, row):
        job = self.post(
            {
                **CFG,
                "action": "start",
                "selection": [row],
                "weights": {k: 100 if k == "annual" else 0 for k in v2.WEIGHTS},
            }
        )
        self.post({"action": "status", **job}, user="b", expected=400)
        for _ in range(600):
            state = self.post({"action": "status", **job})
            if state["state"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual(state["state"], "complete")
        result = self.post({"action": "detail", **job, "uid": row["uid"]})
        s = result["summaries"][0]
        self.assertEqual(s["score"], round(s["dimensions"]["annual"], 2))
        self.assertNotIn("code", result["plan"]["strategies"][0])
        return result

    @unittest.skipUnless(hub.local_worker(), "isolated Studio required")
    def test_private_studio(self):
        result = self.run_one(self.post(LEGACY))
        self.assertEqual(result["summaries"][0]["prefix_failures"], 0)
        self.assertIsNone(result["methodology"]["slippage"])
        self.assertEqual(len(result["rows"]), 6)

    @unittest.skipUnless(hub.local_worker(), "isolated Studio required")
    def test_dependency_replay_after_private_revision_changes(self):
        src = "from stocklab.custom import Positive as entry_test\n" + CODE.replace(
            "if not self.position:", "if not self.position and entry_test(self.data.close[0]):"
        )
        lib = "def Positive(price):\n    return price>0"
        req = {
            **LEGACY,
            "code": src,
            "modules": {"Positive": lib},
            "moduleVersions": {"Positive": 7},
        }
        self.assertEqual(self.post({"action": "imports", "code": src})["names"], ["Positive"])
        self.post({**req, "modules": {"Positive": lib, "Other": lib}}, expected=400)
        old = self.post(req)
        self.assertEqual(old["legacyDependencies"], "unknown")
        self.assertEqual(
            old["dependencies"], {"Positive": {"sha256": hub.digest(lib), "version": 7}}
        )
        with closing(hub.open_db(self.root, "a")) as db:
            job = hub.prepare(db, {**CFG, "selection": [old]})
        new = self.post(
            {
                "action": "save",
                "from": old["uid"],
                "base": old["hash"],
                "title": "Demo",
                "modules": {"Positive": "def Positive(price):\n    return False"},
                "moduleVersions": {"Positive": 8},
            }
        )
        self.assertNotEqual(old["hash"], new["hash"])
        self.assertEqual(new["codeHash"], old["codeHash"])
        for row, n in [(new, 0), (old, 1)]:
            r = self.post(
                {
                    "action": "studio",
                    "uid": row["uid"],
                    "revision": row["revision"],
                    "hash": row["hash"],
                }
            )
            self.assertEqual(r["fills"], n)
            self.assertEqual(r["dependencies"], row["dependencies"])
        self.post({"action": "resume", "id": job})
        for _ in range(600):
            state = self.post({"action": "status", "id": job})
            if state["state"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual(state["state"], "complete")
        detail = self.post({"action": "detail", "id": job, "uid": old["uid"]})
        self.assertEqual(detail["summaries"][0]["fills"], 1)
        frozen = detail["plan"]["strategies"][0]
        self.assertEqual(frozen["dependencies"], old["dependencies"])
        self.assertEqual(frozen["modules_sha256"], {"Positive": hub.digest(lib)})
        self.assertNotIn(lib, json.dumps(detail))
        self.assertEqual(frozen["hash"], old["hash"])

    def test_origin_requires_exact_content_and_entry(self):
        original = next(
            r
            for r in hub.originals()[0].values()
            if r["origin"] == "oss" and not r["modules"] and "stocklab" not in r["code"]
        )
        req = {
            **LEGACY,
            "sourceUrl": original["source"],
            "entry": original["entry"],
            "code": original["code"],
        }
        a = self.post(req)
        self.assertEqual(a["parent"], original["uid"])
        for k, v in [
            ("sourceUrl", "unknown"),
            ("code", original["code"] + "\n"),
            ("entry", "Unknown"),
        ]:
            b = self.post({**req, k: v, "fork": True})
            self.assertNotIn("parent", b)
            self.assertNotEqual(a["uid"], b["uid"])
            self.assertEqual(a["title"], b["title"])
