"""Replay original Backtrader orders inside the existing isolated worker."""

import argparse
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from import_daily_bt import PROJECTS, SOLO, recipes
from verify_ampyfin import MODES, compare, ledger
from verify_causal_ports import digest, market, oss_catalog
from verify_system_sources import isolated

ORDERS = Path(__file__).parent / "web/tests/daily_bt_orders.txt"


def reference():
    confine()  # noqa: F821
    import io
    import types

    import backtrader as bt
    import pandas as pd

    job = json.load(sys.stdin)
    module = types.ModuleType("upstream")
    sys.modules[module.__name__] = module
    exec("from __future__ import annotations\nimport re\n" + job["source"], module.__dict__)  # noqa: S102
    cls = getattr(module, job["name"])
    cls.log = lambda *a, **k: None
    result = {}

    class Audit(bt.Analyzer):
        def start(self):
            self.tape = []

        def notify_order(self, order):
            if order.status == order.Completed and (
                len(order.executed.exbits) != 1
                or order.executed.exbits[0].price != self.data.open[0]
            ):
                raise ValueError("Unexpected market execution price")

        def next(self):
            pending = list(self.strategy.broker.submitted)
            if len(pending) > 1 or any(o.exectype != bt.Order.Market for o in pending):
                raise ValueError("Unexpected order")
            self.tape.append(pending[0].created.size if pending else 0)

    for mode, prices in job["markets"].items():
        bars = pd.read_csv(
            io.StringIO(prices),
            index_col="Date",
            parse_dates=True,
            converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
        )
        engine = bt.Cerebro(stdstats=False, preload=False, runonce=False)
        if job.get("fractional"):
            engine.broker = bt.brokers.BackBroker(slip_perc=0.02)
            if engine.broker.p.slip_open:
                raise ValueError("Opening slippage incompatible")
        engine.adddata(bt.feeds.PandasData(dataname=bars))
        engine.broker.setcash(100000)
        engine.broker.setcommission(commission=0.0005)
        if job["percent"]:
            engine.addsizer(bt.sizers.PercentSizer, percents=95)
        if job.get("fractional"):
            engine.broker.addcommissioninfo(module.CommInfoFractional(commission=0.0005))
        if job.get("fixed_cash"):
            engine.addsizer(module.FixedCashSizer)
        if job.get("all_in"):
            engine.addsizer(bt.sizers.AllInSizer)
        engine.addstrategy(cls, **job.get("params", {}))
        engine.addanalyzer(Audit, _name="audit")
        result[mode] = engine.run()[0].analyzers.audit.tape
    print(json.dumps(result, allow_nan=False))


def generate(roots):
    markets = {m: market(m, 768)["prices"] for m in MODES}
    tasks = [
        (rec, src) for owner in PROJECTS for rec, row, src in recipes(roots[owner], owner) if row
    ]

    def replay(task):
        rec, src = task
        return rec["id"], isolated(
            reference,
            {
                "name": rec["name"],
                "source": src,
                "percent": rec["owner"] == SOLO,
                "markets": markets,
            },
        )

    with ThreadPoolExecutor(3) as pool:
        return dict(pool.map(replay, tasks))


def encode(data):
    return "".join(
        f"{k}:{m}:" + ",".join(str(v) if v else "" for v in data[k][m]) + "\n"
        for k in sorted(data)
        for m in MODES
    )


def verify(data, proofs=None, *, frameworks=None, short_frameworks=()):
    if frameworks is None:
        frameworks = {v[0] for v in PROJECTS.values()}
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
        ORDERS.write_text(encode(data))
    elif ORDERS.read_text() != encode(data):
        raise ValueError("Source orders differ")
