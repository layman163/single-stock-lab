"""Run pinned Backtrader classes and audit both original and platform fee schedules."""

import argparse
import csv
import io
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import verify_daily_bt as bt
from import_daily52 import PROJECTS, A, records
from verify_ampyfin import compare, ledger
from verify_causal_ports import market, studio

ORDERS = bt.ORDERS.with_name("batch52_orders.txt")
verify = partial(bt.verify, frameworks={p[-1] for p in PROJECTS.values()})


def reference():
    confine()  # noqa: F821
    import io
    import logging
    import types

    import backtrader as bt
    import pandas as pd

    job = json.load(sys.stdin)
    module = types.ModuleType("upstream")
    sys.modules["upstream"] = module
    module.logger = logging.getLogger("test")
    exec(job["source"], module.__dict__)  # noqa: S102
    bars = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )

    class Audit(bt.Analyzer):
        def start(self):
            self.trace = []
            self.fill = [0, 0, 0, 0]

        def notify_order(self, o):
            if o.status == o.Completed:
                self.fill = [o.executed.size, o.executed.price, o.executed.comm, 0]
            elif o.status == o.Margin:
                self.fill = [0, 0, 0, 1]
            elif o.status not in (o.Submitted, o.Accepted):
                raise ValueError("Unsupported order status")

        def next(self):
            broker = self.strategy.broker
            pending = list(broker.submitted)
            if len(pending) > 1 or any(o.exectype != bt.Order.Market for o in pending):
                raise ValueError("Unexpected order")
            self.trace.append(
                [
                    pending[0].created.size if pending else 0,
                    broker.getcash(),
                    self.strategy.position.size,
                    broker.getvalue(),
                    *self.fill,
                ]
            )
            self.fill = [0, 0, 0, 0]

    traces = []
    for rate in (job["fee"], 0.0005):
        full = None
        for n in (len(bars), 257, 513):
            e = bt.Cerebro(stdstats=False, preload=False, runonce=False)
            e.adddata(bt.feeds.PandasData(dataname=bars.iloc[:n]))
            e.broker.setcash(job["cash"])
            e.broker.setcommission(commission=rate)
            e.addsizer(bt.sizers.PercentSizer, percents=95)
            e.addstrategy(getattr(module, job["name"]))
            e.addanalyzer(Audit, _name="audit")
            trace = e.run()[0].analyzers.audit.trace
            if full is None:
                full = trace
            if trace != full[:n]:
                raise ValueError("Original prefix changed")
        traces.append(full)
    print(json.dumps(traces, allow_nan=False))


def account(prices, trace, cash, rate, name):
    qty = pending = prior = 0
    ranges = []
    atr = 0.0
    for row, state in zip(csv.DictReader(io.StringIO(prices)), trace, strict=True):
        price = float(row["Open"])
        close = float(row["Close"])
        reject = int(pending > 0 and cash < pending * max(price, prior) * (1 + rate))
        size = 0 if reject else pending
        fee = abs(size) * rate * price
        cash -= size * price + fee
        qty += size
        pending = state[0]
        expected = [cash, qty, cash + qty * close, size, price if size else 0, fee, reject]
        if any(
            not math.isclose(a, b, abs_tol=1e-6, rel_tol=0)
            for a, b in zip(expected, state[1:], strict=True)
        ):
            raise ValueError((row, expected, state))
        if name == "PGTrendBreakoutATR":
            if prior:
                ranges.append(max(float(row["High"]), prior) - min(float(row["Low"]), prior))
                if len(ranges) == 20:
                    atr = math.fsum(ranges) / 20
                elif len(ranges) > 20:
                    atr = atr * 0.95 + ranges[-1] * 0.05
            if pending:
                if qty:
                    target = -qty
                else:
                    cap = int(cash * 0.95 / close)
                    target = min(cap, max(1, int(cash * 0.01 / (3 * atr)))) if atr > 0 else 0
                if pending != target:
                    raise ValueError("Unexpected breakout size")
        elif pending and not math.isclose(
            pending, -qty if qty else cash / close * 0.95, abs_tol=1e-8, rel_tol=0
        ):
            raise ValueError("Unexpected sizing")
        prior = close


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
        (r, row, src), mode = task
        prices, cash = cases[mode]
        fee = 0.001425 if r["owner"] == A else 0.001
        traces = bt.isolated(
            reference,
            {"fee": fee, "source": src, "name": r["name"], "cash": cash, "prices": prices},
        )
        for rate, t in zip((fee, 0.0005), traces, strict=True):
            account(prices, t, cash, rate, r["name"])
        tape = [x[0] for x in traces[1]]
        data[r["id"]][mode] = tape
        if demo:
            if catalog[r["id"]]["code"] != row["code"]:
                raise ValueError("Published code changed")
            expected = ledger({"prices": prices}, tape, initial=cash)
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
        print(
            r["name"],
            mode,
            [
                (sum(bool(x[4]) for x in t), sum(x[7] for x in t), round(t[-1][3], 2))
                for t in traces
            ],
            flush=True,
        )

    with ThreadPoolExecutor(3) as pool:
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
