"""Check original signals, executions, cash and prefix stability inside Studio containment."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily38 import PROJECTS, R, read, records

ORDERS = bt.ORDERS.with_name("batch38_orders.txt")


def reference():
    confine()  # noqa: F821
    import ast
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, source=""):
        module = types.ModuleType(name)
        sys.modules[name] = module
        exec(source, module.__dict__)  # noqa: S102
        return module

    files = job["files"]
    name = job["name"] + "Strategy"
    if job["finlib"]:
        load("src")
        load("src.strategies")
        for part in ("base", "registry"):
            load("src.strategies." + part, files["forecast/src/strategies/" + part + ".py"])
        cls = getattr(load("original", files[job["path"]]), name)
    else:
        load("analysis")
        ema = next(
            n
            for n in ast.parse(files["analysis/technical.py"]).body
            if isinstance(n, ast.FunctionDef) and n.name == "ema"
        )
        load("analysis.technical", "import pandas as pd\n" + ast.unparse(ema))
        tree = ast.parse(files[job["path"]])
        tree.body = [
            n
            for n in tree.body
            if isinstance(n, (ast.Import, ast.ImportFrom))
            and not (getattr(n, "module", "") or "").startswith("rich")
            or isinstance(n, ast.ClassDef)
            and n.name in {name, "Trade", "BacktestResult", "Strategy", "Backtester"}
        ]
        source = load("original", ast.unparse(tree))
        cls = getattr(source, name)
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )

    def orch(bars, initial, actions, weights):
        engine = source.Backtester("X", capital=initial)
        engine._df = bars.rename(columns=str.lower)
        np.testing.assert_array_equal(cls().generate_signals(engine._df), actions)
        result = engine.run(cls())
        cash = initial
        equity = []
        trades = []
        start = None
        for i, (price, event, weight) in enumerate(zip(bars.Close, actions, weights, strict=True)):
            day = str(bars.index[i])[:10]
            if i and start is None and event == 1:
                start, entry = day, price
            elif start and event == -1:
                pnl = cash * ((price - entry) / entry * 100) / 100
                cash += pnl
                trades.append((start, day, entry, price, int(cash / price), round(pnl, 2)))
                start = None
            if weight != int(start is not None):
                raise ValueError("Position")
            equity.append(cash * price / entry if start else cash)
        if start:
            trades.append(
                (
                    start,
                    day,
                    entry,
                    price,
                    0,
                    round(cash * ((price - entry) / entry * 100) / 100, 2),
                )
            )
        if trades != [
            (t.entry_date, t.exit_date, t.entry_price, t.exit_price, t.quantity, t.pnl)
            for t in result.trades
        ]:
            raise ValueError("Source trade")
        np.testing.assert_allclose(result.equity_curve, equity, rtol=1e-12)

    full = None
    for n, initial in ((768, 100000), (257, 100000), (513, 100000), (257, 10000)):
        bars = df.iloc[:n].copy()
        live = stream()
        weights = []
        actions = []
        for r in bars.itertuples():
            weights.append(live.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume))
            actions.append(getattr(live, "action", 0))
        if job["finlib"]:
            pos, returns = cls().backtest_returns(bars.Close)
            np.testing.assert_array_equal(pos, weights)
            np.testing.assert_allclose(
                returns.iloc[1:],
                np.array(weights[:-1]) * bars.Close.pct_change().iloc[1:],
                rtol=1e-12,
            )
        else:
            orch(bars, initial, actions, weights)
        if full is None:
            full = weights
        elif full[:n] != weights:
            raise ValueError("Prefix mismatch")
    orders = []
    cash, held, pending, prior = 100000.0, 0, 0, 0
    for w, o, c in zip(full, df.Open, df.Close, strict=True):
        if pending > -held > 0 and prior * pending * 1.0005 <= cash < o * pending * 1.0005:
            raise ValueError("Gap reversal can close a short without completing the long leg")
        if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
            cash -= pending * o + abs(pending) * o * 0.0005
            held += pending
        pending = int((cash + held * c) * w / c) - held
        prior = c
        orders.append(pending)
    print(json.dumps(orders))


def generate(roots):
    jobs = []
    out = {}
    for owner in PROJECTS:
        root = roots[owner]
        for r, row, logic in records(owner, root):
            out[r["id"]] = {}
            files = {
                p: read(root, r["revision"], p).decode()
                for p in row["sourceFiles"]
                if p.endswith(".py")
            }
            for m in bt.MODES:
                jobs.append(
                    (
                        r["id"],
                        m,
                        {
                            "finlib": owner == R,
                            "files": files,
                            "logic": logic,
                            "path": r["path"],
                            "name": r["name"][1:],
                            "prices": bt.market(m, 768)["prices"],
                        },
                    )
                )

    def run(job):
        k, m, payload = job
        try:
            return k, m, bt.isolated(reference, payload)
        except Exception as exc:
            raise RuntimeError((payload["name"], m)) from exc

    with ThreadPoolExecutor(4) as pool:
        for k, m, t in pool.map(run, jobs):
            out[k][m] = t
    return out


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={r[-1] for r in PROJECTS.values()},
        short_frameworks={"Finlib"},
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
