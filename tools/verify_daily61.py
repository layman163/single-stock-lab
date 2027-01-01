"""Run pinned Swing Agent weight strategies and audit both original and zero fee schedules."""

import argparse
import csv
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily61 import MODULES, PROJECTS, read, records
from verify_ampyfin import compare
from verify_causal_ports import market, studio

ORDERS = bt.ORDERS.with_name("batch61_orders.txt")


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
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, code):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(code, mod.__dict__)  # noqa: S102
        return mod

    import ast
    import os

    os.environ["TRADEBOT_OFFLINE"] = "1"
    for name in ("tradebot", "tradebot.strategies", "tradebot.backtest"):
        load(name, "").__path__ = []
    for name, code in job["modules"].items():
        tree = ast.parse(code)
        # Omit unused fetcher/config/market universe imports. Preserve original
        # offline branch, default classes, indicators and portfolio loop.
        tree.body = [
            node
            for node in tree.body
            if not (
                isinstance(node, ast.ImportFrom)
                and node.level == 2
                and node.module in {"config", "earnings", "universe"}
            )
        ]
        load(name, compile(tree, name, "exec"))
    engine = sys.modules["tradebot.backtest.engine"]
    cls = getattr(sys.modules["tradebot.strategies." + job["module"]], job["name"])
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    ).rename(columns=str.lower)

    def check(a, b):
        if not np.allclose(a, b, rtol=1e-12, atol=1e-10):
            raise ValueError("Weight or cost mismatch")

    scope = {}
    exec(job["logic"], scope)  # noqa: S102
    full = None
    for n in (len(df), 257, 513):
        frame = df.iloc[:n].copy()
        stream = scope["DailySignal"]()
        live = [
            stream.step(*bar)
            for bar in frame[["high", "low", "close", "volume"]].itertuples(index=False, name=None)
        ]
        for rate in (2, 0):
            result = engine.run_backtest(
                {"X": frame.copy()},
                cls(),
                initial_cash=job["cash"],
                **({} if rate else {"slippage_bps": 0}),
            )
            w = result.signals["X"].to_numpy()
            if full is None:
                full = w.copy()
            if not np.array_equal(full[:n], w) or not np.array_equal(live, w):
                i = np.flatnonzero((w != full[:n]) | (w != live))[0]
                raise ValueError((job["name"], n, i, w[i], live[i]))
            held = np.r_[0, w[:-2]]
            turnover = abs(np.diff(held, prepend=0))
            opens = frame.open.to_numpy()
            net = held * (opens[1:] / opens[:-1] - 1) - turnover * rate / 10000
            check(result.weights["X"], held)
            check(result.turnover, turnover)
            check(result.returns, net)
            check(result.equity, job["cash"] * np.cumprod(1 + net))
            changes = np.diff(held, prepend=0)
            entries = np.flatnonzero(changes > 0)
            exits = np.flatnonzero(changes < 0)
            if len(result.trades) != len(entries):
                raise ValueError("Trade count")
            for j, trade in enumerate(result.trades.itertuples()):
                if (
                    trade.entry_px != opens[entries[j]]
                    or trade.entry_time != frame.index[entries[j]]
                ):
                    raise ValueError("Entry")
                if j < len(exits):
                    if (
                        trade.open
                        or trade.exit_px != opens[exits[j]]
                        or trade.exit_time != frame.index[exits[j]]
                    ):
                        raise ValueError("Exit")
                elif (
                    not trade.open
                    or trade.exit_px != frame.close.iloc[-2]
                    or trade.exit_time != frame.index[-2]
                ):
                    raise ValueError("Open mark")
        close = frame.close.to_numpy()
        cash = job["cash"]
        qty = pending = prior = 0
        orders = []
        for weight, adapted, o, c in zip(w, live, frame.open, close, strict=True):
            if pending < 0 or cash >= max(prior, o) * pending * 1.0005:
                cash -= pending * o + abs(pending) * o * 0.0005
                qty += pending
            wealth = cash + qty * c
            pending = int(wealth * weight / c) - qty
            if pending != int(wealth * adapted / c) - qty:
                raise ValueError("Share boundary")
            orders.append(pending)
            prior = c
        if n == len(df):
            tape = orders
        elif orders != tape[:n]:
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
                "modules": {
                    k: read(root, r["revision"], k.replace(".", "/") + ".py").decode()
                    for k in MODULES
                },
                "module": Path(r["path"]).stem,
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
