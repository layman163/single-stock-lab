"""Public catalog only. Linux/WSL2 CLI, no fallback to an unsandboxed worker."""

import argparse
import csv
import json
import multiprocessing
import os
import sqlite3
import sys
import zlib
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import closing
from importlib import metadata
from pathlib import Path
from threading import Event

sys.path.insert(0, str(Path(__file__).resolve().parent))
import behavior
import diagnostics
import evaluation as ev
import evaluation_v2 as scoring
import hub_inputs as inputs
import strategy_hub as hub
import stress
import studio

STATE = None


def demo():
    scope = {
        "source": "demo",
        "symbols": ["DEMO"],
        "start": "2021-01-04",
        "split": "2023-01-01",
        "end": "2024-12-31",
        "rolling": False,
        "reference": True,
        "version": inputs.VERSION,
    }
    return hub.pack(
        {"scope": scope, "records": {"DEMO": inputs.fetch(scope, "DEMO", True)}}
    ).encode()


def load(raw, manifest):
    hub.require(inputs.sha(raw) == manifest["snapshot"] and len(raw) <= inputs.MAX_JOB)
    hub.require(
        hub.native_hash_cached() == manifest["runtime"] and scoring.VERSION == manifest["version"]
    )
    data = json.loads(raw)
    scope = data["scope"]
    hub.require(scope["version"] == inputs.VERSION and type(scope["reference"]) is bool)
    cfg = {k: scope[k] for k in ("source", "symbols", "start", "split", "end", "rolling")}
    cfg.update(capital=manifest["capital"], stake=manifest["stake"], weights=scoring.WEIGHTS)
    plan = ev.validate(
        dict(cfg, strategies=[{"engine": "native", "id": "w75"}]), snapshot=hub.originals()[1]
    )
    hub.require(
        plan["symbols"] == scope["symbols"] and set(plan["symbols"]) == set(data["records"])
    )
    frozen = {
        s: inputs.parse(data["records"][s], s, plan, scope["reference"]) for s in plan["symbols"]
    }
    return cfg, frozen


def init(raw, manifest):
    global STATE
    STATE = (*load(raw, manifest), manifest)


def evaluate(uid):
    cfg, frozen, manifest = STATE
    row = hub.originals()[0][uid]
    hub.require(row["hash"] == manifest["selection"][uid])
    plan = hub.plan_for(row, dict(cfg))
    traces = {}

    def capture(symbol, strategy, dates, equity, fills):
        traces[symbol] = {"dates": dates, "equity": equity, "fills": [[f[0], f[1]] for f in fills]}

    result = ev.compute(
        plan,
        Event(),
        lambda *_: None,
        frozen=frozen,
        capture=capture if manifest["behavior"] else None,
        execute=studio.local_sandbox,
    )
    scoring.score(result)
    summary = result["summaries"][0]
    summary.update(uid=uid, hash=row["hash"], revision=row["revision"])
    result["inputSha256"] = manifest["snapshot"]
    for symbol in frozen:
        windows = {
            r["window"]: r
            for r in result["rows"]
            if r["symbol"] == symbol and r["scenario"] == "base"
        }
        if summary["eligible"] and symbol in traces:
            traces[symbol]["metrics"] = [
                windows[w][m] for w in ("full", "holdout") for m in ("ret", "dd")
            ]
    if uid in manifest["probes"]:
        stress.apply(result, plan, frozen, manifest["probes"][uid], Event())
    return encode(result), {k: encode(v) for k, v in traces.items()}


def encode(obj):
    packed = zlib.compress(hub.pack(obj).encode())
    return packed, inputs.sha(packed)


def decode(row):
    hub.require(row and inputs.sha(row[0]) == row[1], "离线结果损坏")
    return json.loads(zlib.decompress(row[0]))


def run_pool(db, raw, manifest, pending, workers):
    todo = iter(pending)
    with ProcessPoolExecutor(
        max_workers=workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=init,
        initargs=(raw, manifest),
    ) as pool:
        jobs = {}
        while True:
            while len(jobs) < workers:
                uid = next(todo, None)
                if uid is None:
                    break
                jobs[pool.submit(evaluate, uid)] = uid
            if not jobs:
                break
            for task in wait(jobs, return_when=FIRST_COMPLETED).done:
                uid = jobs.pop(task)
                report, traces = task.result()
                with db:
                    db.execute("INSERT INTO results VALUES(?,?,?)", (uid, *report))
                    db.executemany(
                        "INSERT INTO traces VALUES(?,?,?,?)",
                        ((uid, s, *v) for s, v in traces.items()),
                    )
                print("saved", uid, flush=True)


def export(db, root, manifest, dates):
    summaries = {}
    readings = {}
    with (root / "metrics.tmp").open("w", encoding="utf-8-sig", newline="") as file:
        out = csv.writer(file)
        out.writerow(
            ["UID", "标的", "指标", "值", "样本数", "缺失原因", "名称", "单位", "定义", "样本类型"]
        )
        for uid, b, d in db.execute("SELECT * FROM results ORDER BY uid"):
            report = decode((b, d))
            summary = report["summaries"][0]
            hub.require(
                summary["uid"] == uid
                and summary["hash"] == manifest["selection"][uid]
                and report["inputSha256"] == manifest["snapshot"]
            )
            summaries[uid] = summary
            readings[uid] = {}
            for r in report["rows"]:
                if r["window"] != "full" or r["scenario"] != "base":
                    continue
                readings[uid][r["symbol"]] = r.get("metrics", {}).get("diagnostics") or {
                    "missing": r.get("error", "无完整回放")
                }
                for key, definition in diagnostics.DEFINITIONS.items():
                    x = r.get("metrics", {}).get("diagnostics", {}).get(key, {})
                    reason = x.get("reason") or r.get("error", "")
                    out.writerow(
                        [
                            uid,
                            r["symbol"],
                            key,
                            x.get("value"),
                            x.get("n"),
                            "'" + reason if reason else "",
                            *definition,
                        ]
                    )
    (root / "metrics.tmp").replace(root / "metrics.csv")
    board = {
        "snapshot": manifest["snapshot"],
        "version": manifest["version"],
        "planned": len(manifest["selection"]),
        "complete": len(summaries),
        "summaries": summaries,
        "probes": manifest["probes"],
        "definitions": diagnostics.DEFINITIONS,
        "readings": readings,
    }
    if manifest["behavior"] and len(summaries) == len(manifest["selection"]):

        def read(uid, symbol):
            return decode(
                db.execute(
                    "SELECT body,digest FROM traces WHERE uid=? AND symbol=?", (uid, symbol)
                ).fetchone()
            )

        board["behavior"] = behavior.compare(list(dates), summaries, read, dates)
    (root / "board.tmp").write_text(hub.pack(board), encoding="utf8")
    (root / "board.tmp").replace(root / "board.json")
    print(
        "completed",
        len(summaries),
        "of",
        len(manifest["selection"]),
        "eligible",
        sum(s["eligible"] for s in summaries.values()),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--uid", action="append")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--capital", type=int, default=100000)
    parser.add_argument("--stake", type=int, default=1)
    parser.add_argument("--probes", type=Path)
    parser.add_argument("--budget", type=int, default=0)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--behavior", action="store_true")
    args = parser.parse_args()
    hub.require(
        sys.platform == "linux"
        and 1 <= args.workers <= 20
        and (args.limit is None or args.limit > 0)
    )
    for key in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[key] = "1"
    os.umask(0o077)
    root = args.directory.absolute()
    hub.require(
        not root.is_symlink()
        and not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
        "请选择仓库外的专用私有目录",
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    hub.require(root.stat().st_uid == os.getuid() and not root.stat().st_mode & 0o077)
    hub.require(
        all(
            p.is_file()
            and not p.is_symlink()
            and p.stat().st_nlink == 1
            and p.name
            in (
                "board.db",
                "board.db-journal",
                "board.tmp",
                "board.json",
                "metrics.tmp",
                "metrics.csv",
            )
            for p in root.iterdir()
        )
    )
    hub.require(
        not any(root.iterdir()) or (root / "board.db").exists(), "请使用空目录或已有的 V3 目录"
    )
    if args.snapshot:
        hub.require(args.snapshot.stat().st_size <= inputs.MAX_JOB)
        raw = args.snapshot.read_bytes()
        hub.require(inputs.sha(raw) == args.sha256, "冻结输入 SHA-256 不符")
    else:
        hub.require(not args.sha256)
        raw = demo()
    catalog = hub.originals()[0]
    hub.require(bool(args.uid) != args.all, "请选择 --all 或显式 --uid")
    selected = args.uid or sorted(catalog)
    hub.require(len(selected) == len(set(selected)) and set(selected) <= catalog.keys())
    selection = {u: catalog[u]["hash"] for u in selected}
    if any(catalog[u]["engine"] == "studio" for u in selected):
        hub.require(hub.local_worker(), "需 Linux 隔离器")
    probes = json.loads(args.probes.read_text()) if args.probes else {}
    hub.require(isinstance(probes, dict) and probes.keys() <= selection.keys())
    for item in probes.values():
        stress.validate(item)
    manifest = {
        "runtime": hub.native_hash_cached(),
        "version": scoring.VERSION,
        "snapshot": inputs.sha(raw),
        "selection": selection,
        "capital": args.capital,
        "stake": args.stake,
        "behavior": args.behavior,
        "probes": probes,
        "weights": scoring.WEIGHTS,
        "python": sys.version,
        "packages": {
            x.metadata["Name"]: x.version
            for x in metadata.distributions()
            if x.metadata["Name"] in ("numpy", "TA-Lib", "pandas", "backtrader")
        },
    }
    cfg, frozen = load(raw, manifest)
    hub.require(not args.behavior or len(frozen) == 10)
    hub.require(
        2 * len(frozen) * sum(map(len, probes.values())) <= args.budget <= 200,
        "附加执行预算不足或超过200",
    )
    for uid in selected:
        plan = hub.plan_for(catalog[uid], dict(cfg))
        hub.require(
            not ev.requires_reference(plan) or all(f[1] for f in frozen.values()), "缺少大盘输入"
        )
    import fcntl

    with (root / "board.db").open("ab") as lock, closing(sqlite3.connect(root / "board.db")) as db:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db.executescript("""
          PRAGMA max_page_count=2097152;
          CREATE TABLE IF NOT EXISTS manifest(id INTEGER PRIMARY KEY,body TEXT);
          CREATE TABLE IF NOT EXISTS results(uid TEXT PRIMARY KEY,body BLOB,digest TEXT);
          CREATE TABLE IF NOT EXISTS traces(uid TEXT,symbol TEXT,body BLOB,digest TEXT,PRIMARY KEY(uid,symbol));
        """)
        with db:
            db.execute("INSERT OR IGNORE INTO manifest VALUES(1,?)", (hub.pack(manifest),))
            hub.require(
                db.execute("SELECT body FROM manifest WHERE id=1").fetchone()[0]
                == hub.pack(manifest),
                "版本、行情或方案已变更，请另建目录",
            )
        done = {r[0] for r in db.execute("SELECT uid FROM results")}
        todo = [u for u in selected if u not in done][: args.limit]
        if todo:
            run_pool(db, raw, manifest, todo, args.workers)
        export(
            db,
            root,
            manifest,
            {
                s: [b.day for b in data[0] if cfg["start"] <= b.day <= cfg["end"]]
                for s, data in frozen.items()
            },
        )


if __name__ == "__main__":
    main()
