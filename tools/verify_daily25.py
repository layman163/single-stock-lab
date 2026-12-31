"""Compare original daily position functions and next-open tickets inside the isolated runner."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily25 import FILES, PROJECTS, read, records

ORDERS = bt.ORDERS.with_name("batch25_orders.txt")


def reference():
    confine()  # noqa: F821
    import ast
    import io
    import types

    import pandas as pd

    job = json.load(sys.stdin)
    src = job["src"]

    def load(name, body, **kwargs):
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        mod.__dict__.update(kwargs)
        exec(body, mod.__dict__)  # noqa: S102
        return mod

    load("config", src["src/config.py"])
    load("indicators", src["src/indicators.py"])
    st = load("strategy", src["src/strategy.py"])
    back = load("engine", src["src/backtest.py"].replace("import yfinance as yf", ""))
    notebook = json.loads(src["backtest.ipynb"])
    tree = ast.parse(
        next(
            "".join(c["source"])
            for c in notebook["cells"]
            if "def macd_rule(" in "".join(c["source"])
        )
    )
    tree.body = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef)
        and n.name in ("macd_rule", "bollinger_rule", "confirmation_rule")
    ]
    rules = load("rules", compile(tree, "notebook", "exec"), st=st, bt=back)

    class Order:
        BUY = 1
        SELL = -1

        @staticmethod
        def open(symbol, otype, price, volume, time):
            events.append((time, otype * volume, price))
            return types.SimpleNamespace(type=otype, volume=volume)

        @staticmethod
        def close(position, price, time):
            events.append((time, -position.type * position.volume, price))

    load("quantdom", "", AbstractStrategy=object, Order=Order, Portfolio=types.SimpleNamespace())
    three = load("three", src["examples/simple_strategies.py"])
    data = {}
    for key, (name, logic) in job["rules"].items():
        data[key] = {}
        adapter = load("adapter", logic)
        for mode, prices in job["markets"].items():
            df = pd.read_csv(
                io.StringIO(prices),
                index_col="Date",
                parse_dates=True,
                converters={k: float for k in ("Open", "High", "Low", "Close", "Volume")},
            )
            df["Adj Close"] = df.Close
            stream = adapter.DailySignal()
            actual = [
                stream.step(None, r.Open, r.High, r.Low, r.Close, r.Volume) for r in df.itertuples()
            ]
            for n in (768, 257, 513):
                part = df.iloc[:n]
                if name == "ThreeBarStrategy":
                    agent = three.ThreeBarStrategy()
                    agent.symbol = "TEST"
                    agent.init()
                    events = []
                    targets = []
                    for i, r in enumerate(part.itertuples()):
                        agent.handle(types.SimpleNamespace(time=i, open=r.Open, close=r.Close))
                        targets.append(
                            agent.signal * agent.volume
                            if agent.signal
                            else agent.last_position.type * agent.last_position.volume
                            if agent.last_position
                            else 0
                        )
                    expected = []
                    last = 0
                    for i, t in enumerate(targets[:-1]):
                        if t != last:
                            if last:
                                expected.append((i + 1, -last, part.Open.iloc[i + 1]))
                            expected.append((i + 1, t, part.Open.iloc[i + 1]))
                        last = t
                    if expected != events:
                        raise ValueError("Original ticket mismatch")
                else:
                    positions, _ = getattr(rules, name)(part)
                    targets = positions.tolist()
                if targets != actual[:n]:
                    raise ValueError(
                        (name, mode, n, next(i for i in range(n) if targets[i] != actual[i]))
                    )
                if n == 768:
                    data[key][mode] = [
                        int(t - prev) for t, prev in zip(targets, [0] + targets[:-1], strict=True)
                    ]
    print(json.dumps(data))


def generate(roots):
    job = {"markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES}, "rules": {}, "src": {}}
    for owner, (_, revision, *_, framework) in PROJECTS.items():
        root = roots[owner]
        for rec, _, logic in records(owner, root):
            job["rules"][rec["id"]] = (rec["name"], logic)
        for path in FILES[framework]:
            if path.startswith(("src/", "examples/")) or path.endswith("ipynb"):
                job["src"][path] = read(root, revision, path).decode()
    return bt.isolated(reference, job)


def tickets(req, tape):
    # The independent account values use the net delta. Split each reversal
    # back into its original two equal, same-price proportional-fee legs.
    expected = bt.ledger(req, tape, allow_short=True)
    if expected["rejected"]:
        raise ValueError("Cannot split rejected reversal")
    fills = []
    for i, q, p, fee, kind in expected["fills"]:
        if abs(q) not in (100, 200):
            raise ValueError("Invalid lot")
        legs = int(abs(q) / 100)
        fills.extend([[i, q / legs, p, fee / legs, kind]] * legs)
    expected["fills"] = fills
    return expected


def verify(data, proofs=None):
    rows = [r for r in bt.oss_catalog.load()["entries"] if r["framework"] == "Quantdom"]
    (row,) = rows
    daily = dict(data)
    orders = daily.pop(row["id"])
    count = bt.verify(daily, proofs, frameworks={"DailyTA"}, short_frameworks={"DailyTA"})
    if set(orders) != set(bt.MODES):
        raise ValueError("Missing mode")
    for mode, tape in orders.items():
        if len(tape) != 768:
            raise ValueError("Incomplete tape")
        req = bt.market(mode, 768)
        account = tickets(req, tape)
        check = row["prefixChecks"][mode]
        if (
            check["rejected"]
            or len(account["fills"]) != check["fills"]
            or bt.digest([(r[0], r[1] > 0) for r in account["fills"]]) != check["directions"]
        ):
            raise ValueError("Ticket count or directions")
        if proofs:
            path = hashlib.sha256(
                (row["id"] + bt.digest(req) + check["sha256"]).encode()
            ).hexdigest()
            proof = json.loads((proofs / path).read_bytes())
            if bt.digest(proof) != check["sha256"]:
                raise ValueError("Proof mismatch")
            bt.compare(account, proof)
        count += 1
    return count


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
