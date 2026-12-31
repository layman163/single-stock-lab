"""Interpret the reviewed Pine expressions as series, independently of streaming ports."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily26 import MODULES, PROJECTS, VT_OWNER, read, records

ORDERS = bt.ORDERS.with_name("batch26_orders.txt")


def reference():
    confine()  # noqa: F821
    import ast
    import io
    import operator
    import re

    import pandas as pd

    job = json.load(sys.stdin)

    def series(source, df):
        # Only reviewed assignments. No compilation or evaluation of Pine source.
        env = {k: df[k] for k in ("open", "high", "low", "close", "volume")}

        def previous(x):
            return x.shift(1) if isinstance(x, pd.Series) else x

        def cci(x, n):
            deviation = x.rolling(n).apply(lambda w: abs(w - w.mean()).mean(), raw=True)
            return (x - x.rolling(n).mean()) / (0.015 * deviation)

        def mfi(x, n):
            raw = x * df.volume
            up = raw.where(x.diff() > 0, 0.0).rolling(n).sum()
            down = raw.where(x.diff() < 0, 0.0).rolling(n).sum()
            return 100 - 100 / (1 + up / down)

        def rsi(x, n):
            def smooth(y):
                seed = y.rolling(n).mean().iloc[n : n + 1]
                return (
                    pd.concat([seed, y.iloc[n + 1 :]])
                    .ewm(alpha=1 / n, adjust=False)
                    .mean()
                    .reindex(x.index)
                )

            change = x.diff()
            return 100 - 100 / (1 + smooth(change.clip(lower=0)) / smooth((-change).clip(lower=0)))

        def stoch(x, h, l, n):
            floor = l.rolling(n, min_periods=1).min()
            return 100 * (x - floor) / (h.rolling(n, min_periods=1).max() - floor)

        ops = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Lt: operator.lt,
            ast.Gt: operator.gt,
            ast.Eq: operator.eq,
        }
        functions = {
            "ta.sma": lambda x, n: (
                x.dropna().rolling(n).apply(lambda a: sum(a) / n, raw=True).reindex(x.index).ffill()
            ),
            "ta.ema": lambda x, n: x.ewm(span=n, adjust=False, ignore_na=True).mean(),
            "ta.crossover": lambda x, y: (x > y) & (previous(x) <= previous(y)),
            "ta.crossunder": lambda x, y: (x < y) & (previous(x) >= previous(y)),
            "ta.change": lambda x: x.diff(),
            "ta.cum": lambda x: x.fillna(0).cumsum(),
            "ta.highest": lambda x, n: x.rolling(n, min_periods=1).max(),
            "ta.lowest": lambda x, n: x.rolling(n, min_periods=1).min(),
            "ta.cci": cci,
            "ta.rsi": rsi,
            "ta.stoch": stoch,
            "ta.mfi": mfi,
            "math.abs": abs,
        }

        def value(n):
            if isinstance(n, ast.Constant) and type(n.value) in (int, float):
                return n.value
            if isinstance(n, ast.Name):
                return env[n.id]
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
                return -value(n.operand)
            if isinstance(n, ast.BinOp):
                return ops[type(n.op)](value(n.left), value(n.right))
            if isinstance(n, ast.Compare) and len(n.ops) == 1:
                return ops[type(n.ops[0])](value(n.left), value(n.comparators[0]))
            if isinstance(n, ast.BoolOp):
                result = value(n.values[0])
                for part in n.values[1:]:
                    term = value(part)
                    result = (result & term) if isinstance(n.op, ast.And) else (result | term)
                return result
            if (
                isinstance(n, ast.Subscript)
                and isinstance(n.slice, ast.Constant)
                and n.slice.value in (1, 2)
            ):
                return value(n.value).shift(n.slice.value)
            if isinstance(n, ast.Call):
                func = ast.unparse(n.func)
                if func in ("input.int", "input.float"):
                    return value(n.args[0])
                if not n.keywords:
                    return functions[func](*(value(a) for a in n.args))
            raise ValueError("Unsupported expression")

        header, body = source.split("initial_capital=1000)")
        if not all(
            x in header
            for x in (
                "//@version=5",
                "default_qty_type=strategy.percent_of_equity",
                "default_qty_value=100,",
            )
        ):
            raise ValueError("Wrong order policy")
        lines = [
            line.strip() for line in body.splitlines() if line.strip() and not line.startswith("//")
        ]
        while not lines[0].startswith("if "):
            key, expr = lines.pop(0).split(" = ")
            env[key] = value(ast.parse(expr, mode="eval").body)
        gates = [s for s in lines if s.startswith(("if ", "strategy."))]
        buy = re.fullmatch(r"if (\w+) and strategy.position_size == 0", gates[0])[1]
        sell = re.fullmatch(r"if (\w+) and strategy.position_size == 0", gates[2])[1]
        if gates != [
            f"if {buy} and strategy.position_size == 0",
            'strategy.entry("Long", strategy.long)',
            f"if {sell} and strategy.position_size == 0",
            'strategy.entry("Short", strategy.short)',
            f"if {sell} and strategy.position_size > 0",
            'strategy.close("Long")',
            f"if {buy} and strategy.position_size < 0",
            'strategy.close("Short")',
        ]:
            raise ValueError("Order paths changed")
        if (env[buy] & env[sell]).any():
            raise ValueError(("Simultaneous signals", header[:70], (env[buy] & env[sell]).sum()))
        return (env[buy].astype(int) - env[sell].astype(int)).tolist()

    import types

    import numpy as np

    for name, code in job["modules"].items():
        module = types.ModuleType("src." + name)
        sys.modules[module.__name__] = module
        exec(code, module.__dict__)  # noqa: S102

    def targets(source, df):
        prices = pd.DataFrame({"Close": df.close, "Adj Close": df.close, "Open": df.open})
        vol = sys.modules["src.volatility"].calculate_ewma_volatility(df.close)
        w = sys.modules["src.strategies"].volatility_targeting(vol.Volatilidad_EWMA)
        weights = w.reindex(df.index).fillna(0).tolist()
        actual = sys.modules["src.backtest_open"].backtest_next_open(prices, w)
        if actual["Exposicion objetivo de la apertura"].tolist() != [0] + weights[:-1]:
            raise ValueError("Next open targets differ")
        return weights

    result = {}
    for key, (source, logic) in job["rules"].items():
        space = {}
        exec(logic, space)  # noqa: S102
        result[key] = {}
        for mode, prices in job["markets"].items():
            df = pd.read_csv(
                io.StringIO(prices),
                converters={k: float for k in ("Open", "Close", "High", "Low", "Volume")},
            )
            df.columns = df.columns.str.lower()
            strategy = space["DailySignal"]()
            stream = [
                strategy.step(None, r.open, r.high, r.low, r.close, r.volume)
                for r in df.itertuples()
            ]
            weighted = source == job["modules"]["strategies"]
            evaluate = targets if weighted else series
            original = evaluate(source, df)
            for n in (257, 513, 768):
                if not np.allclose(original[:n], stream[:n], atol=1e-10, rtol=0) or original[
                    :n
                ] != evaluate(source, df.iloc[:n]):
                    raise ValueError(
                        (key, mode, n, [i for i in range(n) if stream[i] != original[i]][:6])
                    )
            orders = []
            cash, held, pending, prior = 100000.0, 0, 0, 0
            for w, o, c in zip(original, df.open, df.close, strict=True):
                if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                    cash -= pending * o + abs(pending) * o * 0.0005
                    held += pending
                pending = 0
                if weighted:
                    pending = int((cash + held * c) * w / c) - held
                elif not held and w:
                    if cash <= 0:
                        raise ValueError("Nonpositive equity")
                    pending = int(cash // c) * w
                elif held * w < 0:
                    pending = -held
                prior = c
                orders.append(pending)
            result[key][mode] = orders
    print(json.dumps(result))


def generate(roots):
    return bt.isolated(
        reference,
        {
            "markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES},
            "modules": {
                m: read(roots[VT_OWNER], PROJECTS[VT_OWNER][1], f"src/{m}.py").decode()
                for m in MODULES
            },
            "rules": {
                rec["id"]: (read(root, rec["revision"], rec["path"]).decode(), logic)
                for owner in PROJECTS
                for root in [roots[owner]]
                for rec, _, logic in records(owner, root)
            },
        },
    )


def verify(data, proofs=None):
    return bt.verify(data, proofs, frameworks={"Eterna", "EwmaVT"}, short_frameworks={"Eterna"})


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
