"""Replay pinned pandas functions and compare daily targets and cash ledgers."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_stockforge import MODULES, PROJECTS, read, records

ORDERS = bt.ORDERS.with_name("batch24_orders.txt")


def reference():
    confine()  # noqa: F821
    import ast
    import io
    from types import SimpleNamespace

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)
    constants = {}
    for node in ast.parse(job["config"]).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in {
            "ADX_RANGE",
            "ADX_TREND",
            "VOL_CAP",
            "SHORT_WINDOW",
            "LONG_WINDOW",
            "SMA_ADX_MIN",
            "SMA_MIN_GAP_ATR",
        }:
            constants[node.targets[0].id] = ast.literal_eval(node.value)
    env = {"np": np, "pd": pd, "config": SimpleNamespace(**constants)}
    for module, source in job["modules"]:
        tree = ast.parse(source)
        tree.body = [
            n
            for n in tree.body
            if isinstance(n, ast.FunctionDef)
            or (
                isinstance(n, ast.Assign)
                and getattr(n.targets[0], "id", "") in {"NAME", "REGIMES", "ALL_STRATEGIES"}
            )
        ]
        scope = env.copy()
        exec(compile(tree, module, "exec"), scope)  # noqa: S102
        env[module] = SimpleNamespace(**scope)
        if module in ("indicators", "regime", "selector"):
            env.update({n.name: scope[n.name] for n in tree.body if isinstance(n, ast.FunctionDef)})
    results = {}
    for key, (name, logic) in job["rules"].items():
        space = {}
        exec(logic, space)  # noqa: S102
        results[key] = {}
        for mode, prices in job["markets"].items():
            frame = pd.read_csv(
                io.StringIO(prices),
                index_col="Date",
                parse_dates=True,
                converters={k: float for k in ("Close", "Open", "High", "Low", "Volume")},
            )
            frame.columns = frame.columns.str.lower()
            adapter = space["DailySignal"]()
            weights = [
                adapter.step(None, r.open, r.high, r.low, r.close, r.volume)
                for r in frame.itertuples()
            ]
            original = None
            for n in (768, 257, 513):
                values = getattr(env["registry"], name)(frame.iloc[:n])["signal"].tolist()
                if original is None:
                    original = values
                for seq in (weights, original):
                    if not np.allclose(seq[:n], values, atol=1e-10, rtol=0):
                        raise ValueError((name, mode, n, "weight mismatch"))
            cash, shares, pending, prev = 100000.0, 0, 0, 0
            orders = []
            for o, c, w in zip(frame.open, frame.close, original, strict=True):
                if pending and (pending < 0 or cash >= pending * max(prev, o) * 1.0005):
                    cash -= pending * o + abs(pending) * o * 0.0005
                    shares += pending
                pending = int((cash + shares * c) * w / c) - shares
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
            "rules": {rec["id"]: (rec["name"], logic) for rec, row, logic in records(owner, root)},
            "config": read(root, commit, "config.py").decode(),
            "modules": [(m, read(root, commit, f"strategies/{m}.py").decode()) for m in MODULES],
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
