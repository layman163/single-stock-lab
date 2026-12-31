"""Replay pinned SysStrat strategy, default sizer and vectorized engine offline."""

import argparse
import json
import sys
from pathlib import Path

import verify_daily_bt as bt
from import_daily28 import MODULES, PROJECTS, path_of, read, records

ORDERS = bt.ORDERS.with_name("batch28_orders.txt")


def reference():
    confine()  # noqa: F821
    import csv
    import io
    import types

    import numpy as np
    import pandas as pd

    job = json.load(sys.stdin)

    def load(name, source):
        mod = types.ModuleType("sysstrat." + name)
        sys.modules[mod.__name__] = mod
        exec(source, mod.__dict__)  # noqa: S102
        return mod

    modules = {m: load(m, src) for m, src in job["modules"].items()}
    asset = modules["core.asset"].Asset
    capital = modules["core.capital"].Capital()
    engine = modules["engine.vectorized"].VectorizedEngine(capital)
    results = {}
    for key, (name, cls, source, logic) in job["rules"].items():
        rule = getattr(load("strategies." + name, source), cls)
        space = {}
        exec(logic, space)  # noqa: S102
        results[key] = {}
        for mode, prices in job["markets"].items():
            bars = [
                tuple(float(r[k]) for k in ("Open", "High", "Low", "Close", "Volume"))
                for r in csv.DictReader(io.StringIO(prices))
            ]
            close = pd.Series([b[3] for b in bars])
            stock = asset("TEST", close)
            base = engine.run(rule(), stock)
            targets = engine.position_sizer.calculate_position(base.signal, capital, stock)
            if not np.array_equal(base.positions, targets.shift(1).fillna(0)):
                raise ValueError("Upstream position timing")
            for fee, slip in ((0.0005, 0), (0.02, 0.001)):
                stress = engine.run(
                    rule(), asset("TEST", close, commission_rate=fee, slippage_rate=slip)
                )
                cost = base.positions.diff().abs() * close.shift(1) * (fee + slip)
                if not (
                    stress.signal.equals(base.signal)
                    and stress.positions.equals(base.positions)
                    and np.allclose(
                        base.daily_pnl - stress.daily_pnl, cost.fillna(0), atol=1e-7, rtol=0
                    )
                ):
                    raise ValueError((name, mode, "cost feedback"))
            for n in (257, 513, 768):
                stream = space["DailySignal"]()
                live = [max(-2, min(2, stream.step(None, *r))) for r in bars[:n]]
                qty = [round(100000 * w / c) for w, c in zip(live, close[:n], strict=True)]
                prefix = engine.run(rule(), asset("TEST", close[:n]))
                if not prefix.signal.equals(base.signal[:n]) or not prefix.positions.equals(
                    base.positions[:n]
                ):
                    raise ValueError((name, mode, n, "upstream prefix"))
                if not np.allclose(live, prefix.signal, atol=1e-7, rtol=0) or not np.array_equal(
                    qty, targets[:n]
                ):
                    raise ValueError(
                        (
                            name,
                            mode,
                            n,
                            [
                                (i, w, float(prefix.signal[i]))
                                for i, w in enumerate(live)
                                if abs(w - prefix.signal[i]) > 1e-7 or qty[i] != targets[i]
                            ][:2],
                        )
                    )
            orders = []
            cash, held, pending, prior = 100000.0, 0, 0, 0
            for target, (o, _, _, c, _) in zip(targets, bars, strict=True):
                if pending and (pending < 0 or cash >= max(o, prior) * pending * 1.0005):
                    cash -= pending * o + abs(pending) * o * 0.0005
                    held += pending
                pending = int(target) - held
                prior = c
                orders.append(pending)
            results[key][mode] = orders
    print(json.dumps(results))


def generate(roots):
    (owner,) = PROJECTS
    root = roots[owner]
    rev = PROJECTS[owner][1]
    rules = {
        r["id"]: (r["name"], r["class"], read(root, rev, r["path"]).decode(), logic)
        for r, _, logic in records(owner, root)
    }
    result = {}
    for start in range(0, len(rules), 3):
        result.update(
            bt.isolated(
                reference,
                {
                    "markets": {m: bt.market(m, 768)["prices"] for m in bt.MODES},
                    "modules": {m: read(root, rev, path_of(m)).decode() for m in MODULES},
                    "rules": {k: rules[k] for k in list(rules)[start : start + 3]},
                },
            )
        )
    return result


def verify(data, proofs=None):
    return bt.verify(data, proofs, frameworks={"SysStrat"}, short_frameworks={"SysStrat"})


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
