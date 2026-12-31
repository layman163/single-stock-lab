"""Isolated daily direction, cost and standardized target-weight ledger comparison."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily30 import PROJECTS, read, records

ORDERS = bt.ORDERS.with_name("batch30_orders.txt")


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

    # Import only the upstream constant and returns function from the package
    # facade and data loader. No cache, download or reporting dependencies.
    for mod, path, symbol in (
        ("tgtbt", "tgtbt/__init__.py", "TRADING_DAYS"),
        ("tgtbt.data", "tgtbt/data.py", "to_returns"),
    ):
        scope = types.ModuleType(mod)
        sys.modules[mod] = scope
        defs = [
            n
            for n in ast.parse(files[path]).body
            if (isinstance(n, ast.FunctionDef) and n.name == symbol)
            or (isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == symbol)
        ]
        if len(defs) != 1:
            raise ValueError(symbol)
        scope.pd = pd
        exec(compile(ast.Module(defs, type_ignores=[]), path, "exec"), vars(scope))  # noqa: S102
    costs = load("tgtbt.costs", "tgtbt/costs.py")
    load("tgtbt.engine", "tgtbt/engine.py")
    load("tgtbt.strategies.base", "tgtbt/strategies/base.py")
    trend = load("tgtbt.strategies.trend", "tgtbt/strategies/trend.py").TrendVolTarget
    load("strategies.base", "src/strategies/base.py")
    regime = load("strategies.regime", "src/strategies/regime.py").RegimeSwitchingStrategy
    portfolio = load("portfolio", "src/backtester/portfolio.py").Portfolio

    def upstream(owner, frame, stress=False):
        px = frame[["Close"]]
        if owner == "ijmh2":
            rule = trend()
            targets = rule.generate_weights(px)
            if stress:
                for bps in (0, 5, 200):
                    result = rule.backtest(px, costs.CostModel(per_side_bps=bps))
                    applied = targets.iloc[1:].shift().fillna(0)
                    expected = (
                        applied.Close * px.Close.pct_change().iloc[1:]
                        - applied.Close.diff().abs().fillna(0) * bps / 10000
                    )
                    if not targets.iloc[1:].equals(result.weights) or not np.allclose(
                        expected, result.net_returns, rtol=0, atol=1e-12
                    ):
                        raise ValueError("Trend cost attribution")
        else:
            targets = regime().generate_signals(px)
            if stress:
                for fee, slip in ((0, 0), (0.001, 0.0005), (0.02, 0.003)):
                    hist, _ = portfolio(commission=fee, slippage=slip).simulate(px, targets.copy())
                    if not targets.Close.equals(hist["Weight Close"]) or not np.allclose(
                        hist["Trading Cost"], hist.Turnover * (fee + slip), rtol=0, atol=1e-12
                    ):
                        raise ValueError("Regime cost attribution")
        return targets.Close.to_numpy()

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
            full = upstream(owner, df, True)
            for n in (257, 513, 768):
                stream = space["DailySignal"]()
                live = [
                    stream.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
                    for r in df.iloc[:n].itertuples()
                ]
                if not np.allclose(full[:n], live, rtol=0, atol=1e-10) or not np.array_equal(
                    full[:n], upstream(owner, df.iloc[:n])
                ):
                    raise ValueError((name, mode, n, np.flatnonzero(full[:n] != live)[:4]))

            if not ((full >= 0) & (full <= 1)).all():
                raise ValueError("invalid weight")
            orders = []
            cash, held, pending, prior = 100000.0, 0, 0, 0
            for w, o, c in zip(full, df.Open, df.Close, strict=True):
                if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                    cash -= pending * o + abs(pending) * o * 0.0005
                    held += pending
                pending = int((cash + held * c) * w / c) - held
                prior = c
                orders.append(pending)
            results[key][mode] = orders
    print(json.dumps(results))


def generate(roots):
    rules = {}
    files = {}
    for owner in PROJECTS:
        root = roots[owner]
        for r, row, logic in records(owner, root):
            rules[r["id"]] = (owner, r["name"], logic)
            for path in row["sourceFiles"]:
                if path.endswith(".py"):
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
