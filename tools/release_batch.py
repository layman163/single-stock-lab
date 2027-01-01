"""Freeze catalog identities and coordinate independent loopback verification lanes."""

import argparse
import hashlib
import importlib.metadata
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
sys.path.insert(0, str(WEB))
import oss_catalog
import strategy_hub


def digest(value):
    return hashlib.sha256(strategy_hub.pack(value).encode()).hexdigest()


def runner_hash():
    # Includes demo generation, broker, fixture, application, validation and JS runners.
    files = [
        *HERE.glob("*.py"),
        *HERE.joinpath("repository_intake").glob("*.py"),
        HERE / "near_duplicates.json",
        *HERE.glob("verify*.cjs"),
        *WEB.glob("*.py"),
        *WEB.joinpath("static").glob("*.js"),
        *WEB.joinpath("static").glob("*.html"),
        WEB / "tests/test_hub_remote.py",
        *HERE.parent.joinpath("stocklab").glob("*.py"),
    ]
    versions = {}
    for pkg in ("numpy", "pandas", "backtrader", "TA-Lib"):
        try:
            versions[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            versions[pkg] = None
    return digest(
        [
            sys.version,
            versions,
            {
                str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in files
            },
        ]
    )


def freeze(catalog, ids):
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Empty or duplicate release selection")
    rows = {r["id"]: r for r in catalog["entries"]}
    hub = strategy_hub.originals()[0]
    items = []
    for k in ids:
        row = rows[k]
        if row["status"] not in ("validated", "no_trades"):
            raise ValueError("Unverified catalog entry")
        items.append(
            {
                "id": k,
                "row": digest(row),
                "version": hub["oss:" + k]["hash"],
                "code": hashlib.sha256(row["code"].encode()).hexdigest(),
                "params": row["params"],
                "entry": row["entry"],
            }
        )
    return {
        "schema": 1,
        "runner": runner_hash(),
        "verification": catalog["verification"],
        "items": items,
    }


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def checked(path, catalog=None):
    obj = json.loads(Path(path).read_bytes())
    expected = freeze(catalog or oss_catalog.load(), [x["id"] for x in obj["items"]])
    if digest(obj) != digest(expected):
        raise ValueError("Release or runner changed")
    return expected


def selected(catalog=None):
    if "--manifest" not in sys.argv:
        return None
    return checked(sys.argv[sys.argv.index("--manifest") + 1], catalog)["items"]


def emit(k, **metrics):
    print("PASS " + json.dumps({"id": k, **metrics}), flush=True)


def coverage(expected, measured):
    ids = [x["id"] for x in measured]
    if sorted(expected) != sorted(ids) or len(set(ids)) != len(ids):
        raise ValueError("Missing, repeated or unexpected IDs")


def lane(task):
    stage, items, manifest = task
    started = time.monotonic()
    record = {"stage": stage, "ids": [x["id"] for x in items], "ok": False, "rows": []}
    scripts = {
        "hub": [sys.executable, "verify_daily_hub.py"],
        "ui": ["node", "verify_daily_ui.cjs"],
        "http": [sys.executable, "verify_fmz_http.py"],
    }
    try:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "manifest.json"
            save(path, {**manifest, "items": items})
            exe, script = scripts[stage]
            p = subprocess.run(
                [exe, str(HERE / script), "--manifest", str(path)],
                cwd=HERE.parent,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf8",
                check=False,
            )
            record["rows"] = [
                json.loads(s[5:]) for s in p.stdout.splitlines() if s.startswith("PASS ")
            ]
            if p.returncode:
                raise ValueError(p.stdout[-1200:])
            coverage(record["ids"], record["rows"])
            record["ok"] = True
    except (ValueError, OSError, KeyError) as e:
        record["error"] = str(e)
    record["seconds"] = round(time.monotonic() - started, 3)
    print(stage, len(items), record["ok"], record["seconds"], record.get("error", ""), flush=True)
    return record


def run(manifest, stages, output, workers=4, prior=None):
    started = time.monotonic()
    tasks = []
    items = manifest["items"]
    for stage, count in stages.items():
        if not 1 <= count <= 4:
            raise ValueError("Expected 1–4 lanes")
        done = {
            r["id"]
            for lane_report in (prior or [])
            if lane_report["stage"] == stage and lane_report["ok"]
            for r in lane_report["rows"]
        }
        pending = [item for item in items if item["id"] not in done]
        for part in range(min(count, len(pending))):
            tasks.append((stage, pending[part::count], manifest))
    report = {
        "manifest": digest(manifest),
        "stages": stages,
        "lanes": list(prior or []),
        "ok": False,
    }
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(lane, tasks):
            report["lanes"].append(result)
            save(output, report)
    report["seconds"] = round(time.monotonic() - started, 3)
    if all(l["ok"] for l in report["lanes"]):
        for stage in stages:
            coverage(
                [x["id"] for x in items],
                [r for l in report["lanes"] if l["stage"] == stage for r in l["rows"]],
            )
        report["ok"] = True
    save(output, report)
    if not report["ok"]:
        raise ValueError("Failed lane, see report")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("freeze")
    make.add_argument("manifest", type=Path)
    make.add_argument("--inventory", type=Path)
    make.add_argument("shards", type=Path, nargs="+")
    execute = sub.add_parser("run")
    execute.add_argument("manifest", type=Path)
    execute.add_argument("output", type=Path)
    execute.add_argument("--workers", type=int, default=4, choices=range(1, 5))
    execute.add_argument("--benchmark", type=int, default=0)
    for stage in ("hub", "ui", "http"):
        execute.add_argument("--" + stage, type=int, default=2, choices=range(1, 5))
    a = parser.parse_args()
    if a.action == "freeze":
        catalog = oss_catalog.load()
        rows = [r for path in a.shards for r in json.loads(path.read_bytes())["entries"]]
        manifest = freeze(catalog, [r["id"] for r in rows])
        if [digest(r) for r in rows] != [x["row"] for x in manifest["items"]]:
            raise ValueError("Shard differs from published catalog")
        if a.inventory:
            queue = json.loads(a.inventory.read_bytes())
            coverage([r["id"] for r in queue["records"] if r["id"]], manifest["items"])
            save(a.manifest.with_suffix(".queue.json"), queue)
        save(a.manifest, manifest)
    else:
        plan = checked(a.manifest)
        items = plan["items"]
        jobs = {name: getattr(a, name) for name in ("hub", "ui", "http")}
        prior = None
        if a.benchmark:
            if not 1 <= a.benchmark <= len(items):
                raise ValueError("Invalid benchmark size")
            sample = {**plan, "items": sorted(items, key=lambda x: digest(x))[: a.benchmark]}
            for n in (1, 2):
                benchmark = run(
                    sample, {"hub": n, "ui": n}, a.output.with_suffix(f".bench{n}.json"), a.workers
                )
            # Only retain results produced in this process for this very same plan.
            prior = benchmark["lanes"]
            if checked(a.manifest) != plan:
                raise ValueError("Plan changed during benchmark")
        run(plan, jobs, a.output, a.workers, prior)
