"""Run pinned Backtrader classes and audit both original and platform fee schedules."""

import argparse
import csv
import io
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily56 import PROJECTS, A, B, C, D, records
from verify_ampyfin import compare
from verify_causal_ports import market, studio

ORDERS = bt.ORDERS.with_name("batch56_orders.txt")


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={v[-1] for v in PROJECTS.values()},
        short_frameworks={PROJECTS[A][-1]},
    )


def ledger(request, tape, *, framework, initial=100000):
    return bt.ledger(request, tape, allow_short=framework == PROJECTS[A][-1], initial=initial)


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
            module.print = lambda *a, **kw: None
            if job["integer"]:
                e.addsizer(bt.sizers.PercentSizerInt, percents=90)
            if job["percent"]:
                e.addsizer(bt.sizers.PercentSizer, percents=85)
            e.addstrategy(getattr(module, job["name"]), **job["params"])
            e.addanalyzer(Audit, _name="audit")
            trace = e.run()[0].analyzers.audit.trace
            if full is None:
                full = trace
            if trace != full[:n]:
                raise ValueError("Original prefix changed")
        traces.append(full)
    print(json.dumps(traces, allow_nan=False))


def account(prices, trace, cash, rate, name, owner):
    qty = pending = prior = 0
    closes, volumes, ranges = [], [], []
    atr = peak = 0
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
        # Recompute the daily example's Wilder ATR and peak equity independently.
        if owner == C:
            if closes:
                ranges.append(max(float(row["High"]), prior) - min(float(row["Low"]), prior))
                if len(ranges) == 14:
                    atr = math.fsum(ranges) / 14
                if len(ranges) > 14:
                    atr = atr * (13 / 14) + ranges[-1] * (1 / 14)
            if len(closes) >= 50:
                peak = max(peak, cash + qty * close)
        if pending:
            if owner == A:
                if abs(pending) != 1 or (qty and pending != -qty):
                    raise ValueError("Expected one share")
            else:
                if qty:
                    expected_order = -qty
                elif owner == B:
                    expected_order = cash / close * 0.85
                elif owner == D:
                    expected_order = int(cash / close * 0.9)
                else:
                    momentum = close / closes[-20] - 1
                    avg = sum(volumes[-20:]) / 20
                    volume = float(row["Volume"]) / avg if avg > 0 else 1
                    dd = (peak - cash) / peak
                    expected_order = (
                        (cash * 0.1 / close)
                        / (1 + atr / close)
                        * min(max(0, momentum - 0.01) * 100 * volume, 2.0)
                    )
                    if dd > 0.05:
                        expected_order *= max(0.5, 1 - 2 * dd)
                if not math.isclose(expected_order, pending, abs_tol=1e-8, rel_tol=0):
                    raise ValueError((name, pending, expected_order))
        closes.append(close)
        volumes.append(float(row["Volume"]))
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
        owner = r["owner"]
        fee = 0.0001 if owner == B else 0.0
        traces = bt.isolated(
            reference,
            {
                "params": r["params"],
                "percent": owner == B,
                "integer": owner == D,
                "fee": fee,
                "source": src,
                "name": r["name"],
                "cash": cash,
                "prices": prices,
            },
        )
        for rate, t in zip((fee, 0.0005), traces, strict=True):
            account(prices, t, cash, rate, r["name"], owner)
        tape = [x[0] for x in traces[1]]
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
