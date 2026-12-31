"""Replay upstream event loop, portfolio and fills, then verify standardized ledgers."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily36 import OWNER, PROJECTS, L, read, records
from verify_daily36_alt import reference as alt_reference

ORDERS = bt.ORDERS.with_name("batch36_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import queue
    import types

    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, src):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(src, mod.__dict__)  # noqa: S102
        return mod

    load("backtest", "")
    modules = {
        name: load("backtest." + name, job["files"]["backtest/" + name + ".py"])
        for name in ("strategy", "event", "data", "execution", "portfolio", "engine")
    }
    cls = getattr(load("original", job["source"]), job["name"] + "Strategy")
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )

    class AuditQueue(queue.Queue):
        def put(self, item, *args, **kwargs):
            if item.type == "SIGNAL":
                signals.append((item.datetime, item.signal_type))
            super().put(item, *args, **kwargs)

    class Stream(stream):
        def step(self, *args):
            self.action = super().step(*args)
            return self.action

    full = None
    for n, initial in ((768, 100000), (257, 100000), (513, 100000), (257, 10000)):
        signals = []
        actual = []
        bars = df.iloc[:n].copy()
        events = AuditQueue()
        data = modules["data"].HistoricDataHandler(events, ["X"], bars)
        portfolio = modules["portfolio"].Portfolio(
            data, events, bars.index[0], initial_capital=initial
        )
        engine = modules["engine"].Backtest(
            data,
            cls(data, events),
            portfolio,
            modules["execution"].SimulatedExecutionHandler(events, data),
        )
        engine._run_backtest()
        tape = [0] * n
        for fill in engine.trade_log:
            i = bars.index.get_loc(fill["timeindex"])
            q = fill["quantity"]
            if (
                tape[i]
                or fill["commission"]
                or fill["fill_cost"] != bars.Close.iloc[i] * q
                or q <= 0
                or int(q) != q
                or fill["direction"] not in ("BUY", "SELL")
            ):
                raise ValueError("Unexpected source fill")
            tape[i] = int(q) if fill["direction"] == "BUY" else -int(q)
        live = Stream()
        for i, r in enumerate(bars.itertuples()):
            h = portfolio.all_holdings[i + 1]
            amount = live.order(initial, r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
            if live.action:
                actual.append((r.Index, "LONG" if live.action == 1 else "EXIT"))
            if amount != tape[i] or abs(live.cash + live.qty * r.Close - h["total"]) > 1e-7:
                raise ValueError((job["name"], n, i, amount, tape[i], h["total"]))
        if signals != actual:
            raise ValueError((job["name"], n, "Signal mismatch"))
        if initial != 100000:
            continue
        if full is None:
            full = tape
        elif full[:n] != tape:
            raise ValueError("Non-causal upstream")
    print(json.dumps(full))


def alternative(root):
    rules = {r["id"]: (L, r["name"], r["path"], logic) for r, row, logic in records(L, root)}
    path = "quantihack_alt_data_50.py"
    return bt.isolated(
        alt_reference,
        {
            "files": {path: read(root, PROJECTS[L][1], path).decode()},
            "markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES},
            "rules": rules,
        },
    )


def generate(roots):
    root = roots[OWNER]
    rules = list(records(OWNER, root))
    out = {r["id"]: {} for r, _, _ in rules}

    def run(pair):
        (r, row, logic), m = pair
        files = {
            p: read(root, r["revision"], p).decode()
            for p in row["sourceFiles"]
            if p.startswith("backtest/")
        }
        return (
            r["id"],
            m,
            bt.isolated(
                reference,
                {
                    "files": files,
                    "logic": logic,
                    "name": r["name"],
                    "source": read(root, r["revision"], r["path"]).decode(),
                    "prices": bt.market(m, 768)["prices"],
                },
            ),
        )

    with ThreadPoolExecutor(4) as pool:
        for k, m, t in pool.map(run, [(rule, m) for rule in rules for m in bt.MODES]):
            out[k][m] = t
    out.update(alternative(roots[L]))
    return out


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={r[-1] for r in PROJECTS.values()},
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
