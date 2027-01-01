"""Verify both daily target models, including their different rebalance conventions."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path

import verify_daily39 as daily
import verify_daily45 as lab
from import_daily46 import PROJECTS, Q, records

bt = lab.bt
ORDERS = lab.ORDERS.with_name("batch46_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, code=""):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(code, mod.__dict__)  # noqa: S102
        return mod

    load("backtest")
    engine = load("backtest.engine", job["files"]["backtest/engine.py"])
    original = getattr(load("original", job["files"][job["path"]]), job["name"])
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    ).rename(columns=str.lower)
    full = None
    for n in (len(df), 257, 513):
        frame = df.iloc[:n].copy()
        live = stream()
        w = [
            live.step(r.Index.date(), r.open, r.high, r.low, r.close, r.volume)
            for r in frame.itertuples()
        ]
        target = original(frame.copy())
        np.testing.assert_array_equal(w, target)
        if full is None:
            full = target.tolist()
        elif full[:n] != w:
            raise ValueError("prefix drift")
        held = np.array([0.0] + w[:-1])
        turn = np.abs(np.diff(held, prepend=0.0))
        for fee, slip in [(10.0, 5.0), (0.0, 0.0)]:
            actual = engine.run(frame, target, fee_bps=fee, slip_bps=slip)
            ret = held * frame.close.pct_change().fillna(0).to_numpy() - turn * (fee + slip) / 10000
            np.testing.assert_allclose(
                actual[["held", "turnover", "ret", "equity"]],
                np.column_stack([held, turn, ret, np.cumprod(1 + ret)]),
                atol=1e-12,
                rtol=1e-12,
            )
    print(json.dumps(full))


def replay(payload):
    return (
        bt.isolated(reference, payload)
        if payload["path"].startswith("strategies/")
        else lab.replay(payload)
    )


def account_for(row):
    return daily.account if row["framework"] == PROJECTS[Q][-1] else lab.account


def ledger(req, tape, row):
    return daily.ledger(req, tape) if account_for(row) == daily.account else lab.ledger(req, tape)


generate = partial(daily.generate, projects=PROJECTS, build=records, replay=replay)
verify = partial(lab.verify, projects=PROJECTS, ledger_for=ledger)
verify_demo = partial(lab.verify_demo, generate_targets=generate, account_for=account_for)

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
