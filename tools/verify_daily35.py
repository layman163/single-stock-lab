"""Isolated daily direction, cost and standardized target-weight ledger comparison."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily35 import PROJECTS, read, records

ORDERS = bt.ORDERS.with_name("batch35_orders.txt")


def reference():
    confine()  # noqa: F821
    import ast
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, src):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        exec(src, mod.__dict__)  # noqa: S102
        return mod

    files = job["files"]
    # Only the two accounting functions and their local rate helpers.
    tree = ast.parse(files["backtester.py"])
    body = [
        n
        for n in tree.body
        if isinstance(n, ast.Assign)
        or (isinstance(n, ast.Import) and n.names[0].name in ("numpy", "pandas"))
        or (
            isinstance(n, ast.FunctionDef)
            and n.name in ("_daily_rate", "calculate_returns", "run_backtest")
        )
    ]
    engine = load(
        "oz_engine", compile(ast.Module(body=body, type_ignores=[]), "backtester.py", "exec")
    )
    core = load("qsp.core", files["qsp/core.py"])

    # Keep pinned SPY-only rules and the original bt_single function. Capture
    # its position argument without importing the downloader, plotting or CLI.
    path_alt = "quantihack_alt_data_50.py"
    nodes = ast.parse(files.get(path_alt, "")).body
    names = {v[1] for v in job["rules"].values() if v[0] == "LolStar123"} | {
        "bt_single",
        "SMA",
        "RSI",
        "MFI",
        "mr_positions",
        "volume_surprise",
        "price_range_ratio",
        "amihud_illiquidity",
        "parkinson_vol",
    }
    selected = [
        n
        for n in nodes
        if (
            isinstance(n, ast.Assign)
            and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in {"CAP", "SLIP"}
        )
        or (isinstance(n, ast.FunctionDef) and n.name in names)
    ]
    alt = types.ModuleType("alt")
    alt.np, alt.pd = np, pd
    exec(compile(ast.Module(body=selected, type_ignores=[]), path_alt, "exec"), alt.__dict__)  # noqa: S102
    original = getattr(alt, "bt_single", None)
    captured = []

    def capture(pos, close):
        captured.append(pos.copy())
        return original(pos, close)

    alt.bt_single = capture

    def check(actual, want):
        if not np.allclose(actual, want, rtol=0, atol=1e-10, equal_nan=True):
            raise ValueError("Cost or position mismatch")

    def upstream(owner, rule, frame, stress=False):
        c = frame.Close.to_numpy()
        r = frame.Close.pct_change().fillna(0).to_numpy()
        if owner == "LolStar123":
            captured.clear()
            equity = rule({"SPY": frame.copy()})
            (pos,) = captured
            if not pos.index.equals(frame.index) or not set(pos) <= {0, 1}:
                raise ValueError("Unexpected SPY exposure")
            target = pos.to_numpy()
            held = np.r_[0, target[:-1]]
            for bps in (1, 0, 200) if stress else (1,):
                curve = equity if bps == 1 else original(pos, frame.Close, slip=bps)
                costs = pos.diff().abs().fillna(0).to_numpy() * bps / 10000
                check(curve / 100000, np.cumprod(1 + held * r - costs))
            return target
        if owner == "enesozs":
            signals = rule(engine.calculate_returns(frame.copy()))
            target = signals[
                "target_position" if "target_position" in signals else "signal"
            ].to_numpy()
            if not np.all((target >= 0) & (target <= 1)):
                raise ValueError("Invalid long weight")
            held = np.r_[0, target[:-1]]
            for bps in (10, 0, 200) if stress else (10,):
                result = (
                    engine.run_backtest(signals)
                    if bps == 10
                    else engine.run_backtest(signals, transaction_cost_bps=bps)
                )
                cost = np.abs(np.diff(held, prepend=0)) * bps / 10000
                check(result.position, held)
                check(result.transaction_cost, cost)
                check(result.strategy_return.fillna(0), held * r - cost)
                check(result.strategy_equity / 10000, np.cumprod(1 + held * r - cost))
            return target
        raw = (
            rule(frame.High.to_numpy(), frame.Low.to_numpy(), c)
            if rule.__name__ == "atr_breakout"
            else rule(c)
        )
        target = np.nan_to_num(raw, nan=0.0)
        held = np.r_[0, target[:-1]]
        for bps in (0, 10, 200) if stress else (0,):
            result = core.backtest(c, raw, cost_bps=bps) if bps else core.backtest(c, raw)
            cost = np.abs(np.diff(target, prepend=0)) * bps / 10000
            check(result["costs"], cost)
            check(result["gross"], held * r)
            check(result["returns"], held * r - cost)
            check(result["equity"], np.cumprod(1 + held * r - cost))
        return target

    results = {}
    for key, (owner, name, path, logic) in job["rules"].items():
        space = {}
        exec(logic, space)  # noqa: S102
        module = alt if owner == "LolStar123" else load(path[:-3].replace("/", "."), files[path])
        rule = getattr(
            module,
            "generate_" + path.split("/")[-1][:-3] + "_signals" if owner == "enesozs" else name,
        )
        results[key] = {}
        for mode, prices in job["markets"].items():
            df = pd.read_csv(
                io.StringIO(prices),
                index_col="Date",
                parse_dates=["Date"],
                converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
            )
            full = upstream(owner, rule, df, True)
            for n in (257, 513, len(df)):
                stream = space["DailySignal"]()
                live = [
                    stream.step(r.Index.date(), r.Open, r.High, r.Low, r.Close, r.Volume)
                    for r in df.iloc[:n].itertuples()
                ]
                if not np.allclose(full[:n], live, rtol=0, atol=1e-10) or not np.array_equal(
                    full[:n], upstream(owner, rule, df.iloc[:n])
                ):
                    raise ValueError((name, mode, n, np.flatnonzero(full[:n] != live)[:4]))

            if not ((full >= -1) & (full <= 1)).all():
                raise ValueError("invalid weight")
            if job.get("weights_only"):
                results[key][mode] = full.astype(int).tolist()
                if not np.array_equal(full, results[key][mode]):
                    raise ValueError("Non-integral target")
                continue
            orders = []
            cash, held, pending, prior = 100000.0, 0, 0, 0
            for w, o, c in zip(full, df.Open, df.Close, strict=True):
                if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                    cash -= pending * o + abs(pending) * o * 0.0005
                    held += pending
                pending = int((cash + held * c) * w / c) - held
                prior = c
                orders.append(pending)
            results[key][mode] = orders
    print(json.dumps(results))


def generate(roots):
    rules = {}
    files = {}
    for owner in PROJECTS:
        root = roots[owner]
        for r, row, logic in records(owner, root):
            rules[r["id"]] = (owner, r["name"], row["path"], logic)
            for path in row["sourceFiles"]:
                if path.endswith(".py"):
                    files[path] = read(root, r["revision"], path).decode()
    return bt.isolated(
        reference,
        {
            "markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES},
            "rules": rules,
            "files": files,
        },
    )


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={r[-1] for r in PROJECTS.values()},
        short_frameworks={"QSP"},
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
