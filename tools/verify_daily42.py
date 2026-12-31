"""Re-run QuantSim weights, StocksX upstream scoring and independent daily ledgers."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path

import verify_daily39 as prior
from import_daily42 import PROJECTS, records

ledger = prior.ledger

bt = prior.bt
ORDERS = prior.ORDERS.with_name("batch42_orders.txt")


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
    load("quant")
    load("quant.core").indicators = load("quant.core.indicators", files["quant/core/indicators.py"])
    load("quant.strategies")
    base = load("quant.strategies.base", files["quant/strategies/base.py"])
    load("quant.strategies.registry", files["quant/strategies/registry.py"])
    cls = getattr(load("original", files[job["path"]]), job["name"])
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    ).rename(columns=str.lower)
    full = None
    for n in (len(df), 257, 513):
        bars = df.iloc[:n].copy()
        live = stream()
        weights = [
            live.step(r.Index.date(), r.open, r.high, r.low, r.close, r.volume)
            for r in bars.itertuples()
        ]
        for capital in (10000, 100000):
            ctx = base.StrategyContext("TEST", "1d", bars.copy(), {"initial_capital": capital})
            target = cls().generate_signals(bars.copy(), ctx).target_weight.tolist()
            np.testing.assert_array_equal(target, weights)
        if full is None:
            full = target
        elif full[:n] != target:
            raise ValueError("Prefix mismatch")
    if not all(-1 <= x <= 1 for x in full):
        raise ValueError("Invalid exposure")
    print(json.dumps(full))


def replay(payload):
    if payload["path"].startswith("alpha/"):
        return bt.isolated(reference, payload, with_pydantic=True)
    return bt.isolated(prior.reference, payload)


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
