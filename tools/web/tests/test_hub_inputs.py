"""Authenticated HTTP integration and actual fresh-interpreter recovery, without network data."""

import json
import os
import subprocess
import sys
import time
import unittest
from contextlib import closing
from pathlib import Path
from threading import Thread
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluation
import hub_adapter
import hub_inputs
import marketdata
import strategy_hub as hub
import test_strategy_hub as cases


class InputTests(unittest.TestCase):
    post = cases.Deploy.post

    def setUp(self):
        cases.Deploy.setUp(self)
        folder = Path(self.root) / "fixtures"
        evaluation.generate(folder, extra=True)
        self.tapes = {p.stem: p.read_bytes().decode() for p in folder.glob("*.csv")}
        self.mode = "A"
        self.calls = []
        fake = patch.object(marketdata, "load", self.provider)
        fake.start()
        self.addCleanup(fake.stop)
        rows = hub.originals()[0]
        self.request = dict(
            cases.CFG,
            source="ticker",
            symbols=["AAPL", "MSFT"],
            action="start",
            selection=[
                {"uid": k, "hash": rows[k]["hash"]} for k in ("native:w75", "native:market")
            ],
        )

    def provider(self, req):
        self.calls.append((req["ticker"], req["rules"]))
        if self.mode == "fail" and req["ticker"] == "MSFT":
            raise marketdata.QuoteError("temporary failure")
        k = "DEMO2" if self.mode == "B" else "DEMO"
        prices = self.tapes[k].replace(k, req["ticker"])
        index = self.tapes["INDEX"].replace("INDEX", "SPX")
        if self.mode == "short":
            prices = "\n".join(prices.splitlines()[:120])
        if self.mode == "interior":
            prices = "\n".join(r for r in prices.splitlines() if ",2022-07-" not in r)
            index = "\n".join(r for r in index.splitlines() if ",2022-07-" not in r)
        if self.mode == "gap":
            index = "\n".join(index.splitlines()[:-1])
        if self.mode == "wrong":
            index = index.replace("SPX", "BAD")
        return (
            {"prices": prices, "benchmark": index},
            {
                "currency": "USD",
                "provider": self.mode,
                "benchmark_provider": "test index",
                "notes": [],
            },
            [],
        )

    def wait(self, job):
        for _ in range(600):
            state = self.post(dict(job, action="status"))
            if state["state"] != "running":
                return state
            time.sleep(0.05)
        self.fail("timeout")

    def partial(self):
        self.mode = "fail"
        job = self.post(self.request)
        status = self.wait(job)
        self.assertEqual(status["state"], "failed")
        self.assertEqual(status["summaries"], [])
        self.assertNotIn("prices", status["config"])
        with closing(hub.open_db(self.root, "a")) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM job_inputs").fetchone()[0], 0)
        self.mode = "A"
        compute = evaluation.compute

        def pause_second(plan, event, *args, **kwargs):
            if plan["strategies"][0]["id"] == "market":
                event.set()
            return compute(plan, event, *args, **kwargs)

        with patch.object(evaluation, "compute", pause_second):
            self.post(dict(job, action="resume"))
            status = self.wait(job)
        self.assertEqual(status["state"], "paused")
        self.assertEqual(len(status["summaries"]), 1)
        self.assertEqual(self.calls, [(s, ["market"]) for s in self.request["symbols"]] * 2)
        return job, status

    @unittest.skipUnless(os.name == "posix", "POSIX links")
    def test_owner_paths(self):
        directory = Path(self.root) / "strategy-hub"
        directory.symlink_to(Path(self.root) / "fixtures", target_is_directory=True)
        with self.assertRaises(ValueError):
            hub.open_db(self.root, "a")
        self.assertFalse((Path(self.root) / "fixtures" / hub.digest("a")).exists())

    def test_without_reference(self):
        self.request["selection"] = self.request["selection"][:1]
        job = self.post(self.request)
        data = self.wait(job)
        self.assertEqual(data["state"], "complete")
        self.assertEqual(data["config"]["reference"], {})
        self.assertEqual(self.calls, [("AAPL", []), ("MSFT", [])])
        self.assertNotIn("Symbol,Date", json.dumps(data))

    def test_restart(self):
        job, status = self.partial()
        first = self.post(dict(job, action="detail", uid="native:w75"))
        self.assertEqual(first["inputSha256"], status["config"]["inputSha256"])
        with closing(hub.open_db(self.root, "a")) as db:
            raw = db.execute("SELECT payload FROM job_inputs").fetchone()[0]
            self.assertEqual(hub_inputs.sha(raw), first["inputSha256"])
            self.assertEqual(
                json.loads(raw)["records"]["AAPL"]["prices"],
                self.tapes["DEMO"].replace("DEMO", "AAPL"),
            )
        subprocess.run([sys.executable, __file__, self.root, job["id"]], check=True, timeout=90)
        second = self.post(dict(job, action="detail", uid="native:market"))
        self.assertEqual(first["inputSha256"], second["inputSha256"])
        self.assertEqual(first["provenance"], second["provenance"])
        self.assertEqual(second["provenance"]["AAPL"]["reference_symbol"], "SPX")
        self.assertTrue(all(row["status"] == "ok" for row in second["rows"]))
        self.assertNotIn("Symbol,Date", json.dumps(second))
        self.post(dict(job, action="detail", uid="native:market"), user="b", expected=400)
        self.mode = "B"
        other = self.wait(self.post(self.request))
        self.assertEqual(other["state"], "complete")
        self.assertNotEqual(status["config"]["prices"], other["config"]["prices"])
        self.assertEqual(len(self.calls), 6)
        if os.name == "posix":
            path = next(Path(self.root).glob("strategy-hub/*/library.sqlite3"))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def test_corrupt_and_legacy(self):
        job, status = self.partial()
        with closing(hub.open_db(self.root, "a")) as db, db:
            db.execute("UPDATE job_inputs SET payload=?", (b"{}",))
        self.post(dict(job, action="resume"))
        after = self.wait(job)
        self.assertEqual(after["state"], "failed")
        self.assertEqual(after["summaries"], status["summaries"])
        self.assertEqual(len(self.calls), 4)
        cfg = status["config"]
        del cfg["inputVersion"]
        with closing(hub.open_db(self.root, "a")) as db, db:
            db.execute("UPDATE jobs SET config=?", (json.dumps(cfg),))
        self.post(dict(job, action="resume"), expected=400)
        self.assertTrue(self.post(dict(job, action="detail", uid="native:w75"))["rows"])

    def test_simultaneous_gap_reports_coverage_and_rechecks_on_retry(self):
        self.mode = "interior"
        job = self.post(self.request)
        result = self.wait(job)
        self.assertEqual(result["state"], "failed")
        self.assertNotIn("inputSha256", result["config"])
        self.assertIn("AAPL · 全区间", result["config"]["coverageIssue"])
        self.assertIn("样本不足", result["config"]["coverageIssue"])
        self.assertNotIn("Symbol,Date", json.dumps(result))
        self.mode = "A"
        self.post(dict(job, action="resume"))
        finished = self.wait(job)
        self.assertEqual(finished["state"], "complete")
        self.assertNotIn("coverageIssue", finished["config"])

    def test_coverage_and_budget(self):
        for mode in ("short", "gap", "wrong", "A"):
            self.mode = mode
            with (
                self.subTest(mode=mode),
                patch.object(hub_inputs, "MAX_OWNER", 1 if mode == "A" else hub_inputs.MAX_OWNER),
            ):
                status = self.wait(self.post(self.request))
                self.assertEqual(status["state"], "failed")
                self.assertFalse(status["summaries"])
                self.assertNotIn("inputSha256", status["config"])
        with closing(hub.open_db(self.root, "a")) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM job_inputs").fetchone()[0], 0)


if __name__ == "__main__":
    site = InputTests("test_restart")
    with hub_adapter.upstream(
        sys.argv[1],
        "https://lab.example",
        lambda h: "a" if h.get("Cookie") == "session=a" else None,
    ) as site.http:
        Thread(target=site.http.serve_forever, daemon=True).start()
        with patch.object(marketdata, "load", side_effect=OSError("offline")) as provider:
            job = {"id": sys.argv[2]}
            site.post(dict(job, action="resume"))
            site.assertEqual(site.wait(job)["state"], "complete")
            provider.assert_not_called()
        site.http.shutdown()
