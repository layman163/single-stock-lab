"""Check MingCe source signals, costs, cash, share orders and standard next-open ledgers."""

import argparse
import csv
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily43 import BASE, PROJECTS, records
from import_daily_bt import read as bt_source
from verify_ampyfin import compare
from verify_causal_ports import studio

ORDERS = bt.ORDERS.with_name("batch43_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types

    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, code=""):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(code, mod.__dict__)  # noqa: S102
        return mod

    # Only run(), never the batch error logger, data access or optimizer.
    load("loguru").logger = None
    load("qlib_vnpy_platform")
    load("qlib_vnpy_platform.core")
    mod = load("qlib_vnpy_platform.core.strategies", job["source"])
    engine = load("original", job["engine"]).BacktestEngine
    stream = load("stream", job["logic"]).DailySignal
    (key,) = [k for k, v in mod.STRATEGY_REGISTRY.items() if v.__name__ == job["name"]]
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    ).rename(columns=str.lower)
    full = None
    for n in (len(df), 257, 513):
        frame = df.iloc[:n].copy()
        initial = job["cash"]
        strategy = mod.get_strategy(key)
        signals = strategy.generate_signals(frame.copy()).signal.tolist()
        result = engine(initial_capital=initial).run(frame.copy(), mod.get_strategy(key))
        trades = {t["date"]: t for t in result["trades"]}
        if len(trades) != len(result["trades"]):
            raise ValueError("Unexpected repeated date")
        live = stream()
        orders = []
        book = []
        for bar, event, day in zip(
            frame.itertuples(), signals, result["equity_curve"], strict=True
        ):
            q = live.order(initial, bar.date, bar.open, bar.high, bar.low, bar.close, bar.volume)
            t = trades.get(bar.date)
            order = 0
            if t:
                order = t["volume"] * (1 if t["direction"] == "BUY" else -1)
                price = bar.close * (1.001 if order > 0 else 0.999)
                amount = abs(order) * price
                if (t["price"], t["commission"], t.get("stamp_tax", 0)) != (
                    round(price, 2),
                    round(amount * 0.0003, 2),
                    round(amount * 0.0005, 2) if order < 0 else 0,
                ):
                    raise ValueError(("trade cost", bar.date))
            if q != order or live.event != event:
                raise ValueError((bar.date, live.event, event, q, order))
            value = live.shares * bar.close
            state = (bar.date, round(live.cash, 2), round(value, 2), round(live.cash + value, 2))
            if state != (day["date"], day["cash"], day["position_value"], day["equity"]):
                raise ValueError(("source ledger", state, day))
            orders.append(order)
            book.append((event, order, state))
        if full is None:
            full = book
            output = orders
        elif book != full[:n]:
            raise ValueError("Changed upstream prefix")
    print(json.dumps(output))


def generate(roots, markets=None, workers=4, cash=100000, *, build=records):
    if markets is None:
        markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    jobs = []
    data = {}
    for owner in PROJECTS:
        root = roots[owner]
        for rec, row, logic in build(owner, root):
            data[row["id"]] = {}

            def code(path, checkout=root, revision=rec["revision"]):
                return bt_source(checkout, revision, path).decode()

            for m, prices in markets.items():
                jobs.append(
                    (
                        row["id"],
                        m,
                        {
                            "name": rec["name"][1:] + "Strategy",
                            "source": code(rec["path"]),
                            "engine": code(BASE + "backtest.py"),
                            "prices": prices,
                            "logic": logic,
                            "cash": cash,
                        },
                    )
                )

    def run(job):
        k, m, payload = job
        try:
            return k, m, bt.isolated(reference, payload)
        except Exception as e:
            raise RuntimeError((payload["name"], m)) from e

    with ThreadPoolExecutor(workers) as pool:
        for k, m, t in pool.map(run, jobs):
            data[k][m] = t
    return data


def verify(data, proofs=None):
    return bt.verify(data, proofs, frameworks={"MingCe"})


def verify_demo(roots, *, build=records):
    request = {"source": "demo", "years": 0, "action": "run", "stake": 1, "fee": 0.05}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(("Date", "Open", "High", "Low", "Close", "Volume"))
    writer.writerows(studio.history(request)[1])
    prices = buf.getvalue()
    catalog = {r["id"]: r for r in bt.oss_catalog.load()["entries"]}
    budgets = (10000, 100000)
    tapes = {cash: generate(roots, {"demo": prices}, workers=2, cash=cash, build=build) for cash in budgets}

    def check(key):
        row = catalog[key]
        stats = []
        for cash in budgets:
            tape = tapes[cash][key]["demo"]
            expected = bt.ledger({"prices": prices}, tape, initial=cash)
            actual = studio.handle(
                {**request, "entry": row["entry"], "code": row["code"], "cash": cash}
            )
            compare(expected, actual)
            stats.append((len(actual["fills"]), actual["rejected"], min(actual["equity"])))
        if (
            stats[1][:2] != (row["fills"], row["rejected"])
            or "、".join(f"{x}/{y}" for x, y, _ in stats) not in row["note"]
            or "、".join(f"{z:.0f}" for _, _, z in stats) not in row["note"]
        ):
            raise ValueError(("Demo disclosure", key))
        return row["entry"], stats

    with ThreadPoolExecutor(2) as pool:
        for entry, stats in pool.map(check, tapes[100000]):
            print(entry, stats, flush=True)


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
