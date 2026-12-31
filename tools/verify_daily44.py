"""Re-run Liang exposures, costs and independent daily ledgers."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path

import verify_daily39 as prior
from import_daily44 import PROJECTS, records

ledger = prior.ledger

bt = prior.bt
ORDERS = prior.ORDERS.with_name("batch44_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, source=""):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(source, mod.__dict__)  # noqa: S102
        return mod

    files = job["files"]
    load("streamlit")
    load("indicators", files["src/indicators.py"])
    load("position_sizing", files["src/position_sizing.py"])
    src = load("strategies", files[job["path"]])
    engine = load("backtest", files["src/backtest.py"])
    (key,) = [
        k for k, f in src.STRATEGY_REGISTRY.items() if f.__name__ == job["name"] + "_strategy"
    ]
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )
    df["Adj Close"] = df.Close
    full = None
    for n in (len(df), 257, 513):
        bars = df.iloc[:n].copy()
        ret = bars.Close.pct_change().fillna(0)
        bars["Market_Return"] = engine.clean_returns(bars.Close.pct_change())
        live = stream()
        weights = [
            live.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
            for r in bars.itertuples()
        ]
        for fee, slip in ((0, 0), (0.001, 0.002)):
            equity, target = engine.simulate_strategy(
                [bars], {"TEST": 1}, ["TEST"], key, 100000, 0, params={}, fee=fee, slippage=slip
            )
            np.testing.assert_array_equal(target, weights)
            w = pd.Series(weights, index=bars.index)
            net = w.shift().fillna(0) * ret - w.diff().abs().fillna(w.abs()) * (fee + slip)
            np.testing.assert_allclose(equity, 100000 * (1 + net).cumprod())
        if full is None:
            full = target.tolist()
        elif full[:n] != target.tolist():
            raise ValueError("Prefix mismatch")
    print(json.dumps(full))


def replay(payload):
    return bt.isolated(reference, payload)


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
