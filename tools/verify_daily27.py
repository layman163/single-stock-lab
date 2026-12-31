"""Check upstream Quant Tools positions, cost independence and standardized fills."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily27 import ENGINE, PROJECTS, SOURCE, read, records

ORDERS = bt.ORDERS.with_name("batch27_orders.txt")


def reference():
    confine()  # noqa: F821
    import ast
    import csv
    import inspect
    import io

    import numpy as np

    job = json.load(sys.stdin)
    source = {}
    exec(job["source"], source)  # noqa: S102
    # Use only the upstream return and commission calculation, excluding reporting imports.
    body = next(
        f
        for f in ast.parse(job["engine"]).body
        if isinstance(f, ast.FunctionDef) and f.name == "run_backtest"
    ).body
    first = next(
        i
        for i, x in enumerate(body)
        if isinstance(x, ast.Assign) and x.targets[0].id == "daily_returns"
    )
    last = next(
        i
        for i, x in enumerate(body)
        if isinstance(x, ast.Assign) and x.targets[0].id == "commission_costs"
    )
    costs = compile(ast.Module(body[first : last + 2], type_ignores=[]), "engine.py", "exec")
    results = {}
    for key, (name, logic) in job["rules"].items():
        fn = source[name]
        weighted = name == "volatility_targeting"
        if (
            set(inspect.signature(fn).parameters)
            != {
                "mean_reversion": {"close", "period", "z_entry", "z_exit"},
                "breakout": {"close", "volume", "period"},
                "volatility_targeting": {"close", "target_vol", "lookback"},
            }[name]
        ):
            raise ValueError("Unexpected signal input")
        space = {}
        exec(logic, space)  # noqa: S102
        results[key] = {}
        for mode, prices in job["markets"].items():
            bars = [
                tuple(float(r[k]) for k in ("Open", "High", "Low", "Close", "Volume"))
                for r in csv.DictReader(io.StringIO(prices))
            ]
            close = np.array([r[3] for r in bars])
            volume = np.array([r[4] for r in bars])

            def original(n, fn=fn, name=name, close=close, volume=volume):
                return fn(close[:n], volume=volume[:n]) if name == "breakout" else fn(close[:n])

            values = original(len(close))
            for n in (257, 513, 768):
                stream = space["DailySignal"]()
                live = [stream.step(None, *r) for r in bars[:n]]
                if not np.array_equal(values[:n], original(n)) or not np.allclose(
                    values[:n], live, atol=1e-10, rtol=0
                ):
                    raise ValueError((name, mode, n, "signal mismatch"))
            for fee in (0, 0.001, 0.02):
                env = {"np": np, "close": close, "positions": original(768), "commission": fee}
                exec(costs, env)  # noqa: S102
                expected = values[:-1] * np.diff(close) / close[:-1] - fee * abs(np.diff(values))
                if not np.array_equal(values, env["positions"]) or not np.allclose(
                    env["strategy_returns"], expected, atol=1e-12, rtol=0
                ):
                    raise ValueError("Position or cost mismatch")
            orders = []
            cash, held, pending, prior = 100000.0, 0, 0, 0
            for w, (o, _, _, c, _) in zip(values, bars, strict=True):
                if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                    cash -= pending * o + abs(pending) * o * 0.0005
                    held += pending
                pending = (int((cash + held * c) * w / c) if weighted else int(w)) - held
                prior = c
                orders.append(pending)
            results[key][mode] = orders
    print(json.dumps(results))


def generate(roots):
    (owner,) = PROJECTS
    root = roots[owner]
    rev = PROJECTS[owner][1]
    return bt.isolated(
        reference,
        {
            "markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES},
            "source": read(root, rev, SOURCE).decode(),
            "engine": read(root, rev, ENGINE).decode(),
            "rules": {r["id"]: (r["name"], logic) for r, _, logic in records(owner, root)},
        },
    )


def verify(data, proofs=None):
    return bt.verify(data, proofs, frameworks={"QuantTools"}, short_frameworks={"QuantTools"})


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
