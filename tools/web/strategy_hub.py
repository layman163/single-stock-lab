"""Private revisions and bounded, resumable research. Identity comes from the server."""

import hashlib
import json
import os
import secrets
import sqlite3
import threading
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import evaluation
import evaluation_v2
import hub_execution as execution
import hub_inputs
import strategy_params
import studio
import stress

LIMIT = 1280
LOCK = threading.Lock()
RUNNING = {}


def require(ok, message="无效的策略管理请求。"):
    if not ok:
        raise ValueError(message)


def pack(data):
    return json.dumps(
        data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def digest(data):
    return hashlib.sha256(data.encode()).hexdigest()


def native_hash():
    here = Path(__file__).parent
    return digest(
        "".join(
            hashlib.sha256(p.read_bytes()).hexdigest()
            for folder in (here, here.parents[1] / "stocklab")
            for p in sorted(folder.glob("*.py"))
        )
    )


def version(row):
    row["codeHash"] = digest(row["code"]) if row["engine"] == "studio" else native_hash_cached()
    row["hash"] = digest(pack(row))
    return row


native_hash_cached = lru_cache(maxsize=1)(native_hash)


@lru_cache(maxsize=1)
def originals():
    public, sources = evaluation.catalog()
    rows = {}
    for x in public["native"]:
        key = x["id"]
        uid = "native:" + key
        rows[uid] = version(
            {
                "uid": uid,
                "engine": "native",
                "rule": key,
                "title": x["title"],
                "origin": "native",
                "revision": 1,
                "tags": ["原生"],
                "params": strategy_params.resolve({}, (key,))[key],
                "status": "builtin",
            }
        )
    for key, x in sources.items():
        uid = "oss:" + key
        rows[uid] = version(
            {
                "uid": uid,
                "engine": "studio",
                "title": x["title"],
                "origin": "oss",
                "revision": 1,
                "tags": [x["framework"]],
                "params": x.get("params") or {},
                "code": x["code"],
                "entry": x["entry"],
                "modules": x.get("modules") or {},
                "source": x["sourceUrl"],
                "license": x["license"],
                "status": x["status"],
            }
        )
    return rows, (public, sources)


def describe(row):
    """Derive UI capabilities after hashing. No client capability grants permission."""
    adapter = evaluation.adapter(row)
    stale = not adapter.isolated and row["codeHash"] != native_hash_cached()
    return {
        "isolated": adapter.isolated,
        "sourceEditor": adapter.isolated,
        "editable": row["origin"] == "private",
        "stale": stale,
        "accounting": adapter.accounting,
        "scored": evaluation.SCORED,
        "diagnostics": adapter.diagnostics,
        "prefix": True,
        "requiresIndex": not adapter.isolated
        and evaluation.requires_reference(
            {"strategies": [{"engine": row["engine"], "id": row["rule"], "params": row["params"]}]}
        ),
    }


def metadata(row):
    data = {k: v for k, v in row.items() if k not in ("code", "modules", "params")}
    data["capabilities"] = describe(row)
    return data


def local_worker():
    return studio.local_available() and studio._remote is None


def label(s, n):
    require(isinstance(s, str) and 0 < len(s.strip()) <= n and s.isprintable())
    return s.strip()


def open_db(root, subject):
    require(isinstance(subject, str) and 0 < len(subject) <= 256)
    directory = Path(root) / "strategy-hub" / digest(subject)
    require(not directory.parent.is_symlink() and not directory.is_symlink())
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix":
        directory.chmod(0o700)
    path = directory / "library.sqlite3"
    require(not directory.is_symlink() and not path.is_symlink())
    require(not path.exists() or (path.is_file() and path.stat().st_nlink == 1))
    if os.name == "posix":
        if not path.exists():
            path.touch(mode=0o600, exist_ok=True)
        path.chmod(0o600)
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA max_page_count=524288")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS revisions(uid TEXT, rev INTEGER, body TEXT, PRIMARY KEY(uid,rev));
    CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, config TEXT, state TEXT, created INTEGER DEFAULT (unixepoch()));
    CREATE TABLE IF NOT EXISTS job_inputs(job TEXT PRIMARY KEY, payload BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS tasks(job TEXT, seq INTEGER, uid TEXT, rev INTEGER, hash TEXT, result TEXT, summary TEXT,
        PRIMARY KEY(job,seq), UNIQUE(job,uid));
    """)
    return db


def lookup(db, uid, rev=None):
    require(isinstance(uid, str) and (rev is None or type(rev) is int))
    row = originals()[0].get(uid)
    if row is None:
        r = db.execute(
            "SELECT body FROM revisions WHERE uid=? AND (? IS NULL OR rev=?) ORDER BY rev DESC LIMIT 1",
            (uid, rev, rev),
        ).fetchone()
        require(r, "策略版本不存在。")
        row = json.loads(r[0])
    require(rev is None or row["revision"] == rev, "版本不一致。")
    return row


def target_for(private):
    if local_worker():
        return "local"
    if execution.ready(private):
        return execution.TARGET
    raise studio.WorkerUnavailable("隔离器离线或当前策略未获远端权限。")


def is_private(row):
    return originals()[0].get(row["uid"]) is not row


def custom_names(code, req):
    target = target_for(True)
    if target != "local":
        execution.consent(req, req["action"])
    return studio.handle(
        {"action": "inspect", "code": code}, execute=execution.execute_for(target, private=True)
    )["custom"]


def freeze_dependencies(row, req, code):
    modules = req.get("modules", row["modules"])
    previous = row.get("dependencies", {})
    versions = req.get("moduleVersions", {k: v["version"] for k, v in previous.items()})
    require(isinstance(modules, dict) and isinstance(versions, dict))
    if (modules or "stocklab" in code) and (row.get("code") != code or row["modules"] != modules):
        names = custom_names(code, req)
        require(set(names) == set(modules), "引用和快照不一致，请重新解析所需指标。")
    require(not versions.keys() - modules.keys())
    for v in versions.values():
        require(v is None or (type(v) is int and 0 < v <= 2**53 - 1))
    row.update(
        modules=modules,
        dependencies={
            k: {"version": versions.get(k), "sha256": digest(v)} for k, v in modules.items()
        },
    )


def save(db, req):
    # Compare and append within a single transaction, including first imports.
    with db:
        db.execute("BEGIN IMMEDIATE")
        source = req.get("from")
        if source:
            base = lookup(db, source)
            require(req.get("base") == base["hash"], "版本冲突，请重新打开或保存为新副本。")
            updating = source.startswith("private:") and not req.get("fork")
            uid = source if updating else "private:" + secrets.token_hex(16)
            row = {k: v for k, v in base.items() if k not in ("hash", "codeHash")}
            if not updating:
                row.update(parent=source, parentHash=base["hash"])
            rev = base["revision"] + 1 if updating else 1
        else:
            require(req.get("confirmed") is True, "请先确认导入。")
            legacy = label(req.get("legacy"), 120)
            uid = (
                "private:" + digest("legacy:" + legacy)[:32]
                if not req.get("fork")
                else "private:" + secrets.token_hex(16)
            )
            require(
                not db.execute("SELECT 1 FROM revisions WHERE uid=?", (uid,)).fetchone(),
                "已导入此记录。请打开现有版本或另存副本。",
            )
            row = {"engine": "studio", "modules": req.get("modules", {}), "legacy": legacy}
            rev = 1
        tags = req.get("tags", [])
        require(isinstance(tags, list) and len(tags) <= 12)
        row.update(
            uid=uid,
            title=label(req.get("title"), 120),
            tags=[label(t, 24) for t in tags],
            revision=rev,
            origin="private",
        )
        params = req.get("params", row.get("params", {}))
        require(isinstance(params, dict) and len(params) <= 64)
        if row["engine"] == "native":
            key = row["rule"]
            row.update(
                status="configured",
                params=strategy_params.resolve({"strategy_params": {key: params}}, (key,))[key],
            )
        else:
            code = req.get("code", row.get("code"))
            entry = label(req.get("entry", row.get("entry")), 128)
            modules = req.get("modules", row["modules"])
            require(
                isinstance(code, str)
                and code.strip()
                and len(code.encode()) <= 131072
                and entry.isidentifier()
            )
            require(
                isinstance(modules, dict)
                and len(modules) <= 32
                and all(k.isidentifier() and isinstance(v, str) for k, v in modules.items())
            )
            require(len(pack([params, modules]).encode()) <= 262144)
            freeze_dependencies(row, req, code)
            if not source:
                row.update(
                    legacyDependencies="unknown",
                    snapshotOrigin=label(req.get("snapshotOrigin", "unknown"), 512),
                )
                for original in originals()[0].values():
                    if (
                        original["origin"] == "oss"
                        and req.get("sourceUrl") == original["source"]
                        and entry == original["entry"]
                        and code == original["code"]
                        and modules == original["modules"]
                    ):
                        row.update(
                            source=original["source"],
                            license=original["license"],
                            parent=original["uid"],
                            parentHash=original["hash"],
                        )
                        break
            row.update(status="unverified", params=params, entry=entry, code=code)
        body = pack(version(row))
        require(len(body.encode()) <= 512 * 1024)
        require(
            db.execute(
                "SELECT coalesce(sum(length(cast(body as blob))),0) FROM revisions"
            ).fetchone()[0]
            + len(body.encode())
            <= 64 * 1024**2,
            "私有版本容量已满。",
        )
        db.execute("INSERT INTO revisions VALUES (?,?,?)", (uid, rev, body))
        return metadata(row)


def check_runtime(row):
    require(not describe(row)["stale"], "执行器版本已变更，请核对参数并另存新版本。")


def plan_for(row, config):
    item = {"engine": row["engine"], "id": row.get("rule"), "params": row["params"]}
    check_runtime(row)
    if evaluation.adapter(row).isolated:
        private = is_private(row)
        target = target_for(private)
        require(config.setdefault("executor", target) == target, "执行器已变更，请新建任务。")
        if private:
            if target != "local":
                config["privateRemote"] = True
            item.update(
                id="saved:" + row["uid"],
                code=row["code"],
                modules=row["modules"],
                entry=row["entry"],
                title=row["title"],
            )
        else:
            item["id"] = row["uid"].removeprefix("oss:")
    public, entries = originals()[1]
    plan = evaluation.validate(
        {**config, "strategies": [item]},
        snapshot=({**public, "studio": "executor" in config}, entries),
    )
    plan.update(v2=True, weights=config["weights"])
    plan["strategies"][0].update(
        title=row["title"],
        uid=row["uid"],
        revision=row["revision"],
        hash=row["hash"],
        codeHash=row["codeHash"],
        dependencies=row.get("dependencies", {}),
        legacyDependencies=row.get("legacyDependencies"),
    )
    return plan


def prepare(db, req):
    items = req.get("selection")
    require(isinstance(items, list) and items, "请先选择策略。")
    require(len(items) <= LIMIT, f"已选 {len(items)} 条，单批上限 {LIMIT} 条。请缩小选择范围。")
    config = {
        k: req[k]
        for k in ("source", "start", "split", "end", "rolling", "capital", "stake", "symbols")
        if k in req
    }
    config.update(
        weights=evaluation_v2.weights(req.get("weights")),
        version=evaluation_v2.VERSION,
        runtime=native_hash_cached(),
        inputVersion=hub_inputs.VERSION,
        needsReference=False,
    )
    if "probes" in req:
        require(len(items) == 1, "附加回放仅限单条策略。")
        stress.validate(req["probes"])
        config["probes"] = req["probes"]
    require(len(pack(config).encode()) <= 8192)
    job = secrets.token_hex(12)
    seen = set()
    with db:
        db.execute("INSERT INTO jobs(id,config,state) VALUES(?,?,'paused')", (job, pack(config)))
        for i, item in enumerate(items):
            require(isinstance(item, dict))
            row = lookup(db, item.get("uid"))
            require(
                row["uid"] not in seen and item.get("hash") == row["hash"],
                "存在重复或已变更的策略，请刷新。",
            )
            seen.add(row["uid"])
            plan = plan_for(row, config)
            config["needsReference"] |= evaluation.requires_reference(plan)
            db.execute(
                "INSERT INTO tasks(job,seq,uid,rev,hash) VALUES(?,?,?,?,?)",
                (job, i, row["uid"], row["revision"], row["hash"]),
            )
        if "probes" in config:
            require(config.get("executor", "local") == "local", "附加回放暂不支持远端执行器，请取消附加选项。")
        if config.get("privateRemote"):
            execution.consent(req, "start")
        db.execute("UPDATE jobs SET config=? WHERE id=?", (pack(config), job))
    return job


def run_job(root, subject, job, event):
    with closing(open_db(root, subject)) as db:
        state = "failed"
        try:
            cfg = json.loads(db.execute("SELECT config FROM jobs WHERE id=?", (job,)).fetchone()[0])
            require(
                cfg["version"] == evaluation_v2.VERSION and cfg["runtime"] == native_hash_cached()
            )
            frozen = None
            for task in db.execute(
                "SELECT seq,uid,rev,hash FROM tasks WHERE job=? AND result IS NULL ORDER BY seq",
                (job,),
            ).fetchall():
                if event.is_set():
                    break
                row = lookup(db, task["uid"], task["rev"])
                require(row["hash"] == task["hash"])
                plan = plan_for(row, cfg)
                require(not evaluation.requires_reference(plan) or cfg["needsReference"])
                if frozen is None:
                    frozen = hub_inputs.freeze(db, job, cfg, plan, event)
                    if event.is_set():
                        break
                execute = None
                if evaluation.adapter(row).isolated:
                    if cfg.get("executor") != "local" and is_private(row):
                        require(cfg.get("privateRemote") is True)
                    execute = execution.execute_for(cfg["executor"], row, private=is_private(row))
                report = evaluation.compute(
                    plan, event, lambda *_: None, execute=execute, frozen=frozen
                )
                report["executor"] = cfg["executor"] if execute else "native"
                if event.is_set() or report["cancelled"]:
                    break
                evaluation_v2.score(report)
                if cfg.get("probes"):
                    stress.apply(report, plan, frozen, cfg["probes"], event)
                    if event.is_set():
                        break
                # Do not merge results computed on different price histories.
                stamps = {k: v["prices_sha256"] for k, v in report["provenance"].items()}
                require(cfg["prices"] == stamps)
                require(
                    cfg["reference"]
                    == {
                        k: v["reference_sha256"]
                        for k, v in report["provenance"].items()
                        if v["reference_sha256"]
                    }
                )
                report["inputSha256"] = cfg["inputSha256"]
                summary = report["summaries"][0]
                summary.update(uid=task["uid"], hash=task["hash"], revision=task["rev"])
                with db:
                    db.execute(
                        "UPDATE tasks SET result=?,summary=? WHERE job=? AND seq=?",
                        (pack(report), pack(summary), job, task["seq"]),
                    )
            state = "paused" if event.is_set() else "complete"
        except studio.WorkerUnavailable:
            state = "offline"
        except evaluation.CoverageError as exc:
            # Only expose the normalized window, dates and counts from preflight.
            # Never store upstream errors, local paths or arbitrary worker output.
            cfg["coverageIssue"] = str(exc)
            with db:
                db.execute("UPDATE jobs SET config=? WHERE id=?", (pack(cfg), job))
        except (
            ValueError,
            OSError,
            RuntimeError,
            sqlite3.Error,
            KeyError,
            ArithmeticError,
            TypeError,
        ):
            state = "failed"
        finally:
            try:
                with db:
                    db.execute("UPDATE jobs SET state=? WHERE id=?", (state, job))
            finally:
                with LOCK:
                    RUNNING.pop((subject, job), None)


def replay(row, req):
    """Authenticated demonstration of the exact saved revision, never client-supplied code."""
    require(row["hash"] == req.get("hash"), "版本冲突，请重新打开。")
    check_runtime(row)
    capital = req.get("capital", 100000)
    require(type(capital) is int and 100 <= capital <= 1000000000, "初始资金无效。")
    common = dict(
        hash=row["hash"],
        uid=row["uid"],
        revision=row["revision"],
        capital=capital,
        dependencies=row.get("dependencies", {}),
    )
    if evaluation.adapter(row).isolated:
        private = is_private(row)
        target = target_for(private)
        if private and target != "local":
            execution.consent(req, req["action"])
        outcome = studio.handle(
            dict(
                action="run",
                entry=row["entry"],
                code=row["code"],
                modules=row["modules"],
                params=row["params"],
                source="demo",
                years=0,
                cash=capital,
                stake=req.get("stake", 1),
                fee=0.05,
            ),
            execute=execution.execute_for(target, row, private=private),
        )
        values, fills, rejected = outcome["equity"], outcome["fills"], outcome["rejected"]
    else:
        plan = {"source": "demo", "capital": capital}
        bars, reference, _, _ = evaluation.load_data(plan, "DEMO", describe(row)["requiresIndex"])
        values, fills, _ = evaluation.native_trace(
            {**row, "id": row["rule"]}, plan, bars, reference, "base"
        )
        target, rejected = row["engine"], 0
    return dict(
        common,
        executor=target,
        bars=len(values),
        fills=len(fills),
        rejected=rejected,
        endEquity=values[-1],
    )


def compatible(cfg):
    return (
        cfg.get("version") == evaluation_v2.VERSION
        and cfg.get("runtime") == native_hash_cached()
        and cfg.get("inputVersion") == hub_inputs.VERSION
    )


def dispatch(root, subject, req):
    """Deploy adapter passes a trusted authenticated immutable subject, never a body field."""
    require(isinstance(req, dict))
    action = req.get("action")
    if action == "public":
        return {
            "rows": [metadata(x) for x in originals()[0].values()],
            "worker": local_worker() or execution.ready(),
            "remote": execution.capabilities(),
            "weights": evaluation_v2.WEIGHTS,
            "selectionLimit": LIMIT,
        }
    if not subject:
        raise PermissionError
    with closing(open_db(root, subject)) as db:
        if action == "imports":
            return {"names": custom_names(req.get("code"), req)}
        if action in ("studio", "replay"):
            row = lookup(db, req.get("uid"), req.get("revision"))
            require(action == "replay" or evaluation.adapter(row).isolated)
            return replay(row, req)
        if action == "library":
            rows = [
                metadata(json.loads(r[0]))
                for r in db.execute(
                    "SELECT body FROM revisions JOIN (SELECT uid,max(rev) rev FROM revisions GROUP BY uid) USING(uid,rev)"
                )
            ]
            # A successful replay is evidence for that immutable revision only.
            recent = {
                r["uid"]: json.loads(r["summary"])
                for r in db.execute(
                    """SELECT uid, summary FROM tasks WHERE rowid IN
                (SELECT max(rowid) FROM tasks WHERE summary IS NOT NULL GROUP BY uid)"""
                )
            }
            public_runs = {}
            for item in [*rows, *originals()[0].values()]:
                last = recent.get(item["uid"])
                if last and last["hash"] == item["hash"]:
                    evidence = {
                        "fills": last["fills"],
                        "errors": last["errors"],
                        "eligible": last["eligible"],
                    }
                    if item["origin"] == "private":
                        item["lastRun"] = evidence
                    else:
                        public_runs[item["uid"]] = evidence
            return {
                "publicRuns": public_runs,
                "rows": rows,
                "worker": local_worker() or execution.ready(),
                "remote": execution.capabilities(),
            }
        if action == "get":
            row = lookup(db, req.get("uid"), req.get("revision"))
            records = [
                {"job": r[0], "summary": json.loads(r[1])}
                for r in db.execute(
                    "SELECT job,summary FROM tasks WHERE uid=? AND summary IS NOT NULL ORDER BY rowid DESC LIMIT 20",
                    (row["uid"],),
                )
            ]
            detail = {**row, "capabilities": describe(row)}
            if row["origin"] == "oss":
                source = originals()[1][1][row["uid"].removeprefix("oss:")]
                detail["notice"] = {k: source.get(k) for k in ("id", "framework", "fills", "note")}
            return {"row": detail, "records": records}
        if action == "save":
            return save(db, req)
        if action == "history":
            return {
                "jobs": [
                    dict(r)
                    for r in db.execute(
                        "SELECT id,state,created FROM jobs ORDER BY rowid DESC LIMIT 100"
                    )
                ]
            }
        if action == "start":
            with LOCK:
                require(not RUNNING, "已有批任务运行，请稍后再试。")
                job = prepare(db, req)
                start(db, root, subject, job)
            return {"id": job}
        job = req.get("id")
        require(isinstance(job, str))
        r = db.execute("SELECT state,config FROM jobs WHERE id=?", (job,)).fetchone()
        require(r, "未找到任务。")
        if action == "detail":
            uid = req.get("uid")
            require(isinstance(uid, str))
            task = db.execute(
                "SELECT result FROM tasks WHERE job=? AND uid=?", (job, uid)
            ).fetchone()
            require(task and task[0])
            return json.loads(task[0])
        with LOCK:
            active = RUNNING.get((subject, job))
            if action == "cancel":
                if active:
                    active.set()
                return {"id": job}
            if action == "resume":
                cfg = json.loads(r["config"])
                require(
                    cfg.get("inputVersion") == hub_inputs.VERSION,
                    "旧任务没有完整行情快照，保留原结果，请新建任务。",
                )
                require(compatible(cfg), "评分或执行器版本已变更，旧任务仅可查看，请新建任务。")
                if cfg.get("privateRemote"):
                    execution.consent(req, "resume")
                require(not RUNNING and r["state"] != "complete", "任务已完成或有任务运行。")
                start(db, root, subject, job)
                return {"id": job}
            require(action == "status")
            rows = [
                json.loads(x[0]) if x[0] else None
                for x in db.execute("SELECT summary FROM tasks WHERE job=? ORDER BY seq", (job,))
            ]
            state = r["state"] if r["state"] != "running" or active else "paused"
            cfg = json.loads(r["config"])
            summaries = [x for x in rows if x]
            if cfg.get("version") in ("2.2", evaluation_v2.VERSION):
                summaries.sort(key=evaluation_v2.rank_key)
            return {
                "id": job,
                "state": state,
                "compatible": compatible(cfg),
                "unifiedRanking": cfg.get("version") in ("2.2", evaluation_v2.VERSION),
                "config": cfg,
                "total": len(rows),
                "summaries": summaries,
            }


def start(db, root, subject, job):
    event = threading.Event()
    with db:
        cfg = json.loads(db.execute("SELECT config FROM jobs WHERE id=?", (job,)).fetchone()[0])
        cfg.pop("coverageIssue", None)
        db.execute("UPDATE jobs SET state='running', config=? WHERE id=?", (pack(cfg), job))
    RUNNING[subject, job] = event
    threading.Thread(target=run_job, args=(root, subject, job, event), daemon=True).start()


def identity(headers):
    """Optional loopback credential. Deployment can instead supply its own session subject."""
    values = headers.get_all("Authorization", [])
    if len(values) != 1 or not values[0].startswith("Bearer "):
        return None
    bearer = values[0][7:]
    expected = os.environ.get("STOCKLAB_HUB_TOKEN_SHA256", "")
    if (
        32 <= len(bearer) <= 256
        and expected.isascii()
        and secrets.compare_digest(digest(bearer), expected)
    ):
        return "local-owner"
    return None
