"""Isolated daily direction, cost and standardized one-share ledger comparison."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily29 import PROJECTS, read, records

ORDERS = bt.ORDERS.with_name("batch29_orders.txt")


def reference():
    confine()  # noqa: F821
    import ast
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)
    files = job["files"]

    def load(name, path):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(files[path], mod.__dict__)  # noqa: S102
        return mod

    def function(path, name):
        return next(
            n
            for n in ast.parse(files[path]).body
            if isinstance(n, ast.FunctionDef) and n.name == name
        )

    load("engine.risk", "engine/risk.py")
    back = load("engine.backtest", "engine/backtest.py").Backtest
    qa = {
        n: load("strategies." + n, "strategies/" + n + ".py")
        for n in ("trend_join", "donchian", "factor")
    }

    load("stratpy.utils", "src/stratpy/utils.py")
    load("stratpy.indicators", "src/stratpy/indicators.py")
    strat = load("stratpy.strategies", "src/stratpy/strategies.py")
    # Include only source return calculations, excluding plotting/reporting.
    body = function("src/stratpy/backtest.py", "runstrat").body
    returns = compile(
        ast.Module(
            [
                n
                for n in body
                if isinstance(n, ast.Assign)
                and isinstance(n.targets[0], ast.Subscript)
                and ast.unparse(n.targets[0]) in ("df['Market_Returns']", "df['Strategy_Returns']")
            ],
            type_ignores=[],
        ),
        "runstrat",
        "exec",
    )

    modules = {
        m: load("falsify." + m, "falsify/" + m.replace(".", "/") + ".py")
        for m in (
            "core.types",
            "core.conventions",
            "features",
            "strategies.base",
            "strategies.momentum",
            "costs",
        )
    }
    # Replay original vector arithmetic up to Result, omitting the external trial ledger.
    warmup = function("falsify/core/event.py", "warmup_start")
    vector = function("falsify/core/vectorized.py", "run_vectorized")
    if ast.unparse(vector.body[-2]).split("(")[0] != "record_trial":
        raise ValueError("Unexpected ledger call")
    del vector.body[-2]
    scope = {**vars(modules["core.types"]), **vars(modules["core.conventions"]), "np": np}
    exec(  # noqa: S102
        compile(
            ast.Module(
                [*ast.parse("from __future__ import annotations").body, warmup, vector],
                type_ignores=[],
            ),
            "vector",
            "exec",
        ),
        scope,
    )

    def upstream(owner, name, frame):
        if owner == "xozai":
            sig = (
                qa["factor"].spy_factor_signal(frame)
                if name == "spy_factor_signal"
                else qa[name].generate_signals(frame)["signal"]
            )
            position = sig.shift(1).fillna(0)
            for fee, slip in ((0.0005, 0.001), (0, 0), (0.02, 0.003)):
                run = back(frame, sig, {}, commission_pct=fee, slippage_pct=slip)
                outcome = run.run()
                expected = position * frame.Close.pct_change().fillna(0) - (
                    position.diff().abs() > 0
                ) * (fee + slip)
                if not run.signal.equals(sig) or not np.allclose(
                    outcome.returns, expected, atol=1e-12, rtol=0
                ):
                    raise ValueError("QuantApp cost attribution")
            return sig.to_numpy()
        if owner == "quantbirrd":
            df = strat.BollingerBreakout().generate_signals(frame)
            original = df.Signal.copy()
            exec(returns, {"df": df, "column": "Close"})  # noqa: S102
            if not original.equals(df.Signal) or not df.Strategy_Returns.equals(
                original.shift(1) * frame.Close.pct_change()
            ):
                raise ValueError("StratPy return attribution")
            return original.to_numpy()
        bars = modules["core.types"].Bars(
            frame.index.to_numpy(),
            *(frame[k].to_numpy() for k in ["Open", "High", "Low", "Close", "Volume"]),
            "raw",
        )
        rule = modules["strategies.momentum"].TimeSeriesMomentum()
        sig = rule.signals(bars)
        for fee in (0, 5, 200):
            costs = modules["costs"].CostModel(commission_bps=fee)
            result = scope["run_vectorized"](bars, rule, costs, 100000.0, ledger=None)
            if not np.array_equal(result.weights, sig[253:-2]) or not np.allclose(
                result.costs[1:], abs(np.diff(result.weights)) * result.equity[:-1] * fee / 10000
            ):
                raise ValueError("Falsify timing or costs")
        if not np.isnan(sig[:253]).all() or not np.isfinite(sig[253:]).all():
            raise ValueError("Falsify warmup")
        return np.nan_to_num(sig)

    results = {}
    for key, (owner, name, logic) in job["rules"].items():
        space = {}
        exec(logic, space)  # noqa: S102
        results[key] = {}
        for mode, prices in job["markets"].items():
            df = pd.read_csv(
                io.StringIO(prices),
                index_col="Date",
                parse_dates=["Date"],
                converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
            )
            full = upstream(owner, name, df)
            for n in (257, 513, 768):
                stream = space["DailySignal"]()
                live = [
                    stream.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
                    for r in df.iloc[:n].itertuples()
                ]
                if not np.array_equal(full[:n], live) or not np.array_equal(
                    full[:n], upstream(owner, name, df.iloc[:n])
                ):
                    raise ValueError((name, mode, n, np.flatnonzero(full[:n] != live)[:4]))
            if not set(full) <= {-1, 0, 1}:
                raise ValueError("Not a unit direction")
            results[key][mode] = np.diff(full, prepend=0).astype(int).tolist()
    print(json.dumps(results))


def generate(roots):
    rules = {}
    files = {}
    for owner in PROJECTS:
        root = roots[owner]
        for r, row, logic in records(owner, root):
            rules[r["id"]] = (owner, r["name"], logic)
            for path in row["sourceFiles"]:
                if path.endswith(".py") and path != "app.py":
                    files[path] = read(root, r["revision"], path).decode()
    return bt.isolated(
        reference,
        {
            "markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES},
            "rules": rules,
            "files": files,
        },
    )


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={r[-1] for r in PROJECTS.values()},
        short_frameworks={"StratPy", "Falsify"},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        parser.add_argument(owner, type=Path)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = generate(vars(args))
    print(verify(data, args.proofs), "verified ledgers")
    if args.write:
        ORDERS.write_text(bt.encode(data))
    elif ORDERS.read_text() != bt.encode(data):
        raise ValueError("Source orders differ")
