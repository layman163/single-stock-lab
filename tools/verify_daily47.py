"""Check daily targets and cost calculations, including pre-lagged exposure."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path

import verify_daily39 as daily
import verify_daily45 as lab
import verify_daily46 as prior
from import_daily47 import OWNER, PROJECTS, records

bt = lab.bt
ORDERS = lab.ORDERS.with_name("batch47_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types
    from unittest.mock import patch

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, path):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(job["files"][path], mod.__dict__)  # noqa: S102
        return mod

    original = getattr(load("signals", job["path"]), job["name"])
    engine = load("engine", "quantlab/backtest.py")
    scope = {"np": np}
    exec(job["logic"], scope)  # noqa: S102
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    ).rename(columns=str.lower)
    full = None
    shift = pd.Series.shift
    for n in (len(df), 257, 513):
        frame = df.iloc[:n].copy()
        live = scope["DailySignal"]()
        weights = [
            live.step(r.Index.date(), r.open, r.high, r.low, r.close, r.volume)
            for r in frame.itertuples()
        ]
        observed = []

        # Observe the input to the final shift(1) without changing its output.
        def record(series, *args, **kw):
            observed.append(series.copy())  # noqa: B023
            return shift(series, *args, **kw)

        with patch.object(pd.Series, "shift", record):
            held = original(frame.close.copy())
        raw = observed[-1].fillna(0.0)
        np.testing.assert_array_equal(held, raw.shift(1).fillna(0))
        np.testing.assert_allclose(raw, weights, atol=1e-12, rtol=0)
        if full is None:
            full = raw.tolist()
        else:
            np.testing.assert_array_equal(full[:n], raw)
        risky = frame.close.pct_change()
        safe = pd.Series(0.0001, index=frame.index)
        for fee in (0.001, 0.0):
            net = engine.run(held, risky, safe, cost_per_switch=fee)
            target = held.iloc[1:]
            want = (
                target * risky.iloc[1:]
                + (1 - target) * safe.iloc[1:]
                - target.diff().abs().fillna(0) * fee
            )
            np.testing.assert_allclose(net, want, rtol=0, atol=1e-12)
            np.testing.assert_array_equal(original(frame.close.copy()), held)
    print(json.dumps(full))


def replay(payload):
    return (
        bt.isolated(reference, payload)
        if payload["path"].startswith("quantlab/")
        else prior.replay(payload)
    )


def account_for(row):
    return lab.account if row["framework"] == PROJECTS[OWNER][-1] else daily.account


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
