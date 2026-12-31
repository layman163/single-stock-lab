"""Replay pinned pandas functions and compare daily targets and cash ledgers."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_pandas21 import PROJECTS, RULES, read, records

ORDERS = bt.ORDERS.with_name("batch21_orders.txt")


def reference():
    confine()  # noqa: F821
    import io

    import pandas as pd

    job = json.load(sys.stdin)
    upstream = {}
    exec(job["indicators"], upstream)  # noqa: S102
    exec(  # noqa: S102
        job["strategies"].replace(
            "from src.indicators import add_exponential_moving_average, add_required_indicators", ""
        ),
        upstream,
    )
    results = {}
    for key, (name, col, logic) in job["rules"].items():
        space = {}
        exec(logic, space)  # noqa: S102
        results[key] = {}
        for mode, prices in job["markets"].items():
            frame = pd.read_csv(io.StringIO(prices), converters={"Close": float, "Open": float})
            frame.columns = frame.columns.str.lower()
            adapter = space["DailySignal"]()
            weights = [adapter.step(None, 0, 0, 0, c, 0) for c in frame.close]
            for n in (768, 257, 513):
                original = upstream["generate_" + name + "_signals"](frame.iloc[:n])[
                    col + "_position"
                ].tolist()
                if weights[:n] != original:
                    raise ValueError((name, mode, n, "weight mismatch"))
            cash, shares, pending, prev = 100000.0, 0, 0, 0
            orders = []
            for o, c, w in zip(frame.open, frame.close, weights, strict=True):
                if pending and (pending < 0 or cash >= pending * max(prev, o) * 1.0005):
                    cash -= pending * o + abs(pending) * o * 0.0005
                    shares += pending
                pending = int(cash / c) if w and not shares else -shares if not w else 0
                orders.append(pending)
                prev = c
            results[key][mode] = orders
    print(json.dumps(results))


def generate(roots):
    (owner,) = PROJECTS
    root = roots[owner]
    commit = PROJECTS[owner][1]
    return bt.isolated(
        reference,
        {
            "markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES},
            "rules": {
                rec["id"]: (rec["name"], RULES[rec["name"]][0], logic)
                for rec, row, logic in records(owner, root)
            },
            "strategies": read(root, commit, "src/strategies.py").decode(),
            "indicators": read(root, commit, "src/indicators.py").decode(),
        },
    )


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={v[-1] for v in PROJECTS.values()},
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
