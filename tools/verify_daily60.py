"""Check each Stock Daily output using only the corresponding input prefix."""

import argparse
import csv
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily60 import PROJECTS, read, records
from verify_ampyfin import compare
from verify_causal_ports import market, studio

ORDERS = bt.ORDERS.with_name("batch60_orders.txt")


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={v[-1] for v in PROJECTS.values()},
    )


def ledger(request, tape, *, framework, initial=100000):
    return bt.ledger(request, tape, initial=initial)


def reference():
    confine()  # noqa: F821
    import ast
    import io

    import pandas as pd

    job = json.load(sys.stdin)
    tree = ast.parse(job["source"])
    names = {
        "sma",
        "rsi_calc",
        "macd_hist_calc",
        "bollinger_calc",
        "rvol_calc",
        "_s1_rationale",
        job["name"],
    }
    tree.body = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in names]
    src = {}
    exec("import numpy as np\nimport pandas as pd\n" + ast.unparse(tree), src)  # noqa: S102
    rule = src[job["name"]]
    df = pd.read_csv(
        io.StringIO(job["prices"]), index_col="Date", parse_dates=True, converters={"Close": float}
    )
    scope = {}
    exec(job["logic"], scope)  # noqa: S102
    tape = None
    for n in (len(df), 257, 513):
        stream = scope["DailySignal"]()
        orders = []
        qty = pending = previous = 0
        cash = job["cash"]
        for i, (date, c) in enumerate(df.Close.iloc[:n].items()):
            state = rule(df.iloc[: i + 1])["signal"]
            if (state == "N/A") != (i + 1 < (30 if job["name"] == "s1_trend_signal" else 260)):
                raise ValueError("Warmup changed")
            target = {"LONG": 1, "FLAT": 0, "N/A": 0}[state]
            if target != stream.step(c, date.month):
                raise ValueError((job["name"], i, state))
            opening = df.Open.iloc[i]
            if pending <= 0 or cash >= max(previous, opening) * pending * 1.0005:
                cash -= pending * opening + abs(pending) * opening * 0.0005
                qty += pending
            pending = target - qty
            orders.append(pending)
            previous = c
        if tape is None:
            tape = orders
        elif tape[:n] != orders:
            raise ValueError("Order prefix changed")
    print(json.dumps(tape))


def generate(roots, demo=False):
    req = {"source": "demo", "years": 0, "action": "run", "fee": 0.05, "stake": 1}
    cases = {m: (market(m, 768)["prices"], 100000) for m in bt.MODES}
    if demo:
        catalog = {r["id"]: r for r in bt.oss_catalog.load()["entries"]}
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(("Date", "Open", "High", "Low", "Close", "Volume"))
        writer.writerows(studio.history(req)[1])
        cases = {str(c): (buf.getvalue(), c) for c in (10000, 100000)}
    items = [r for owner in PROJECTS for r in records(owner, roots[owner])]
    data = {r["id"]: {} for r, _, _ in items}

    def run(task):
        (r, row, logic), mode = task
        prices, cash = cases[mode]
        root = roots[r["owner"]]

        tape = bt.isolated(
            reference,
            {
                "source": read(root, r["revision"], r["path"]).decode(),
                "name": r["name"],
                "prices": prices,
                "cash": cash,
                "logic": logic,
            },
        )
        data[r["id"]][mode] = tape
        if demo:
            if catalog[r["id"]]["code"] != row["code"]:
                raise ValueError("Published code changed")
            expected = ledger({"prices": prices}, tape, framework=row["framework"], initial=cash)
            actual = studio.handle(
                {
                    **req,
                    "cash": cash,
                    "code": row["code"],
                    "entry": row["entry"],
                    "params": catalog[r["id"]]["params"],
                }
            )
            compare(expected, actual)
        print(r["name"], mode, len(tape), flush=True)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, [(i, m) for i in items for m in cases]))
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in PROJECTS:
        p.add_argument(name, type=Path)
    p.add_argument("proofs", type=Path)
    p.add_argument("--write", action="store_true")
    p.add_argument("--demo", action="store_true")
    args = p.parse_args()
    data = generate(vars(args))
    print(verify(data, args.proofs), "verified ledgers")
    if args.write:
        ORDERS.write_text(bt.encode(data))
    if ORDERS.read_text() != bt.encode(data):
        raise ValueError("Original tape changed")
    if args.demo:
        generate(vars(args), demo=True)
