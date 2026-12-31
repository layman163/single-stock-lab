"""Isolated daily direction, cost and standardized daily ledger comparison."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily31 import PROJECTS, read, records

ORDERS = bt.ORDERS.with_name("batch31_orders.txt")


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

    group = job["group"]

    def extract(path, name, scope):
        nodes = [
            n
            for n in ast.parse(files[path]).body
            if isinstance(n, ast.FunctionDef) and n.name == name
        ]
        if len(nodes) != 1:
            raise ValueError(name)
        exec(compile(ast.Module(nodes, type_ignores=[]), path, "exec"), scope)  # noqa: S102
        return scope[name]

    if group == "Monagan":
        for mod in ("instruments", "portfolio", "strategy", "engine", "extra_strategies"):
            load("backtester." + mod, "src/backtester/" + mod + ".py")
        engine = sys.modules["backtester.engine"].BacktestEngine
        strategies = sys.modules["backtester.extra_strategies"]

        def original_orders(name, frame, commission):
            bars = [
                types.SimpleNamespace(
                    timestamp=i,
                    symbol="X",
                    open=r.Open,
                    high=r.High,
                    low=r.Low,
                    close=r.Close,
                    volume=r.Volume,
                )
                for i, r in enumerate(frame.itertuples())
            ]
            run = engine(bars, getattr(strategies, name)(), 100000, commission=commission)
            orders = [0] * len(frame)
            queue = run._queue_order

            def record(order, timestamp):
                if (
                    orders[timestamp]
                    or abs(order["quantity"]) != 100
                    or order.get("order_type", "market") != "market"
                ):
                    raise ValueError(order)
                orders[timestamp] = order["quantity"]
                queue(order, timestamp)

            run._queue_order = record
            account = run.run()
            if run.n_rejected:
                raise ValueError("Unexpected original rejection")
            expected = [
                (i + 1, q, bars[i + 1].open, commission) for i, q in enumerate(orders[:-1]) if q
            ]
            if expected != [
                (r["timestamp"], r["quantity"], r["fill_price"], r["commission"])
                for r in account.trade_log
            ]:
                raise ValueError("Source fills")
            return np.cumsum(orders)

    elif group == "HuyQuant":
        for mod in ("atr", "stops"):
            load("src.risk." + mod, "src/risk/" + mod + ".py")
        risk = types.ModuleType("src.risk")
        risk.__package__ = "src.risk"
        sys.modules["src.risk"] = risk
        exec(files["src/risk/__init__.py"], vars(risk))  # noqa: S102
        engine = load("src.backtest.engine", "src/backtest/engine.py").BacktestEngine
        scope = {"pd": pd}
        for mod in (
            "rsi",
            "momentum",
            "mean_reversion",
            "naive_combination",
            "regime_aware_combination",
        ):
            scope.update(vars(load("src.features." + mod, "src/features/" + mod + ".py")))
        build = extract("notebooks/03_03_cost_analysis.py", "build_all_signals", scope)
    else:
        cfg = types.ModuleType("stocktrend.config")
        sys.modules["stocktrend.config"] = cfg
        nodes = [
            n
            for n in ast.parse(files["src/stocktrend/config.py"]).body
            if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "TRADING_DAYS_PER_YEAR"
        ]
        exec(compile(ast.Module(nodes, type_ignores=[]), "config", "exec"), vars(cfg))  # noqa: S102
        for mod in ("indicators", "signals", "backtest"):
            load("stocktrend." + mod, "src/stocktrend/" + mod + ".py")

    cache = {}

    def upstream(mode, name, frame):
        if group == "Monagan":
            targets = original_orders(name, frame, 0.0)
            if len(frame) == 768 and not np.array_equal(targets, original_orders(name, frame, 5.0)):
                raise ValueError("Original cost dependence")
            return targets
        if group == "HuyQuant":
            df = frame.rename(columns=str.lower)
            key = (mode, len(df))
            if key not in cache:
                cache[key] = build(df)
            raw = cache[key][name]
            # Require exactly the original warm-up, including truncated runs.
            warmup = 199 if name == "RegimeV1" else 49
            if not np.array_equal(raw.isna(), np.arange(len(df)) < warmup):
                raise ValueError("Unexpected missing signal")
            held = raw.shift(1).fillna(0.0)
            for fee, slip, borrow in ((0, 0, 0), (0.001, 0.0005, 0.03)):
                result = engine(
                    commission=fee,
                    slippage=slip,
                    borrow_rate=borrow,
                    nan_warning_threshold=warmup / len(df),
                ).run(df, raw.copy())
                expected = (
                    held.diff().abs().fillna(0.0) * (fee + slip)
                    + (-held).clip(lower=0) * borrow / 252
                )
                if not held.equals(result.position) or not np.allclose(
                    result.transaction_cost + result.borrow_cost, expected, atol=1e-12, rtol=0
                ):
                    raise ValueError("Huy cost attribution")
            return raw.fillna(0.0).to_numpy()
        raw = sys.modules["stocktrend.signals"].positions_for(name, frame.Close)
        held = raw.shift(1).fillna(0.0)
        for bps in (0, 10, 200):
            result = sys.modules["stocktrend.backtest"].run_backtest(
                frame.Close, raw.copy(), cost_bps=bps
            )
            expected = (
                held * frame.Close.pct_change().fillna(0)
                - held.diff().abs().fillna(0) * bps / 10000
            )
            if not held.equals(result.positions) or not np.allclose(
                result.returns, expected, atol=1e-12, rtol=0
            ):
                raise ValueError("Voleti cost attribution")
        return raw.to_numpy()

    results = {}
    for key, (name, logic) in job["rules"].items():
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
            full = upstream(mode, name, df)
            for n in (257, 513, 768):
                stream = space["DailySignal"]()
                live = [
                    stream.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
                    for r in df.iloc[:n].itertuples()
                ]
                if not np.array_equal(full[:n], live) or not np.array_equal(
                    full[:n], upstream(mode, name, df.iloc[:n])
                ):
                    raise ValueError((name, mode, n, np.flatnonzero(full[:n] != live)[:4]))
            allowed = {"Monagan": {0, 100}, "HuyQuant": {-1, 0, 1}, "Voleti": {0, 1}}
            if not set(full) <= allowed[group]:
                raise ValueError(name)
            results[key][mode] = np.diff(full, prepend=0).astype(int).tolist()
    print(json.dumps(results))


def generate(roots):
    markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    data = {}
    for owner in PROJECTS:
        group = PROJECTS[owner][-1]
        files = {}
        rules = {}
        for r, row, logic in records(owner, roots[owner]):
            rules[r["id"]] = (r["name"], logic)
            for path in row["sourceFiles"]:
                if path.endswith(".py") and path not in files:
                    files[path] = read(roots[owner], r["revision"], path).decode()
        data.update(
            bt.isolated(
                reference, {"group": group, "markets": markets, "files": files, "rules": rules}
            )
        )
    return data


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={r[-1] for r in PROJECTS.values()},
        short_frameworks={"HuyQuant"},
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
