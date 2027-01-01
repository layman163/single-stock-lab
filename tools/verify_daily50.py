"""Compare original signals, one-column target holdings and costs inside isolation."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path

import verify_daily39 as daily
import verify_daily45 as lab
from import_daily50 import PROJECTS, records

bt = lab.bt
ORDERS = lab.ORDERS.with_name("batch50_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, path):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(job["files"][path], mod.__dict__)  # noqa: S102
        return mod

    base = "src/technical_analysis/"
    load("technical_analysis.indicators", base + "indicators/vwap.py")
    model = load("evaluation", base + "evaluation/backtest.py")
    rules = load("signals", job["path"])
    scope = {"np": np}
    exec(job["logic"], scope)  # noqa: S102
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )
    full = None
    for n in (len(df), 257, 513):
        frame = df.iloc[:n].copy()
        live = scope["DailySignal"]()
        weights = [
            live.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
            for r in frame.itertuples()
        ]
        raw = rules.generate_signals(frame)["signal"].to_numpy()
        np.testing.assert_array_equal(raw, weights)
        if full is None:
            full = raw.tolist()
        else:
            np.testing.assert_array_equal(full[:n], raw)
        prices = frame[["Close"]]
        targets = pd.DataFrame({"Close": raw}, index=frame.index)
        held = np.r_[0, raw[:-1]]
        gross = held * prices.Close.pct_change(fill_method=None).fillna(0).to_numpy()
        for rate in (0.001, 0):
            result = model.run_backtest(prices, targets, transaction_cost_rate=rate)
            np.testing.assert_array_equal(result["positions"]["Close"], held)
            costs = np.abs(np.diff(held, prepend=0)) * rate
            np.testing.assert_allclose(result["transaction_costs"], costs, rtol=0, atol=1e-12)
            np.testing.assert_allclose(
                result["equity_curve"],
                100000 * np.cumprod(1 + gross - costs),
                rtol=1e-12,
                atol=1e-8,
            )
            np.testing.assert_array_equal(rules.generate_signals(frame)["signal"], raw)
    print(json.dumps(full))


def replay(payload):
    return bt.isolated(reference, payload)


ledger = daily.ledger
generate = partial(daily.generate, projects=PROJECTS, build=records, replay=replay)
verify = partial(daily.verify, projects=PROJECTS)
verify_demo = partial(
    lab.verify_demo, generate_targets=generate, account_for=lambda row: daily.account
)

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
