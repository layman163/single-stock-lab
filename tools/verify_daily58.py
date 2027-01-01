"""Run pinned QuantVol and Nifty weight strategies and audit both original and zero fee schedules."""

import argparse
import csv
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily58 import BASE, MODULES, PROJECTS, read, records
from verify_ampyfin import compare
from verify_causal_ports import market, studio

ORDERS = bt.ORDERS.with_name("batch58_orders.txt")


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

    quant = "script" not in job["modules"]
    if quant:
        for name in ("quantvol", "quantvol.strategies"):
            load(name, "").__path__ = []
        mods = {name: load("quantvol." + name, code) for name, code in job["modules"].items()}
        cls = getattr(mods["strategies." + job["module"]], job["name"])
    else:
        import ast

        tree = ast.parse(job["modules"]["script"])
        names = {
            "StrategyResult",
            "daily_cash_rate",
            "apply_deadband",
            "single_asset_backtest",
            "run_vol_target",
        }
        tree.body = [
            x
            for x in tree.body
            if isinstance(x, (ast.ClassDef, ast.FunctionDef)) and x.name in names
        ]
        mod = load(
            "nifty",
            "from dataclasses import dataclass\nimport numpy as np\nimport pandas as pd\n"
            + ast.unparse(tree),
        )
        original = mod.single_asset_backtest
        observed = []

        def capture(name, close, signal_weight, cash_yield, cost_pct):
            observed.append(signal_weight.to_numpy(copy=True))
            return original(name, close, signal_weight, cash_yield, cost_pct)

        mod.single_asset_backtest = capture
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )

    def check(a, b):
        if not np.allclose(a, b, rtol=1e-12, atol=1e-10):
            raise ValueError("Weight or cost mismatch")

    scope = {}
    exec(job["logic"], scope)  # noqa: S102
    full = None
    for n in (len(df), 257, 513):
        frame = df.iloc[:n].copy()
        close = frame.Close.to_numpy()
        for scale in (1, 0):
            if quant:
                regimes = mods["regimes"].detect_regimes(
                    frame, vol_window=20, low_thresh=0.1, high_thresh=0.2, trading_days=252
                )
                signal = cls(fast_window=20, slow_window=100, flat_regimes=[2]).generate_signals(
                    frame, regimes
                )
                result = (
                    mods["engine"]
                    .Backtester(
                        initial_capital=job["cash"],
                        commission_rate=0.0002 * scale,
                        slippage_rate=0.0003 * scale,
                        risk_free_rate=0.02,
                        execution_lag=1,
                        trading_days=252,
                    )
                    .run(frame, signal)
                )
                w = signal.to_numpy()
            else:
                vol = frame.Close.pct_change().rolling(20, min_periods=20).std() * np.sqrt(252.0)
                result = mod.run_vol_target(
                    "VolTarget_12pct_Cash",
                    frame.Close,
                    vol,
                    0.12,
                    0.065 * scale,
                    0.001 * scale,
                    0.05,
                )
                w = observed.pop()
            if not ((w >= 0) & (w <= 1)).all():
                raise ValueError("Weight bounds")
            if full is None:
                full = w.copy()
            if not np.array_equal(full[:n], w):
                raise ValueError("Original prefix or cost sensitivity")
            held = np.r_[0, w[:-1]]
            turnover = abs(np.diff(held, prepend=0))
            gross = held * np.r_[0, close[1:] / close[:-1] - 1]
            if quant:
                net = gross - turnover * 0.0005 * scale
                check(result.positions, held)
                check(result.trades, turnover)
                check(result.returns, net)
                check(result.equity_curve, job["cash"] * np.cumprod(1 + net))
            else:
                check(result.turnover, turnover)
                check(result.cost_frac, turnover * 0.001 * scale)
                net = (
                    gross
                    + (1 - held) * ((1 + 0.065 * scale) ** (1 / 252) - 1)
                    - turnover * 0.001 * scale
                )
                check(result.equity, np.cumprod(1 + net))
        stream = scope["DailySignal"]()
        live = [stream.step(c) for c in close]
        check(live, w)
        cash = job["cash"]
        qty = pending = prior = 0
        orders = []
        for weight, adapted, o, c in zip(w, live, frame.Open, close, strict=True):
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
        modules = MODULES if row["path"].startswith(BASE) else ["script"]
        tape = bt.isolated(
            reference,
            {
                "modules": {
                    k: read(
                        root,
                        r["revision"],
                        row["path"] if k == "script" else BASE + k.replace(".", "/") + ".py",
                    ).decode()
                    for k in modules
                },
                "module": Path(row["path"]).stem,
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
