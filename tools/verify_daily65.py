"""Check frozen original scorers and Viprasol vector costs in isolated workers."""

import argparse
import ast
import json
import sys
from functools import partial
from pathlib import Path

import verify_daily39 as prior
import verify_daily64 as stock
from import_daily65 import BASE, PROJECTS, records

ledger = prior.ledger
bt = prior.bt
ORDERS = prior.ORDERS.with_name("batch65_orders.txt")


def reference():
    confine()  # noqa: F821
    import io

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)
    import types

    mod = types.ModuleType("viprasol")
    sys.modules[mod.__name__] = mod
    scope = mod.__dict__
    exec(job["original"], scope)  # noqa: S102
    exec(job["logic"], scope)  # noqa: S102
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )
    full = None
    for n in (len(df), 257, 513):
        bars = df.iloc[:n]
        close = bars.Close.to_numpy()
        live = scope["DailySignal"]()
        weights = np.array(
            [
                live.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
                for r in bars.itertuples()
            ]
        )
        fn = scope[job["name"]]
        np.testing.assert_array_equal(fn(close), weights)
        if full is None:
            full = weights
        np.testing.assert_array_equal(full[:n], weights)
        for cost in (0.0, 0.0005):
            result = scope["run_backtest"](
                close, fn, **({"cost_per_turnover": cost} if cost else {})
            )
            fees = np.abs(np.diff(weights)) * cost
            returns = weights[:-1] * (close[1:] / close[:-1] - 1) - fees
            np.testing.assert_allclose(result.strategy_returns, returns, rtol=1e-12)
            np.testing.assert_allclose(
                result.strategy_equity, 10000 * np.r_[1.0, np.cumprod(1 + returns)], rtol=1e-12
            )
            np.testing.assert_allclose(result.total_costs, 10000 * fees.sum())
            assert result.n_trades == np.count_nonzero(np.diff(weights))
    print(json.dumps(full.tolist()))


def replay(payload, *, module="strategies"):
    if payload["path"] != BASE + module + ".py":
        return stock.replay(payload)
    parts = ["from __future__ import annotations"]
    for file in ("metrics", module, "engine"):
        for node in ast.parse(payload["files"][BASE + file + ".py"]).body:
            if isinstance(node, ast.ImportFrom) and node.module in (
                "__future__",
                "backtesting_python.metrics",
            ):
                continue
            if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef)):
                parts.append(ast.unparse(node))
    return bt.isolated(reference, {**payload, "original": "\n".join(parts)}, with_pydantic=True)


generate = partial(prior.generate, projects=PROJECTS, build=records, replay=replay)
verify = partial(prior.verify, projects=PROJECTS)
verify_demo = partial(prior.verify_demo, generate_targets=generate)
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
