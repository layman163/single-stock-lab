"""Compare both isolated workers with independently accounted Finlib targets (research only)."""

import argparse
import csv
import json
import math
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from import_daily38 import BASE, PROJECTS, R, digest, read
from verify_causal_ports import market, studio
from verify_system_sources import isolated

BASELINE = "8964a8029c0ba08a5c231f03f6b5f370726835ce"
FILES = {
    "base": "c8dbf65504e8658bc33c78c2171394e8fad9cc609b3db7586a0c352c766e97f7",
    "registry": "2a2c3ab19112b5a9784e9ec25dea61f5f0d763e8790802abe743aaf4cb308902",
    "retail/gap_and_go": "1dbb185b7e2141d73f0f3b9ae7cca2616030f8361f3c32b92afde41cfea98a03",
    "academic/low_vol_anomaly": "821d5a6e5e4ee4085192cf19eb617d207c5162e5a75e26abd5d15d36d1f770be",
    "academic/carry_trade": "ee2eb3a295a9b030903a70f3ac4da1063b3d36684363aacc61c3247775e71b41",
    "econophysics/hurst_exponent": "9204a4ae4a0682dd69da27df60f2bb5552d85b30512af2eeb5ea8f12fcdfccbb",
}


def reference():
    confine()  # noqa: F821
    import types

    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, code=""):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(code, mod.__dict__)  # noqa: S102
        return mod

    load("src")
    load("src.strategies")
    for path, code in job["files"].items():
        mod = load("src.strategies." + path.replace("/", "."), code)
        if "/" in path:
            name = "".join(x.title() for x in path.split("/")[1].split("_"))
            rule = getattr(mod, name + "Strategy")
    targets = {}
    for case, closes in job["prices"].items():
        series = pd.Series(closes)
        weights, _ = rule().backtest_returns(series)
        for n in (257, 513):
            prefix, _ = rule().backtest_returns(series.iloc[:n])
            if not prefix.equals(weights.iloc[:n]):
                raise ValueError("changed prefix")
        if not weights.isin([-1, 0, 1]).all():
            raise ValueError("bad weights")
        targets[case] = weights.astype(int).tolist()
    print(json.dumps(targets))


def account(rows, weights, initial):
    cash = initial
    shares = pending = prior = short = rejected = 0
    fills = []
    legacy = []
    equity = []
    states = []
    for i, ((_, op, _, _, close, _), weight) in enumerate(zip(rows, weights, strict=True)):
        size = pending
        partial = False
        if size > 0 and cash < size * prior * 1.0005:
            size = 0
            rejected += 1
        elif size > 0 and cash < size * op * 1.0005:
            rejected += 1
            if not (shares < 0 and size > -shares):
                size = 0
            else:
                size = -shares
                partial = True
        if size:
            fee = abs(size) * op * 0.0005
            cash -= size * op + fee
            shares += size
            fill = [i, size, op, round(fee, 8), "Market"]
            fills.append(fill)
            if not partial:
                legacy.append(fill)
        value = cash + shares * close
        equity.append(value)
        states.append((shares, round(cash, 8)))
        short += int(shares < 0)
        prior = close
        pending = int(value * weight / close) - shares
    return states, equity, legacy, fills, rejected, short


def run(case):
    name, label, rows, initial, weights = case
    states, equity, legacy, fills, rejected, short = account(rows, weights, initial)
    # Both workers read the current target only. Observe state before placing
    # the next order, never feed expected cash or shares into broker sizing.
    code = f"""import backtrader as bt
class Check(bt.Strategy):
    def next(self):
        i=len(self)-1
        shares,cash={states!r}[i]
        if self.position.size!=shares or abs(self.broker.getcash()-cash)>1e-6:
            raise ValueError('account mismatch '+str(i))
        w={weights!r}[i]
        self.order_target_size(target=int(self.broker.getvalue()*w/self.data.close[0]))
"""
    return {
        "action": "run",
        "entry": "Check",
        "code": code,
        "params": {},
        "modules": {},
        "symbol": "X",
        "rows": rows,
        "cash": initial,
        "fee": 0.0005,
        "stake": 1,
    }, (name, label, initial, equity, legacy, fills, rejected, short)


def verify(meta, before, after):
    name, label, initial, equity, legacy, fills, rejected, short = meta
    for obj, expected in ((before, legacy), (after, fills)):
        for x, y in zip(obj["fills"], expected, strict=True):
            if x[:3] != y[:3] or abs(x[3] - y[3]) > 1e-7 or x[4] != y[4]:
                raise ValueError((name, label, x, y))
        if not all(
            math.isclose(x, y, abs_tol=1e-6, rel_tol=0)
            for x, y in zip(obj["equity"], equity, strict=True)
        ):
            raise ValueError((name, label, "equity"))
        if (obj["rejected"], obj["shortBars"], obj["cancelled"]) != (rejected, short, 0):
            raise ValueError("order counts")
    if {**before, "fills": after["fills"]} != after:
        raise ValueError("non-ledger change")
    print(
        name,
        label,
        initial,
        len(legacy),
        len(fills),
        rejected,
        round(sum(x[3] for x in fills) - sum(x[3] for x in legacy), 8),
        flush=True,
    )


def catalog_impact(pool, previous):
    """Replay every archived demo with both shorts and rejections, plus round 38 controls."""
    import oss_catalog

    archive = oss_catalog.load()
    selection = [
        r
        for r in archive["entries"]
        if r["status"] in {"validated", "no_trades"}
        and ((r["shortBars"] and r["rejected"]) or r["framework"] in {"OrchDaily", "Finlib"})
    ]

    def replay(row):
        return studio.handle(
            dict(
                archive["verification"],
                action="run",
                code=row["code"],
                entry=row["entry"],
                params=row["params"],
            ),
            execute=studio.local_sandbox,
        )

    with patch.object(studio, "HERE", previous):
        old = list(pool.map(replay, selection))
    new = list(pool.map(replay, selection))
    for row, a, b in zip(selection, old, new, strict=True):
        if (
            {**a, "fills": b["fills"]} != b
            or len(a["fills"]) != row["fills"]
            or a["rejected"] != row["rejected"]
        ):
            raise ValueError(row["entry"])
        remaining = iter(b["fills"])
        for fill in a["fills"]:
            if fill not in remaining:
                raise ValueError("original fill disappeared")
        print(
            row["entry"],
            len(a["fills"]),
            len(b["fills"]),
            a["rejected"],
            round(sum(f[3] for f in b["fills"]) - sum(f[3] for f in a["fills"]), 8),
            flush=True,
        )


def main(root, catalog):
    _, commit, lic, *_ = PROJECTS[R]
    if digest(read(root, commit, "LICENSE")) != lic:
        raise ValueError("license")
    sources = {}
    for path, sha in FILES.items():
        blob = read(root, commit, BASE + path + ".py")
        if digest(blob) != sha:
            raise ValueError(path)
        sources[path] = blob.decode()
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool:
        previous = Path(tmp) / "tools/web"
        previous.mkdir(parents=True)
        old = subprocess.check_output(
            ["git", "show", BASELINE + ":tools/web/studio_worker.py"], cwd=studio.HERE.parents[1]
        )
        if digest(old) != "a2ce9d0bc2e33487722d0b82995e970f05a1b30c07f78820717dfcabf507689e":
            raise ValueError("baseline")
        (previous / "studio_worker.py").write_bytes(old)
        (Path(tmp) / "stocklab").symlink_to(studio.HERE.parents[1] / "stocklab")
        if catalog:
            return catalog_impact(pool, previous)
        tests = {
            m: studio.history({**market(m, 768), "years": 0})[1]
            for m in ("trend", "cycle", "shock")
        }
        tests["demo"] = studio.history({"source": "demo", "years": 0})[1]
        folder = Path(tmp) / "raw"
        studio.generate(folder)
        with (folder / "DEMO.csv").open() as f:
            tests["raw-stress"] = [
                [b["Date"], *[float(b[k]) for k in ("Open", "High", "Low", "Close", "Volume")]]
                for b in csv.DictReader(f)
            ]

        def original(path):
            return isolated(
                reference,
                {
                    "files": {p: sources[p] for p in ("base", "registry", path)},
                    "prices": {k: [r[4] for r in bars] for k, bars in tests.items()},
                },
            )

        names = [p for p in sources if "/" in p]
        cases = [
            run((path, k, tests[k], cash, w))
            for path, targets in zip(names, pool.map(original, names), strict=True)
            for k, w in targets.items()
            for cash in ((100000, 10000) if k == "demo" else (100000,))
        ]
        with patch.object(studio, "HERE", previous):
            before = list(pool.map(studio.local_sandbox, [job for job, _ in cases]))
        after = list(pool.map(studio.local_sandbox, [job for job, _ in cases]))
        for (_, meta), a, b in zip(cases, before, after, strict=True):
            verify(meta, a, b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("finlib", type=Path)
    parser.add_argument("--catalog", action="store_true")
    args = parser.parse_args()
    main(args.finlib, args.catalog)
