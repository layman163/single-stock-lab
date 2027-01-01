"""Private, immutable, all-or-nothing market inputs for V2 jobs."""

import hashlib
import json
import tempfile
from pathlib import Path

import evaluation
import marketdata

from stocklab.market import read_market

MAX_JOB = 24 * 1024**2
MAX_OWNER = 512 * 1024**2
VERSION = 1


def check(ok):
    if not ok:
        raise ValueError("行情快照校验失败。")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fetch(plan, symbol, reference):
    if plan["source"] == "demo":
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "demo"
            evaluation.generate(folder)
            prices = (folder / "DEMO.csv").read_bytes().decode()
            index = (folder / "INDEX.csv").read_bytes().decode() if reference else None
        quote = {
            "provider": "合成演示（非真实股票）",
            "currency": "USD",
            "notes": [],
            "synthetic": True,
            "benchmark_provider": "合成演示" if reference else None,
        }
    else:
        body, quote, _ = marketdata.load(
            {
                "ticker": symbol,
                "start": plan["start"],
                "end": plan["end"],
                "rules": ["market"] if reference else [],
            }
        )
        prices = body["prices"]
        index = body.get("benchmark") if reference else None
        check(quote.get("symbol", symbol) == symbol)
        check(quote.get("currency") == marketdata.normalize(symbol)[1])
    check(quote.get("provider") and (not reference or index))
    meta = {
        k: quote.get(k)
        for k in (
            "provider",
            "currency",
            "notes",
            "cached",
            "fetched",
            "benchmark_name",
            "benchmark_provider",
            "synthetic",
        )
    }
    meta.update(
        symbol=symbol,
        adjustment="synthetic"
        if quote.get("synthetic")
        else "marketdata.as_csv: explicit splits and dividends, fractional changes folded into history",
        prices_sha256=sha(prices.encode()),
        reference_sha256=sha(index.encode()) if index else None,
    )
    return {"prices": prices, "benchmark": index, "meta": meta}


def parse(record, symbol, plan, reference):
    info = record["meta"]
    prices, index = record["prices"], record["benchmark"]
    check(info["symbol"] == symbol and info["prices_sha256"] == sha(prices.encode()))
    check(
        bool(index) == reference
        and info["reference_sha256"] == (sha(index.encode()) if index else None)
    )
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "tape.csv"
        path.write_bytes(prices.encode())
        actual, bars = read_market(path)
        check(actual == symbol)
        ref = ()
        provenance = dict(info, first=bars[0].day, last=bars[-1].day)
        if reference:
            path.write_bytes(index.encode())
            name, ref = read_market(path)
            expected = (
                "INDEX"
                if plan["source"] == "demo"
                else "RANDINDEX"
                if info["synthetic"]
                else marketdata.BENCHMARKS[info["currency"]][1]
            )
            check(name == expected and name != symbol)
            provenance.update(
                reference_symbol=name, reference_first=ref[0].day, reference_last=ref[-1].day
            )
    days = {b.day for b in ref}
    for _, title, start, end in plan["periods"]:
        tape = tuple(b for b in bars if start <= b.day <= end)
        try:
            evaluation.check_window(tape, start, end)
            if reference:
                evaluation.check_reference((b.day for b in tape), days)
        except evaluation.CoverageError as exc:
            raise evaluation.CoverageError(f"{symbol} · {title} · {exc}") from None
    return bars, ref, prices, provenance


def freeze(db, job, cfg, plan, event):
    """Only the initial successful preflight may contact the provider."""
    check(cfg.get("inputVersion") == VERSION)
    need = cfg["needsReference"]
    scope = {k: plan[k] for k in ("source", "symbols", "start", "split", "end", "rolling")}
    scope.update(reference=need, version=VERSION)
    key = cfg.get("inputSha256")
    if key is None:
        check(
            not db.execute(
                "SELECT 1 FROM tasks WHERE job=? AND result IS NOT NULL", (job,)
            ).fetchone()
        )
        check("prices" not in cfg and "reference" not in cfg)
        check(not db.execute("SELECT 1 FROM job_inputs WHERE job=?", (job,)).fetchone())
        records = {}
        size = 0
        for symbol in scope["symbols"]:
            if event.is_set():
                return None
            record = fetch(plan, symbol, need)
            size += len(record["prices"].encode()) + len((record["benchmark"] or "").encode())
            check(size <= MAX_JOB)
            records[symbol] = record
        raw = json.dumps(
            {"scope": scope, "records": records},
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        check(len(raw) <= MAX_JOB)
        del records, record
    else:
        row = db.execute(
            "SELECT payload FROM job_inputs WHERE job=? AND length(payload)<=?", (job, MAX_JOB)
        ).fetchone()
        check(row is not None and sha(row[0]) == key)
        raw = row[0]
    data = json.loads(raw)
    check(data["scope"] == scope and set(data["records"]) == set(scope["symbols"]))
    frozen = {s: parse(data["records"][s], s, plan, need) for s in scope["symbols"]}
    prices = {s: r[3]["prices_sha256"] for s, r in frozen.items()}
    references = {s: r[3]["reference_sha256"] for s, r in frozen.items() if need}
    if key is not None:
        check(cfg["prices"] == prices and cfg["reference"] == references)
    elif not event.is_set():
        with db:
            db.execute("BEGIN IMMEDIATE")
            used = db.execute("SELECT coalesce(sum(length(payload)),0) FROM job_inputs").fetchone()[
                0
            ]
            check(used + len(raw) <= MAX_OWNER)
            db.execute("INSERT INTO job_inputs VALUES(?,?)", (job, raw))
            cfg.update(
                inputSha256=sha(raw),
                prices=prices,
                reference=references,
            )
            db.execute(
                "UPDATE jobs SET config=? WHERE id=?", (json.dumps(cfg, ensure_ascii=False), job)
            )
    return frozen
