"""Isolated daily direction, cost and standardized daily ledger comparison."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily32 import OWNER, PROJECTS, ROOT, read, records

ORDERS = bt.ORDERS.with_name("batch32_orders.txt")


def reference():
    confine()  # noqa: F821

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

    root = job["root"]
    load("quant_portfolio.strategies.base", root + "strategies/base.py")
    load("quant_portfolio.backtesting.metrics", root + "backtesting/metrics.py")
    engine = load("quant_portfolio.backtesting.engine", root + "backtesting/engine.py").Backtester
    frames = {
        mode: pd.read_csv(
            io.StringIO(prices),
            index_col="Date",
            parse_dates=["Date"],
            converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
        ).rename(columns=str.lower)
        for mode, prices in job["markets"].items()
    }

    def original(cls, frame, stress):
        raw = cls().generate_signals(frame.copy()).signal
        if not raw.index.equals(frame.index) or not set(raw) <= {-1, 0, 1}:
            raise ValueError("Unexpected signal")
        held = raw.shift(1).fillna(0.0)
        # Use Backtester.run, which sets zero exposure on zero signals.
        scenarios = [(0.001, 0.0005), (0.0, 0.0), (0.02, 0.003)] if stress else [(0.001, 0.0005)]
        for fee, slip in scenarios:
            run = (
                engine(cls())
                if (fee, slip) == (0.001, 0.0005)
                else engine(cls(), commission=fee, slippage=slip)
            )
            result = run.run(frame.copy())
            expected = held * frame.close.pct_change().fillna(0.0) - held.diff().abs().fillna(
                0.0
            ) * (fee + slip)
            if (
                not held.equals(result.positions.position)
                or not np.allclose(expected, result.returns, atol=1e-12, rtol=0)
                or not np.allclose(
                    result.equity_curve, 1_000_000 * (1 + expected).cumprod(), atol=1e-6, rtol=0
                )
            ):
                raise ValueError((cls.__name__, "cost or timing mismatch"))
        return raw.to_numpy()

    results = {}
    for key, (name, path, logic) in job["rules"].items():
        cls = getattr(load("quant_portfolio.strategies." + name, path), name)
        space = {}
        exec(logic, space)  # noqa: S102
        results[key] = {}
        for mode, frame in frames.items():
            full = original(cls, frame, True)
            for n in (257, 513, len(frame)):
                df = frame.iloc[:n]
                stream = space["DailySignal"]()
                live = [
                    stream.step(r.Index.date(), r.open, r.high, r.low, r.close, r.volume)
                    for r in df.itertuples()
                ]
                if not np.array_equal(full[:n], live) or (
                    n < len(frame) and not np.array_equal(full[:n], original(cls, df, False))
                ):
                    raise ValueError((name, mode, n, np.flatnonzero(full[:n] != live)[:5]))
            results[key][mode] = np.diff(full, prepend=0).astype(int).tolist()
    print(json.dumps(results))


def generate(roots):
    root = roots[OWNER]
    markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    rules = {}
    files = {}
    for r, row, logic in records(OWNER, root):
        rules[r["id"]] = (r["name"], row["path"], logic)
        for path in row["sourceFiles"]:
            if path.endswith(".py") and path not in files:
                files[path] = read(root, r["revision"], path).decode()
    return bt.isolated(
        reference, {"root": ROOT, "markets": markets, "rules": rules, "files": files}
    )


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={r[-1] for r in PROJECTS.values()},
        short_frameworks={"Xiao"},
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
