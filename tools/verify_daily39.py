"""Check original signals, executions, cash and prefix stability inside Studio containment."""

import argparse
import csv
import hashlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily39 import PROJECTS, R, read, records
from verify_ampyfin import MODES, compare
from verify_causal_ports import digest, market, oss_catalog, studio
from verify_partial_ledger import account

ORDERS = bt.ORDERS.with_name("batch39_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, source=""):
        module = types.ModuleType(name)
        module.__file__ = name.replace(".", "/") + ".py"
        sys.modules[name] = module
        exec(source, module.__dict__)  # noqa: S102
        return module

    files = job["files"]
    name = job["name"] + "Strategy"
    if job["finlib"]:
        load("src")
        load("src.strategies")
        for part in ("base", "registry"):
            load("src.strategies." + part, files["forecast/src/strategies/" + part + ".py"])
        cls = getattr(load("original", files[job["path"]]), name)
    else:
        load("src")
        load("src.strategies")
        sys.modules["base_strategy"] = load(
            "src.strategies.base_strategy", files["src/strategies/base_strategy.py"]
        )
        path = job["path"][:-3].replace("/", ".")
        load(path.rsplit(".", 1)[0])
        cls = getattr(load(path, files[job["path"]]), job["name"])
        scorer = load("scorer", files["src/analytics/strategy_scorer.py"]).StrategyScorer
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )

    def score(bars, weights):
        engine = scorer()
        original = engine._calculate_metrics
        observed = []

        def metrics(returns, signals):
            np.testing.assert_array_equal(signals, weights)
            np.testing.assert_allclose(
                returns.iloc[1:],
                np.array(weights[:-1]) * bars.Close.pct_change().iloc[1:],
                rtol=1e-12,
            )
            observed.extend(signals)
            return original(returns, signals)

        engine._calculate_metrics = metrics
        result = engine.score_strategy(job["name"], cls(), bars.rename(columns=str.lower))
        if "error" in result or observed != weights:
            raise ValueError(result.get("error", "Missing source weights"))

    full = None
    for n in (len(df), 257, 513):
        bars = df.iloc[:n].copy()
        live = stream()
        weights = []
        for r in bars.itertuples():
            weights.append(live.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume))
        if job["finlib"]:
            pos, returns = cls().backtest_returns(bars.Close)
            np.testing.assert_array_equal(pos, weights)
            np.testing.assert_allclose(
                returns.iloc[1:],
                np.array(weights[:-1]) * bars.Close.pct_change().iloc[1:],
                rtol=1e-12,
            )
        else:
            score(bars, weights)
        if full is None:
            full = weights
        elif full[:n] != weights:
            raise ValueError("Prefix mismatch")
    if not set(full) <= {-1, 0, 1}:
        raise ValueError("Unexpected target")
    print(json.dumps([int(w) for w in full]))


def generate(roots, markets=None, workers=4, *, projects=PROJECTS, build=records, replay=None):
    if markets is None:
        markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    jobs = []
    out = {}
    for owner in projects:
        root = roots[owner]
        for r, row, logic in build(owner, root):
            out[r["id"]] = {}
            files = {
                p: read(root, r["revision"], p).decode()
                for p in row["sourceFiles"]
                if p.endswith(".py")
            }
            for m, prices in markets.items():
                jobs.append(
                    (
                        r["id"],
                        m,
                        {
                            "finlib": owner == R,
                            "files": files,
                            "logic": logic,
                            "path": r["path"],
                            "name": r["name"][1:],
                            "prices": prices,
                        },
                    )
                )

    def run(job):
        k, m, payload = job
        try:
            return k, m, replay(payload) if replay else bt.isolated(reference, payload)
        except Exception as exc:
            raise RuntimeError((payload["name"], m)) from exc

    with ThreadPoolExecutor(workers) as pool:
        for k, m, t in pool.map(run, jobs):
            out[k][m] = t
    return out


def ledger(req, tape):
    rows = studio.history({**req, "years": 0})[1]
    _, equity, _, fills, rejected, short = account(rows, tape, 100000.0)
    return {"equity": equity, "fills": fills, "rejected": rejected, "shortBars": short}


def verify(data, proofs=None, *, projects=PROJECTS):
    frameworks = {r[-1] for r in projects.values()}
    rows = {r["id"]: r for r in oss_catalog.load()["entries"] if r["framework"] in frameworks}
    if set(data) != set(rows) or not rows:
        raise ValueError("Source set differs")
    for k, row in rows.items():
        if set(data[k]) != set(MODES):
            raise ValueError("Missing market")
        for m in MODES:
            tape = data[k][m]
            if len(tape) != 768:
                raise ValueError("Incomplete tape")
            req = market(m, 768)
            expected = ledger(req, tape)
            check = row["prefixChecks"][m]
            fills = expected["fills"]
            if (
                check["fills"] != len(fills)
                or check["rejected"] != expected["rejected"]
                or digest([(f[0], f[1] > 0) for f in fills]) != check["directions"]
            ):
                raise ValueError((row["entry"], m, "Order mismatch"))
            if proofs:
                key = hashlib.sha256((k + digest(req) + check["sha256"]).encode()).hexdigest()
                proof = json.loads((proofs / key).read_bytes())
                if digest(proof) != check["sha256"]:
                    raise ValueError("Proof mismatch")
                try:
                    compare(expected, proof)
                except ValueError as e:
                    raise ValueError((row["entry"], m, str(e))) from e
    return len(rows) * len(MODES)


def verify_demo(roots, *, generate_targets=generate):
    """Compare both demo budgets with source weights, independently of catalog totals."""
    request = {"source": "demo", "years": 0, "action": "run", "stake": 1, "fee": 0.05}
    rows = studio.history(request)[1]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(("Date", "Open", "High", "Low", "Close", "Volume"))
    writer.writerows(rows)
    data = generate_targets(roots, {"demo": buf.getvalue()}, workers=2)
    catalog = {r["id"]: r for r in oss_catalog.load()["entries"]}

    def check(k):
        row = catalog[k]
        stats = []
        for cash in (10000, 100000):
            _, equity, legacy, fills, rejected, short = account(rows, data[k]["demo"], cash)
            actual = studio.handle(
                {
                    **request,
                    "code": row["code"],
                    "entry": row["entry"],
                    "params": row["params"],
                    "cash": cash,
                }
            )
            compare(
                {"equity": equity, "fills": fills, "rejected": rejected, "shortBars": short}, actual
            )
            if cash == 100000 and (len(fills), rejected) != (row["fills"], row["rejected"]):
                raise ValueError((row["entry"], "Archived counts"))
            stats.append((len(fills), rejected, min(equity), len(fills) - len(legacy)))
        if (
            "、".join(f"{n}/{r}" for n, r, _, _ in stats) not in row["note"]
            or "、".join(f"{v:.0f}" for _, _, v, _ in stats) not in row["note"]
        ):
            raise ValueError((row["entry"], "Demo disclosure"))
        return row["entry"], stats

    with ThreadPoolExecutor(2) as pool:
        for entry, stats in pool.map(check, data):
            print(entry, stats, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        parser.add_argument(owner, type=Path)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    data = generate(vars(args))
    print(verify(data, args.proofs), "verified ledgers")
    if args.write:
        ORDERS.write_text(bt.encode(data))
    elif ORDERS.read_text() != bt.encode(data):
        raise ValueError("Source orders differ")
    if args.demo:
        verify_demo(vars(args))
