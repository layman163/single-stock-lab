"""Convert a reviewed local market-ready manifest. No provider or broker calls."""

import argparse
import json
import os
import sys
from pathlib import Path
from datetime import date

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_inputs as inputs
from stocklab.market import exchange_days

SPLIT = "2025-01-01"
STOCKS = [
    s["symbol"]
    for s in json.loads(
        Path(__file__)
        .with_name("static")
        .joinpath("representative-stocks.json")
        .read_text(encoding="utf8")
    )["stocks"]
]


def check(ok, field):
    if not ok:
        raise ValueError(f"missing, conflicting or invalid: {field}")


def unique(items):
    result = dict(items)
    check(len(items) == len(result), "duplicate JSON key")
    return result


def field(row, *names):
    values = [row[k] for k in names if k in row]
    check(values and all(v == values[0] for v in values), names[0])
    return values[0]


def convert(folder, start, end, provider, benchmark_provider, rolling=True):
    check(
        start < SPLIT < end and (date.fromisoformat(end) - date.fromisoformat(start)).days <= 7305,
        "interval",
    )
    check(provider.strip() and benchmark_provider.strip(), "sources")
    manifest = (folder / "market-ready.json").read_bytes()
    doc = json.loads(manifest.decode("utf-8-sig"), object_pairs_hook=unique)
    rows = doc
    if isinstance(doc, dict):
        for k, v in dict(
            start=start, end=end, split=SPLIT, rolling=rolling, source="ticker", synthetic=False
        ).items():
            check(doc.get(k, v) == v, k)
        rows = next((doc[k] for k in ("records", "stocks", "quotes", "symbols") if k in doc), doc)
    if isinstance(rows, list):
        rows = unique([(field(r, "symbol", "ticker"), r) for r in rows])
    check(set(rows) == set(STOCKS), "ten representative stocks")
    days = sorted(exchange_days("NYSE", start, end))
    scope = dict(
        source="ticker",
        symbols=STOCKS,
        start=start,
        end=end,
        split=SPLIT,
        rolling=rolling,
        reference=True,
        version=inputs.VERSION,
    )
    plan = dict(scope, periods=inputs.evaluation.windows(start, SPLIT, end, rolling))
    records = {}
    size = 0
    for s in STOCKS:
        r = rows[s]
        expected = dict(
            symbol=s,
            ticker=s,
            currency="USD",
            provider=provider,
            benchmark_provider=benchmark_provider,
            benchmark_symbol="SPX",
            reference_symbol="SPX",
            synthetic=False,
            start=start,
            end=end,
            split=SPLIT,
        )
        for k, v in expected.items():
            check(r.get(k, v) == v, f"{s} {k}")
        check(
            field(r, "provider") == provider
            and field(r, "currency") == "USD"
            and field(r, "benchmark_provider") == benchmark_provider,
            s,
        )
        for k, v in dict(sessions=len(days), first=days[0], last=days[-1]).items():
            check(r.get(k, v) == v, f"{s} {k}")
        sha = field(r, "prices_sha256", "price_sha256", "sha256")
        ref = field(r, "reference_sha256", "benchmark_sha256")
        data = []
        for filename, digest in [(s + ".csv", sha), (s + "-benchmark.csv", ref)]:
            path = folder / "market" / filename
            size += path.stat().st_size
            check(size <= inputs.MAX_JOB and not path.is_symlink(), filename)
            raw = path.read_bytes()
            check(inputs.sha(raw) == digest, filename + " SHA-256")
            data.append(raw.decode("utf8"))
        meta = dict(
            symbol=s,
            provider=provider,
            benchmark_provider=benchmark_provider,
            benchmark_name="标普 500",
            benchmark_symbol="SPX",
            currency="USD",
            synthetic=False,
            prices_sha256=sha,
            reference_sha256=ref,
            adjustment=r.get("adjustment", "local CSV with explicit Split/Dividend/PayDate"),
            ready_sha256=inputs.sha(manifest),
        )
        record = records[s] = dict(prices=data[0], benchmark=data[1], meta=meta)
        bars, index, *_ = inputs.parse(record, s, plan, True)
        for tape in (bars, index):
            check([b.day for b in tape if b.day >= start] == days, s + " NYSE sessions")
    raw = json.dumps(
        dict(scope=scope, records=records),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    check(len(raw) <= inputs.MAX_JOB, "payload size")
    return raw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("output", type=Path)
    for name in ("start", "end", "provider", "benchmark-provider"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--no-rolling", action="store_true")
    args = p.parse_args()
    check(
        not args.output.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
        "output outside repository required",
    )
    os.umask(0o077)
    raw = convert(
        args.folder,
        args.start,
        args.end,
        args.provider,
        args.benchmark_provider,
        not args.no_rolling,
    )
    with args.output.open("xb") as f:
        f.write(raw)
    print(inputs.sha(raw))


if __name__ == "__main__":
    main()
