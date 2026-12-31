"""Run reproducible single-stream checks through the isolated Studio entry point."""

from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent / "web"))
import oss_catalog
import studio

BIN_ID = "4f71e6b4f7787fc2"


def market(mode, size):
    rng = random.Random(83218)
    day = date(2018, 1, 1)
    price = 100
    lines = ["Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate"]
    for i in range(size):
        while day.weekday() >= 5:
            day += timedelta(days=1)
        drift = {
            "trend": (0.006 if i % 180 < 90 else -0.006),
            "cycle": 0.016 * math.cos(i / 6),
            "shock": (-0.17 if i % 89 == 19 else 0.15 if i % 89 == 40 else 0),
        }[mode]
        op = price * math.exp(rng.gauss(0, 0.004))
        price = op * math.exp(drift + rng.gauss(0, 0.014))
        high = max(op, price) * (1 + rng.uniform(0.001, 0.015))
        low = min(op, price) * (1 - rng.uniform(0.001, 0.015))
        volume = rng.randint(10000, 90000) * (10 if i % 19 == 0 else 1)
        lines.append(f"TEST,{day},{op:.5f},{high:.5f},{low:.5f},{price:.5f},{volume},1,0,")
        day += timedelta(days=1)
    return dict(source="csv", prices="\n".join(lines))


def run(row, request):
    result = studio.handle(
        dict(
            action="run",
            years=0,
            cash=100000,
            fee=0.05,
            stake=1,
            code=row["code"],
            params=row.get("params", {}),
            entry=row["entry"],
            **request,
        )
    )
    return {k: result[k] for k in ("equity", "fills", "shortBars", "rejected", "cancelled")}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


EXPECTED = {
    "demo": "33c0204cda805fd8539f65c64031284c127fedefb500cb4ce272096b7356daa7",
    "trend": "68de5e2f59ba89004afc8dbe14c5bd2b573effed814276425d7203c4b03dbaaa",
    "shock": "f56487c876cf3a9b332278e1a98f166a5de2b4829c9961d6841bb607f97e1b4f",
}


def bench(row):
    for name, req in [
        ("demo", dict(source="demo")),
        ("trend", market("trend", 1505)),
        ("shock", market("shock", 1505)),
    ]:
        start = time.monotonic()
        try:
            result = run(row, req)
        except studio.StudioError as error:
            raise RuntimeError(name) from error
        if digest(result) != EXPECTED[name]:
            raise ValueError("Full Studio replay differs for " + name)
        print(
            name,
            len(result["equity"]),
            round(time.monotonic() - start, 3),
            len(result["fills"]),
            result["equity"][-1],
            digest(result),
            flush=True,
        )


def check_prefix(row, proof_dir=None):
    traces = {}
    for mode in ("trend", "cycle", "shock"):
        request = market(mode, 768)
        full = run(row, request)
        for size in (257, 513):
            short = run(row, market(mode, size))
            if short["equity"] != full["equity"][:size] or short["fills"] != [
                fill for fill in full["fills"] if fill[0] < size
            ]:
                raise ValueError(f"{row['entry']} changed history at {mode}/{size}")
        if proof_dir is not None:
            # Output-only cache for independent ledger checks. Never read for publication.
            key = hashlib.sha256((row["id"] + digest(request) + digest(full)).encode()).hexdigest()
            path = proof_dir / key
            if path.exists():
                if digest(json.loads(path.read_bytes())) != digest(full):
                    raise ValueError("Corrupt replay cache")
            else:
                with path.open("x", encoding="utf8") as f:
                    json.dump(full, f, allow_nan=False)
        traces[mode] = {
            "fills": len(full["fills"]),
            "rejected": full["rejected"],
            "sha256": digest(full),
            "directions": digest([(f[0], f[1] > 0) for f in full["fills"]]),
        }
    return traces


def check_distinct(row, results, seen):
    path = tuple(results[m]["directions"] for m in ("trend", "cycle", "shock"))
    if path in seen or not any(t["fills"] for t in results.values()):
        raise ValueError(f"Indistinguishable or inactive on probes: {row['entry']}")
    if "prefixChecks" in row and row["prefixChecks"] != results:
        raise ValueError(f"Published trace differs for {row['entry']}")
    seen.add(path)


def verify(rows):
    from concurrent.futures import ThreadPoolExecutor

    seen = set()
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row, results in zip(rows, pool.map(check_prefix, rows)):
            check_distinct(row, results, seen)
            print(
                json.dumps({"id": row["id"], "entry": row["entry"], "checks": results}), flush=True
            )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        bench(next(r for r in oss_catalog.load()["entries"] if r["id"] == BIN_ID))
    elif sys.argv[1:] == ["--published"]:
        verify([r for r in oss_catalog.load()["entries"] if r.get("sourceSha256")])
    else:
        verify([json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()])
