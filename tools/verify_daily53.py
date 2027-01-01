"""Run pinned Backtrader classes and audit both original and platform fee schedules."""

import argparse
import csv
import hashlib
import io
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily53 import PROJECTS, records
from verify_ampyfin import MODES, compare
from verify_causal_ports import digest, market, oss_catalog, studio

ORDERS = bt.ORDERS.with_name("batch53_orders.txt")


def fill_price(bar, qty):
    opening = float(bar["Open"])
    if qty > 0:
        return min(float(bar["High"]), opening * 1.001)
    return max(float(bar["Low"]), opening * 0.999)


def ledger(request, tape, *, allow_short=False, initial=100000.0):
    # Reconstruct the cash account without Backtrader from original signed orders.
    bars = list(csv.DictReader(io.StringIO(request["prices"])))
    cash = initial
    position = rejected = short = 0
    fills = []
    curve = []
    for i, bar in enumerate(bars):
        quantity = tape[i - 1] if i else 0
        if quantity:
            price = fill_price(bar, quantity)
            fee = abs(quantity) * 0.0005 * price
            if quantity > 0 and cash < quantity * max(price, float(bars[i - 1]["Close"])) * 1.0005:
                rejected += 1
            else:
                if not allow_short and position + quantity < 0:
                    raise ValueError("Uncovered sell")
                cash -= quantity * price + fee
                position += quantity
                # Match only the serialized execution bits. Carry full precision in cash.
                fills.append([i, quantity, round(price, 8), round(fee, 8), "Market"])
        short += int(position < 0)
        curve.append(cash + position * float(bar["Close"]))
    return {"fills": fills, "equity": curve, "rejected": rejected, "shortBars": short}


def verify(data, proofs=None, *, frameworks=None, short_frameworks=()):
    if frameworks is None:
        frameworks = {v[-1] for v in PROJECTS.values()}
    rows = {r["id"]: r for r in oss_catalog.load()["entries"] if r["framework"] in frameworks}
    if set(data) != set(rows) or not rows:
        raise ValueError("Source set differs")
    for k, row in rows.items():
        if set(data[k]) != set(MODES):
            raise ValueError("Missing market")
        for m in MODES:
            tape = data[k][m]
            if len(tape) != 768:
                raise ValueError("Incomplete tape")
            req = market(m, 768)
            expected = ledger(req, tape, allow_short=row["framework"] in short_frameworks)
            check = row["prefixChecks"][m]
            fills = expected["fills"]
            if (
                check["fills"] != len(fills)
                or check["rejected"] != expected["rejected"]
                or digest([(f[0], f[1] > 0) for f in fills]) != check["directions"]
            ):
                raise ValueError((row["entry"], m, "Order mismatch"))
            if proofs:
                key = hashlib.sha256((k + digest(req) + check["sha256"]).encode()).hexdigest()
                proof = json.loads((proofs / key).read_bytes())
                if digest(proof) != check["sha256"]:
                    raise ValueError("Proof mismatch")
                try:
                    compare(expected, proof)
                except ValueError as e:
                    raise ValueError((row["entry"], m, str(e))) from e
    return len(rows) * len(MODES)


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
            e.broker.set_slippage_perc(perc=0.001)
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
    for row, state in zip(csv.DictReader(io.StringIO(prices)), trace, strict=True):
        price = fill_price(row, pending)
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
        if pending:
            if qty:
                allowed = {-qty}
                if qty >= 5 and (qty // 5) * close >= 1000:
                    allowed.add(-math.ceil(qty / 5))
            else:
                allowed = {int(cash * 0.8 / close)}
            if pending not in allowed:
                raise ValueError((name, pending, allowed))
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
        fee = 0.001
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
