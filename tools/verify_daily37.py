"""Check original signals, executions, cash and prefix stability inside Studio containment."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily37 import PROJECTS, R, read, records

ORDERS = bt.ORDERS.with_name("batch37_orders.txt")


def reference():
    confine()  # noqa: F821
    import io
    import types

    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, source=""):
        module = types.ModuleType(name)
        if name == "src.indicators":
            module.__package__ = name
        sys.modules[name] = module
        exec(source, module.__dict__)  # noqa: S102
        return module

    def original(name):
        return load(name, job["files"][name.replace(".", "/") + ".py"])

    load("src")
    if job["rohith"]:
        engine = original("backtesting_engine").BacktestEngine
    else:
        load("src.strategies")
        original("src.strategies.base_strategy")
        original("src.indicators.TechnicalIndicators")
        load("src.indicators", job["files"]["src/indicators/__init__.py"])
        engine = original("src.backtesting.backtesting_engine").BacktestEngine
    cls = getattr(original(job["path"][:-3].replace("/", ".")), job["name"] + "Strategy")
    stream = load("stream", job["logic"]).DailySignal
    df = pd.read_csv(
        io.StringIO(job["prices"]),
        index_col="Date",
        parse_dates=True,
        converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
    )

    def rohith(bars, initial, live):
        sim = engine(initial_capital=initial)
        sim.load_data("X", bars.rename(columns=str.lower))
        orders = []

        class Capture(cls):
            def generate_signals(self, date, data, portfolio):
                events = super().generate_signals(date, data, portfolio)
                if len(events) > 1 or any(e["symbol"] != "X" for e in events):
                    raise ValueError("Unexpected signal")
                orders.append(
                    0
                    if not events
                    else events[0]["quantity"] * (1 if events[0]["action"] == "BUY" else -1)
                )
                return events

        portfolio = sim.run(Capture())
        trades = {t.date: t for t in portfolio.trades}
        if len(trades) != len(portfolio.trades) or len(orders) != len(bars):
            raise ValueError("Event count")
        for i, (day, c) in enumerate(bars.Close.items()):
            _, q, cash, held = live[i]
            trade = trades.get(day)
            if (
                q != orders[i]
                or bool(q) != bool(trade)
                or abs(portfolio.equity_curve[i][1] - cash - held * c) > 1e-7
            ):
                raise ValueError((job["name"], i, q, orders[i]))
            if trade and (
                trade.order_type.value != ("BUY" if q > 0 else "SELL")
                or trade.quantity != abs(q)
                or trade.price != c
                or trade.commission != abs(q) * c * 0.0003
            ):
                raise ValueError("Execution mismatch")
        pos = portfolio.positions.get("X")
        if abs(portfolio.cash - rule.cash) > 1e-7 or (pos.quantity if pos else 0) != rule.qty:
            raise ValueError("Terminal holdings")

    def gowda(bars, initial, live):
        sim = engine(initial_capital=initial)
        sim.add_data("X", bars.reset_index())
        signals = []

        class Capture(cls):
            def generate_signals(self, date, data, positions):
                events = super().generate_signals(date, data, positions)
                if len(events) > 1 or any(
                    e["quantity"] is not None or e["symbol"] != "X" for e in events
                ):
                    raise ValueError("Unexpected signal")
                signals.append(events[0]["signal"] if events else 0)
                return events

        sim.run_backtest(Capture())
        trades = {t["date"]: t for t in sim.trades}
        if len(trades) != len(sim.trades) or len(signals) != len(bars):
            raise ValueError("Unexpected event count")
        for i, (day, c) in enumerate(bars.Close.items()):
            action, q, cash, held = live[i]
            trade = trades.get(day)
            mark = sim.equity_curve[i]["portfolio_value"]
            if signals[i] != action or bool(q) != bool(trade) or abs(mark - cash - held * c) > 1e-7:
                raise ValueError((job["name"], i, signals[i], action, mark, cash, held))
            if trade:
                price = c * (1 + action * 0.0005)
                requested = int(cash * 0.1 / c)
                if (
                    trade["action"] != ("BUY" if q > 0 else "SELL")
                    or trade["quantity"] != abs(q)
                    or trade["price"] != price
                    or trade["commission"] != requested * price * 0.001
                ):
                    raise ValueError(("Execution mismatch", i))
        if abs(sim.capital - rule.cash) > 1e-7 or sim.positions.get("X", 0) != rule.qty:
            raise ValueError("Terminal holdings")

    full = None
    for n, initial in ((768, 100000), (257, 100000), (513, 100000), (257, 10000)):
        bars = df.iloc[:n].copy()
        rule = stream()
        live = []
        for r in bars.itertuples():
            cash, held = getattr(rule, "cash", initial), getattr(rule, "qty", 0)
            q = rule.order(initial, r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
            live.append((rule.action, q, cash, held))
        (rohith if job["rohith"] else gowda)(bars, initial, live)
        if full is None:
            full = live
        elif initial == 100000 and full[:n] != live:
            raise ValueError("Prefix mismatch")
    print(json.dumps([x[1] for x in full]))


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
                            "rohith": owner == R,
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
