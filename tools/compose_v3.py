"""Read-only, release-specific V3 composition. Never executes a strategy or resumes a job."""

import argparse
import csv
import json
import math
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from contextlib import closing, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/web"))
import offline_v3 as v
from offline_v3 import hub, ev, scoring

OLD = "232b13750221f01d7069ca66536f39bc163c5c55"
NEW = "b8bee1b94ae8362bc3d84c2aab7f5651db1b830a"
OLD_RUNTIME = "b6eea669f20e81e2fc825fe9f0c5f6bba99a69088d0f7b54136db34685162c85"
NEW_RUNTIME = "430005c13cce2f947366242190d80e818870047aee91714c7f8a754fca9ed0d2"
OLD_SELECTION = "2c30c067ab00199877c2542c666f3c862945245027e9829333d55ac3eeff51de"
NEW_SELECTION = "751fdd6464f87529a57892fe59b31af2dc5115418dba54b7f99060bb5f2b7d91"
REPLAY = ROOT / "docs/replay-v3-14.json"
OLD_CODES = {
    "oss:14aa38bc408e701c": "3163acb5b635747400c9a2bfaa192d2154c12295e408a115b015d91a86420245",
    "oss:65994c8ec9858be3": "fcbaa45805491dcb0c8942f0e2147791404caaa8a2bdc311840475371e33af87",
    "oss:f1ffbb68272528fb": "68345aa96f80e3d2bd9e0aaa1760011640dd001366082ce80e0faf9be4d90f55",
}
RANDOM = {"oss:65994c8ec9858be3", "oss:f1ffbb68272528fb"}


def check(condition, label):
    if not condition:
        raise ValueError("V3 composition refused: " + label)


def digest(x):
    return hub.digest(hub.pack(x))


@contextmanager
def source(folder):
    import fcntl

    path = folder / "board.db"
    check(path.is_file() and not path.is_symlink(), "missing regular board.db")
    with (
        path.open("rb") as lock,
        closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db,
    ):
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        check(
            not any(Path(str(path) + tail).exists() for tail in ("-journal", "-wal", "-shm")),
            "unfinished database",
        )
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        tables = dict(
            db.execute("select name,type from sqlite_master where name not like 'sqlite_%'")
        )
        check(
            tables == dict.fromkeys(("manifest", "results", "traces"), "table"), "database schema"
        )
        check(db.execute("pragma quick_check").fetchall() == [("ok",)], "SQLite integrity")
        [(key, body)] = db.execute("SELECT id,body FROM manifest")
        m = json.loads(body)
        check(key == 1 and body == hub.pack(m), "canonical manifest")
        ids = [r[0] for r in db.execute("SELECT uid FROM results")]
        check(
            len(ids) == len(set(ids)) == len(m["selection"]) and set(ids) == m["selection"].keys(),
            "incomplete UID set",
        )
        check(
            not db.execute(
                "SELECT 1 FROM traces WHERE uid IS NULL OR uid NOT IN (SELECT uid FROM results) LIMIT 1"
            ).fetchone(),
            "orphan trace",
        )
        yield db, m


def release(old, new, snapshot):
    check(
        v.inputs.sha(REPLAY.read_bytes())
        == "0b6d5018c65611c9a25ef1e6668a266b4624e5970ab6e594d21d484eb3b6f3f5",
        "repair spec",
    )
    catalog = hub.originals()[0]
    check(
        hub.native_hash_cached() == new["runtime"] == NEW_RUNTIME and old["runtime"] == OLD_RUNTIME,
        "runtime",
    )
    check(
        digest(old["selection"]) == OLD_SELECTION
        and digest({k: r["hash"] for k, r in catalog.items()}) == NEW_SELECTION,
        "catalog",
    )
    selected = v.pinned_selection(
        REPLAY, catalog, snapshot, new["capital"], new["stake"], scoring.VERSION
    )
    check(
        len(selected) == 14 and new["selection"] == {k: catalog[k]["hash"] for k in selected},
        "repair selection",
    )
    check(
        old["selection"].keys() == catalog.keys()
        and {
            u for u in catalog if u.startswith("oss:") and catalog[u]["hash"] != old["selection"][u]
        }
        == OLD_CODES.keys(),
        "source partition",
    )
    return catalog


def settings(old, new):
    for key in (
        "snapshot",
        "version",
        "capital",
        "stake",
        "weights",
        "python",
        "packages",
        "behavior",
        "probes",
    ):
        check(old[key] == new[key], key)
    check(
        old["behavior"] is True
        and old["probes"] == {}
        and old["weights"] == scoring.WEIGHTS
        and old["version"] == scoring.VERSION,
        "profile",
    )
    # A package can be extracted into different worktrees. Never publish either private path.
    check(
        old["bwrap"][1] == new["bwrap"][1] and bool(old["bwrap"][0]) == bool(new["bwrap"][0]),
        "sandbox",
    )
    check(new["selection"].keys() <= old["selection"].keys(), "unexpected repair UID")


def verify(db, m, uid, item, cfg, periods, calendar, provenance, commit):
    [(body, sha)] = db.execute("SELECT body,digest FROM results WHERE uid=?", (uid,))
    r = v.decode((body, sha))
    p = r["plan"]
    [s] = p["strategies"]
    [prior] = r["summaries"]
    check(
        r["schema"] == 2
        and not r["cancelled"]
        and r["inputSha256"] == m["snapshot"]
        and r["provenance"] == provenance,
        uid + " inputs",
    )
    check(
        p["v2"] is True
        and p["periods"] == periods
        and all(p[k] == x for k, x in cfg.items())
        and r["weights"] == m["weights"],
        uid + " plan",
    )
    method = r["methodology"]
    check(
        method["version"] == m["version"]
        and method["fee_bp"] == {"base": 5, "cost": 25}
        and method["scored_scenarios"] == list(ev.SCORED)
        and method["capital_reset"]
        and method["accounting"] == {k: a.accounting for k, a in ev.ADAPTERS.items()},
        uid + " accounting",
    )
    code = (
        item["codeHash"]
        if commit == NEW
        else OLD_CODES.get(uid, item["codeHash"] if item["engine"] == "studio" else m["runtime"])
    )
    check(
        s["uid"] == uid
        and s["hash"] == m["selection"][uid]
        and s["codeHash"] == code
        and s["params"] == item["params"]
        and s["engine"] == item["engine"]
        and s["id"] == uid.split(":", 1)[1]
        and s["revision"] == item["revision"],
        uid + " identity",
    )
    if s["engine"] == "studio":
        check(
            s["code_sha256"] == code
            and s["entry"] == item["entry"]
            and s["source"] == item["source"],
            uid + " adapter",
        )
    if commit == NEW or uid not in RANDOM:
        check(s["title"] == item["title"], uid + " title")
    adapter = ev.adapter(s)
    expected = {
        (symbol, w, sc): (a, b)
        for symbol in cfg["symbols"]
        for w, _, a, b in periods
        for sc in adapter.scenarios
    }
    rows = {(x["symbol"], x["window"], x["scenario"]): x for x in r["rows"]}
    check(
        rows.keys() == expected.keys()
        and len(rows) == len(r["rows"]) == r["expected"] == r["completed"],
        uid + " scenario grid",
    )
    for key, x in rows.items():
        check(
            (x["start"], x["end"]) == expected[key]
            and x["id"] == s["id"]
            and x["engine"] == s["engine"],
            uid + " scenario",
        )
        days = calendar[key[:2]]
        check(
            (x["actual_start"], x["actual_end"], x["sessions"]) == (days[0], days[-1], len(days)),
            uid + " dates",
        )
        if x["status"] != "ok":
            check(commit == OLD and x["status"] == "error" and x.get("error"), uid + " failure")
            continue
        if commit == NEW and uid in RANDOM:
            check(
                x["baselineSeed"] == f"baseline-v1:{s['id']}:{x['symbol']}:{days[0]}", uid + " seed"
            )
        check(
            all(x[k] == x["metrics"][k] for k in ("ret", "dd", "sharpe", "turnover", "downside"))
            and x["excess"] == x["ret"] - x["baseline"]["ret"]
            and x["dd_gain"] == x["dd"] - x["baseline"]["dd"],
            uid + " row metrics",
        )
    summary = ev.summarize(
        r["rows"],
        s,
        expected=len(expected),
        required=len(cfg["symbols"]) * len(periods) * len(ev.SCORED),
    )
    # Restore the evaluation-time summation order after canonical JSON key sorting.
    p["weights"] = scoring.WEIGHTS.copy()
    r["summaries"] = [summary]
    scoring.score(r)
    summary.update(uid=uid, hash=s["hash"], revision=s["revision"])
    if commit == NEW and uid in RANDOM:
        summary["baselineSeedPrefix"] = f"baseline-v1:{s['id']}:"
    check(summary == prior, uid + " reconstructed score or basis")
    traces = {}
    hashes = {}
    for symbol, blob, h in db.execute("SELECT symbol,body,digest FROM traces WHERE uid=?", (uid,)):
        check(symbol in cfg["symbols"] and symbol not in traces, uid + " trace index")
        t = traces[symbol] = v.decode((blob, h))
        hashes[symbol] = h
        full = rows[symbol, "full", "base"]
        eq = t["equity"]
        check(
            t["dates"] == calendar[symbol, "full"]
            and len(eq) == len(t["dates"])
            and all(math.isfinite(z) for z in eq),
            uid + " trace dates",
        )
        check(
            all(
                type(i) is int and 0 <= i < len(eq) and q and math.isfinite(q)
                for i, q in t["fills"]
            ),
            uid + " fills",
        )
        if full["status"] == "ok":
            metrics = full["metrics"]
            check(
                len(t["fills"]) == metrics["fills"]
                and eq[-1] / cfg["capital"] - 1 == metrics["ret"],
                uid + " ledger",
            )
            if summary["eligible"]:
                windows = [metrics, rows[symbol, "holdout", "base"]["metrics"]]
                check(
                    t["metrics"] == [a[k] for a in windows for k in ("ret", "dd")],
                    uid + " distance",
                )
                check(
                    t["multi"]
                    == [
                        z
                        for a in windows
                        for z in (
                            a.get("annual_excess"),
                            a["dd"],
                            a.get("sharpe"),
                            a.get("volatility"),
                            math.log1p(a["turnover"]),
                            math.log1p(a["fills"]),
                        )
                    ],
                    uid + " multi",
                )
    check(
        all(
            sym in traces or rows[sym, "full", "base"]["status"] == "error"
            for sym in cfg["symbols"]
        ),
        uid + " missing trace",
    )
    summary["execution"] = dict(
        commit=commit,
        runtime=m["runtime"],
        manifestSha256=digest(m),
        resultSha256=sha,
        tracesSha256=digest(hashes),
    )
    return r, rows, traces


def agreement(uid, old, new):
    if uid in RANDOM:
        return 0, 0
    common = 0
    for key, x in old[1].items():
        if x["status"] != "ok":
            continue
        y = new[1][key]
        for field in (
            "ret",
            "dd",
            "turnover",
            "sharpe",
            "fills",
            "rejected",
            "short_bars",
            "insolvent",
        ):
            check(
                x["metrics"][field] == y["metrics"][field], uid + " deterministic overlap " + field
            )
        common += 1
    for symbol, t in old[2].items():
        check(
            all(t[k] == new[2][symbol][k] for k in ("equity", "dates", "fills")),
            uid + " changed full trace",
        )
    return common, len(old[2])


def build(first, second, raw, out, work, catalog, expected):
    a, old = first
    b, new = second
    settings(old, new)
    cfg, frozen = v.load(raw, new)
    periods = [list(w) for w in ev.windows(cfg["start"], cfg["split"], cfg["end"], cfg["rolling"])]
    provenance = {s: f[3] for s, f in frozen.items()}
    calendar = {
        (s, w): [bar.day for bar in f[0] if start <= bar.day <= end]
        for s, f in frozen.items()
        for w, _, start, end in periods
    }
    dates = {s: calendar[s, "full"] for s in frozen}
    check(len(dates) == 10, "ten stocks")
    counts = Counter()
    selected = dict(old["selection"])
    selected.update(new["selection"])
    summaries = []
    work.executescript(
        "CREATE TABLE results(uid TEXT PRIMARY KEY,body BLOB,digest TEXT); CREATE TABLE traces(uid TEXT,symbol TEXT,body BLOB,digest TEXT,PRIMARY KEY(uid,symbol));"
    )
    for uid in sorted(selected):
        args = uid, catalog[uid], cfg, periods, calendar, provenance
        result = verify(a, old, *args, OLD)
        original = result[0]["summaries"][0]
        for x in result[1].values():
            audit = x.get("metrics", {}).get("prefix_audit")
            if audit:
                counts["original_" + audit] += 1
        counts.update(originalEligible=int(original["eligible"]), originalErrors=original["errors"])
        if uid in new["selection"]:
            patch = verify(b, new, *args, NEW)
            common, tracks = agreement(uid, result, patch)
            counts.update(common=common, commonTraces=tracks, replayed=1)
            result = patch
        else:
            counts["retained"] += 1
        r, rows, traces = result
        summary = r["summaries"][0]
        check(
            summary["errors"] == 0
            and summary["prefix_failures"] == 0
            and summary["prefix_checks"] == 10,
            uid + " unresolved failures",
        )
        if uid in new["selection"]:
            check(summary["eligible"], uid + " repair ineligible")
        counts.update(
            eligible=int(summary["eligible"]),
            scenarios=len(rows),
            consistent=summary["prefix_checks"],
        )
        summaries.append(summary)
        if summary["eligible"]:
            work.executemany(
                "INSERT INTO traces VALUES(?,?,?,?)",
                ((uid, s, *v.encode(t)) for s, t in traces.items()),
            )
        # export() reads only full/base diagnostics and summaries. Never publish a resumable DB.
        r["rows"] = [rows[s, "full", "base"] for s in dates]
        work.execute("INSERT INTO results VALUES(?,?,?)", (uid, *v.encode(r)))
    check(all(counts[k] == n for k, n in expected.items()), f"coverage {dict(counts)}")
    v.export(work, out, dict(new, selection=selected), dates, True)
    file = out / "board.json"
    board = json.loads(file.read_text(encoding="utf8"))
    board["composition"] = dict(
        kind="mixed-runtime-recomputed-v1",
        counts=dict(counts),
        windows=periods,
        methodology=r["methodology"],
        reportRuntime=hub.native_hash_cached(),
        executionEnvironmentSha256=digest([new["python"], new["packages"], new["bwrap"][1]]),
        basisRanking="eligible only, equal scores share competition rank",
        weights=new["weights"],
        stake=new["stake"],
        capital=new["capital"],
    )
    with (out / "rankings.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "basis",
                "rank",
                "uid",
                "title",
                "eligible",
                "score",
                "commit",
                "runtime",
                "strategyHash",
                "resultSha256",
            ]
        )
        ranks = Counter()
        last = {}
        for s in sorted(summaries, key=lambda x: (x["basis"], scoring.rank_key(x))):
            basis = s["basis"]
            rank = None
            if s["eligible"]:
                ranks[basis] += 1
                if basis not in last or last[basis][0] != s["score"]:
                    last[basis] = (s["score"], ranks[basis])
                rank = last[basis][1]
            board["summaries"][s["uid"]]["basisRank"] = rank
            proof = s["execution"]
            writer.writerow(
                [
                    basis,
                    rank,
                    s["uid"],
                    v.pair_export.safe(s["title"]),
                    s["eligible"],
                    s["score"],
                    proof["commit"],
                    proof["runtime"],
                    s["hash"],
                    proof["resultSha256"],
                ]
            )
    file.write_text(hub.pack(board), encoding="utf8")
    print(dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "repair", "snapshot", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    old, new, snap, out = [
        p.resolve(strict=True) for p in (args.original, args.repair, args.snapshot)
    ] + [args.output.absolute()]
    check(
        not out.is_symlink()
        and not out.exists()
        and not any(out.resolve().is_relative_to(p) for p in (ROOT, old, new)),
        "new private output outside inputs and repo required",
    )
    check(snap.stat().st_size <= v.inputs.MAX_JOB, "snapshot too large")
    raw = snap.read_bytes()
    with source(old) as first, source(new) as second:
        catalog = release(first[1], second[1], v.inputs.sha(raw))
        check(
            second[1]["python"] == sys.version
            and second[1]["packages"]
            == {
                d.metadata["Name"]: d.version
                for d in v.metadata.distributions()
                if d.metadata["Name"] in ("numpy", "TA-Lib", "pandas", "backtrader")
            },
            "use original Python and package versions",
        )
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            stage = Path(tmp) / "report"
            stage.mkdir(mode=0o700)
            with closing(sqlite3.connect(Path(tmp) / "work.db")) as work:
                build(
                    first,
                    second,
                    raw,
                    stage,
                    work,
                    catalog,
                    dict(
                        originalEligible=913,
                        originalErrors=176,
                        original_consistent=10224,
                        original_mismatch=15,
                        retained=1017,
                        replayed=14,
                        common=1744,
                        commonTraces=49,
                        scenarios=167440,
                        consistent=10310,
                    ),
                )
            check(not out.exists(), "output already exists")
            stage.rename(out)


if __name__ == "__main__":
    main()
