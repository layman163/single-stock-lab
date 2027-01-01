"""Offline UI/SQLite load probe. Synthetic counts and case metrics, never a strategy benchmark."""

import copy
import csv
import io
import json
import math
import os
import resource
import secrets
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluation as ev
import server
import strategy_hub as hub

from stocklab.market import FIELDS

OWNER = "local-owner"


def quotes(symbol):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(FIELDS)
    day = date(2005, 1, 1)
    i = 0
    while day.year < 2025:
        if day.weekday() < 5:
            c = round(100 + 15 * math.sin(i / 27) + i / 100, 2)
            writer.writerow([symbol, day, c, c + 1, c - 1, c, 100000 + i, 1, 0, ""])
            i += 1
        day += timedelta(days=1)
    return buf.getvalue()


@lru_cache(None)
def metrics(n, start, scenario):
    # Use the actual V2 metric schema and nonconstant, finite synthetic paths.
    days = []
    d = date.fromisoformat(start)
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    cost = {"base": 1, "cost": 2, "lag": 3}[scenario]
    eq = [100000 + i * (9 - cost) + 8000 * math.sin(i / 19) for i in range(n)]
    base = [100000 + i * 5 + 11000 * math.sin(i / 27) for i in range(n)]
    m = ev.curve_metrics(eq, 100000, 25, 2.3, 1)
    hub.evaluation_v2.enrich(m, eq, base, days, 100000)
    return m, ev.curve_metrics(base, 100000, 1, 1)


def case(strategy, plan, bars, reference, scenario, *, audit=False):
    m, b = metrics(len(bars), bars[0].day, scenario)
    return ({**m, "prefix_audit": "consistent"} if audit else m), b


def studio_case(strategy, plan, prices, bars, scenario, *, audit, execute):
    m, b = case(strategy, plan, bars, None, scenario)
    return ({**m, "prefix_audit": "consistent"} if audit else m), b


def seed(db, start, stop):
    for i in range(start, stop):
        hub.save(
            db,
            {
                "confirmed": True,
                "legacy": str(i),
                "title": f"Fixture {i}",
                "entry": "Fixture",
                "code": "# Synthetic fixture only",
            },
        )


def exercise(root, count):
    ephemeral = secrets.token_hex(32)
    os.environ["STOCKLAB_HUB_TOKEN_SHA256"] = hub.digest(ephemeral)
    public = len(hub.originals()[0])
    assert public < count <= hub.LIMIT
    print("public/private", public, count - public, flush=True)
    with closing(hub.open_db(root, OWNER)) as db:
        seed(db, public, count)
        db.execute("""CREATE TRIGGER immutable_result BEFORE UPDATE ON tasks
                    WHEN OLD.result IS NOT NULL BEGIN SELECT RAISE(ABORT,'rewrite'); END""")
    calls = set()

    def provider(req):
        symbol = req["ticker"]
        assert symbol not in calls
        calls.add(symbol)
        return (
            {"prices": quotes(symbol), "benchmark": quotes("RANDINDEX")},
            {"provider": "capacity", "currency": "USD", "synthetic": True, "notes": []},
            [],
        )

    real_compute = ev.compute
    real_dispatch = hub.dispatch
    almost = threading.Event()
    paused = {}
    done = 0
    templates = {}

    def compute(plan, event, progress, **kw):
        nonlocal done
        if done == 20 and not paused:
            if not event.wait(40):
                raise RuntimeError("No UI cancellation")
            return {"cancelled": True}
        if done == count - 1 and not almost.wait(40):
            raise RuntimeError("No near-final poll")
        # All ten synthetic symbols follow the same path. Keep full result
        # payloads while avoiding repeated window slicing for stub metrics.
        item = plan["strategies"][0]
        engine = item["engine"]
        if engine not in templates:
            templates[engine] = real_compute(plan, event, progress, **kw)
        template = templates[engine]
        report = dict(template)
        report["plan"] = {
            **plan,
            "strategies": [{k: v for k, v in item.items() if k not in ("code", "modules")}],
        }
        report["rows"] = [{**r, "id": item["id"]} for r in template["rows"]]
        report["summaries"] = copy.deepcopy(template["summaries"])
        report["summaries"][0].update(id=item["id"], title=item["title"])
        report["provenance"] = {symbol: value[3] for symbol, value in kw["frozen"].items()}
        assert all(r["status"] == "ok" for r in report["rows"]), report["rows"][0]
        done += 1
        return report

    added = False

    def dispatch(folder, subject, req):
        nonlocal added
        t = time.perf_counter()
        out = real_dispatch(folder, subject, req)
        if req["action"] == "status":
            n = len(out["summaries"])
            if out["state"] == "paused" and not paused:
                with closing(hub.open_db(folder, OWNER)) as db:
                    paused.update(
                        {
                            r[0]: hub.digest(r[1])
                            for r in db.execute(
                                "SELECT uid,result FROM tasks WHERE result IS NOT NULL"
                            )
                        }
                    )
                assert len(paused) == 20
            if n == count - 1 and not almost.is_set():
                print(
                    "status dispatch ms, payload bytes",
                    round(1000 * (time.perf_counter() - t)),
                    len(hub.pack(out).encode()),
                    flush=True,
                )
                almost.set()
            if out["state"] == "complete" and not added:
                added = True
                with closing(hub.open_db(folder, OWNER)) as db:
                    seed(db, count, hub.LIMIT + 1)
        return out

    with (
        patch.object(hub, "local_worker", return_value=True),
        patch.object(hub.execution, "execute_for", return_value=None),
        patch.object(hub.hub_inputs.marketdata, "load", provider),
        patch.object(ev, "compute", compute),
        patch.object(ev, "native_case", case),
        patch.object(ev, "studio_case", studio_case),
        patch.object(hub, "dispatch", dispatch),
        server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http,
    ):
        http.hub_root = root
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run(
                ["node", Path(__file__).with_suffix(".cjs")],
                input=json.dumps(
                    {
                        "port": http.server_port,
                        "token": ephemeral,
                        "count": count,
                        "limit": hub.LIMIT,
                    }
                ),
                text=True,
                check=True,
                timeout=650,
            )
        finally:
            http.shutdown()
            thread.join()
    assert len(calls) == 10 and len(paused) == 20 and done == count and almost.is_set()
    with closing(hub.open_db(root, OWNER)) as db:
        [(job, cfg, state)] = db.execute("SELECT id,config,state FROM jobs")
        [(saved, blob)] = db.execute("SELECT job,payload FROM job_inputs")
        config = json.loads(cfg)
        assert (
            state == "complete"
            and saved == job
            and hub.hub_inputs.sha(blob) == config["inputSha256"]
        )
        assert (
            config["start"] == "2005-01-01" and config["end"] == "2024-12-31" and config["rolling"]
        )
        assert len(config["reference"]) == len(config["prices"]) == 10
        sizes = []
        engines = {"native": [], "studio": []}
        for row in db.execute("SELECT job,uid,result,summary FROM tasks"):
            assert row["job"] == job
            if row["uid"] in paused:
                assert hub.digest(row["result"]) == paused[row["uid"]]
            result = json.loads(row["result"])
            assert (
                result["inputSha256"] == config["inputSha256"]
                and result["methodology"]["version"] == config["version"]
            )
            sizes.append(len(row["result"].encode()) + len(row["summary"].encode()))
            engine = result["plan"]["strategies"][0]["engine"]
            assert len(result["rows"]) == (660 if engine == "native" else 440)
            engines[engine].append(sizes[-1])
        for name, group in engines.items():
            print(name, len(group), min(group), statistics.median(group), max(group))
        assert len(sizes) == count
        print(
            "snapshot bytes",
            len(blob),
            "task bytes min/median/p95/max/sum",
            min(sizes),
            statistics.median(sizes),
            sorted(sizes)[int(count * 0.95)],
            max(sizes),
            sum(sizes),
        )
        pages = db.execute("pragma page_count").fetchone()[0]
        size = db.execute("pragma page_size").fetchone()[0]
        print(
            "db bytes, limit",
            pages * size,
            db.execute("pragma max_page_count").fetchone()[0] * size,
        )
    print("Python peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        exercise(root, int(sys.argv[1]) if sys.argv[1:] else 1050)
