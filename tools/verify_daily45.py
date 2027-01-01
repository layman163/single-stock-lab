"""Re-run Backtest-lab targets, costs and independent daily ledgers."""

import argparse
import csv
import hashlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import verify_daily39 as prior
from import_daily45 import PROJECTS, records
from verify_ampyfin import MODES, compare
from verify_causal_ports import digest, market, oss_catalog, studio

bt = prior.bt
ORDERS = prior.ORDERS.with_name("batch45_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, source=""):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(source, mod.__dict__)  # noqa: S102
        return mod

    files = job["files"]
    load("backtestlab")
    # Data already frozen. Only the frame and first/last offsets are consumed.
    load("backtestlab.prices").PriceData = types.SimpleNamespace
    load("backtestlab.window").Window = types.SimpleNamespace
    for mod in [
        "errors",
        "settings",
        "pricewarnings",
        "costs",
        "indicators",
        "strategy",
        "vectorstrategy",
        "signals",
        "reversion",
        "engine",
        "vectordriver",
    ]:
        load("backtestlab." + mod, files["src/backtestlab/" + mod + ".py"])
    settings = sys.modules["backtestlab.settings"]
    driver = sys.modules["backtestlab.vectordriver"]
    rule = getattr(load("original", files[job["path"]]), job["name"])()
    rule.check()
    start = max(rule.warmupBars - 1, 0)
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    ).rename(columns=str.lower)
    full = None
    for n in (len(df), 257, 513):
        bars = df.iloc[:n].copy()
        live = stream()
        weights = [
            live.step(r.Index.date(), r.open, r.high, r.low, r.close, r.volume)
            for r in bars.itertuples()
        ]
        target = rule.targets(bars, start)
        target[:start] = 0
        np.testing.assert_allclose(target, weights, rtol=0, atol=1e-12)
        if full is None:
            full = target.tolist()
        else:
            np.testing.assert_array_equal(full[:n], target)
        if start >= n:
            continue
        for initial, rate, slip in [
            (100000, 0.001, 0.0005),
            (10000, 0.001, 0.0005),
            (100000, 0, 0),
        ]:
            config = settings.Settings(
                startingCash=initial,
                slippageRate=slip,
                costs=settings.CostModel(brokerageRate=rate),
            )
            result = driver.runVector(
                types.SimpleNamespace(frame=bars),
                rule,
                config,
                types.SimpleNamespace(first=start, last=n - 1),
            )
            cash = initial
            held = 0
            last = 0
            states = []
            fills = []
            skipped = []
            for j in range(start, n):
                w = target[j - 1] if j > start else 0
                op = float(bars.open.iloc[j])
                if last != w:
                    size = int(w * (cash + held * op) / op) - held
                    price = op * (1 + slip if size > 0 else 1 - slip)
                    if size > 0:
                        size = min(size, int(cash / (1 + rate) / price))
                    if size:
                        fee = abs(size) * price * rate
                        held += size
                        cash = max(0, cash - size * price - fee)
                        fills.append((j, size, price, fee))
                    elif not held and w and cash < op * (1 + slip) * (1 + rate):
                        skipped.append(bars.index[j])
                last = w
                states.append((cash, held, cash + held * bars.close.iloc[j], w))
            np.testing.assert_allclose(
                result.bars[["cash", "shares", "equity", "target"]], states, atol=1e-7, rtol=1e-12
            )
            np.testing.assert_allclose(
                [
                    (
                        bars.index.get_loc(f.day),
                        f.shares if f.side == "buy" else -f.shares,
                        f.fillPrice,
                        f.costs.total,
                    )
                    for f in result.fills
                ],
                fills,
                rtol=1e-12,
            )
            if skipped != [r.day for r in result.skipped]:
                raise ValueError("skipped orders")
    print(json.dumps(full))


def replay(payload):
    return bt.isolated(reference, payload)


generate = partial(prior.generate, projects=PROJECTS, build=records, replay=replay)


def account(rows, weights, initial):
    cash = initial
    held = pending = rejected = 0
    previous = 0
    states = []
    equity = []
    fills = []
    for i, ((_, op, _, _, close, _), w) in enumerate(zip(rows, weights, strict=True)):
        if pending > 0 and cash < pending * max(rows[i - 1][4], op) * 1.0005:
            rejected += 1
        elif pending:
            fee = abs(pending) * op * 0.0005
            held += pending
            cash -= pending * op + fee
            fills.append([i, pending, op, round(fee, 8), "Market"])
        value = cash + held * close
        equity.append(value)
        states.append((held, round(cash, 8)))
        pending = int(value * w / close) - held if previous != w else 0
        previous = w
    return states, equity, fills, fills, rejected, 0


def ledger(req, tape):
    rows = studio.history({**req, "years": 0})[1]
    _, equity, _, fills, rejected, short = account(rows, tape, 100000.0)
    return {"equity": equity, "fills": fills, "rejected": rejected, "shortBars": short}


def verify(data, proofs=None, *, projects=PROJECTS, ledger_for=None):
    frameworks = {r[-1] for r in projects.values()}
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
            expected = ledger_for(req, tape, row) if ledger_for else ledger(req, tape)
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


def verify_demo(roots, *, generate_targets=generate, account_for=None):
    """Compare both demo budgets with source weights, independently of catalog totals."""
    request = {"source": "demo", "years": 0, "action": "run", "stake": 1, "fee": 0.05}
    rows = studio.history(request)[1]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(("Date", "Open", "High", "Low", "Close", "Volume"))
    writer.writerows(rows)
    data = generate_targets(roots, {"demo": buf.getvalue()}, workers=2)
    catalog = {r["id"]: r for r in oss_catalog.load()["entries"]}

    def check(k):
        row = catalog[k]
        stats = []
        for cash in (10000, 100000):
            _, equity, legacy, fills, rejected, short = (
                account_for(row) if account_for else account
            )(rows, data[k]["demo"], cash)
            actual = studio.handle(
                {
                    **request,
                    "code": row["code"],
                    "entry": row["entry"],
                    "params": row["params"],
                    "cash": cash,
                }
            )
            compare(
                {"equity": equity, "fills": fills, "rejected": rejected, "shortBars": short}, actual
            )
            if cash == 100000 and (len(fills), rejected) != (row["fills"], row["rejected"]):
                raise ValueError((row["entry"], "Archived counts"))
            stats.append((len(fills), rejected, min(equity), len(fills) - len(legacy)))
        if (
            "、".join(f"{n}/{r}" for n, r, _, _ in stats) not in row["note"]
            or "、".join(f"{v:.0f}" for _, _, v, _ in stats) not in row["note"]
        ):
            raise ValueError((row["entry"], "Demo disclosure"))
        return row["entry"], stats

    with ThreadPoolExecutor(2) as pool:
        for entry, stats in pool.map(check, data):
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
