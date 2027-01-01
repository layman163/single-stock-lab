"""Compare Rust strategy and account traces to the daily adapters and independent ledger."""

import argparse
import math
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import trendlab_oracle as rust
import verify_daily_bt as bt
from import_daily49 import FRAME, RULES, records, signal
from verify_ampyfin import compare, ledger
from verify_causal_ports import market, studio

ORDERS = bt.ORDERS.with_name("batch49_orders.txt")
verify = partial(bt.verify, frameworks={FRAME})


def stream(name, rows):
    scope = {}
    exec(signal(name, RULES[name][-1]), scope)  # noqa: S102
    live = scope["DailySignal"]()
    qty = 0
    for row in rows:
        buy, sell = live.step(*row)
        order = 1 if not qty and buy else -1 if qty and sell else 0
        qty += order
        yield order


def check_account(rows, trace, cash, fee, slip):
    pending = qty = 0
    for i, (row, values) in enumerate(zip(rows, trace, strict=True)):
        order = values[0]
        if order not in (-1, 0, 1):
            raise ValueError("Invalid order")
        price = row[1] * (1 + pending * slip / 10000) if pending else 0
        charge = price * fee / 10000
        qty += pending
        cash -= price * pending + charge
        expected = [cash, qty, cash + qty * row[4], pending, price, charge]
        if qty not in (0, 1) or not all(
            math.isclose(a, b, rel_tol=0, abs_tol=1e-7)
            for a, b in zip(expected, values[1:], strict=True)
        ):
            raise ValueError((i, expected, values))
        pending = order


def collect(root, prefix):
    ids = {r["entry"].split("_", 1)[1]: r["id"] for r in records(root)}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        rust.build(root, prefix, path)
        # Alternating, widening bars force two entries separated by just one exit.
        sample = [(None, 100, 101, 99, 100, 100)] * 20
        for i in range(5):
            high = 500 * 10**i
            sample.append((None, sample[-1][4], high, 1, 1 if i % 2 == 0 else high, 100))
        extra = rust.run(path, sample)
        if extra["Supertrend"] != extra["Cooldown"] or [x[4] for x in extra["Cooldown"][-3:]] != [
            1,
            -1,
            1,
        ]:
            raise ValueError("Cooldown control")
        print(
            "Cooldown control",
            [(i, t[0], t[4]) for i, t in enumerate(extra["Cooldown"]) if t[0] or t[4]],
        )

        def single(m):
            req = market(m, 768) if m != "demo" else {"source": "demo"}
            rows = studio.history({**req, "years": 0})[1]
            original = rust.run(path, rows)
            if original["Cooldown"] != original["Supertrend"]:
                raise ValueError("cooldown")
            for n in (257, 513):
                cut = rust.run(path, rows[:n])
                if any(cut[k] != v[:n] for k, v in original.items()):
                    raise ValueError("prefix")
            configs = [(100000, 0, 0), (100000, 7, 3)]
            if m == "demo":
                configs.append((10000, 5, 0))
            for cash, fee, slip in configs:
                alt = rust.run(path, rows, cash, fee, slip)
                for key in ids:
                    check_account(rows, alt[key], cash, fee, slip)
                    if [r[0] for r in alt[key]] != [r[0] for r in original[key]]:
                        raise ValueError("cost dependence")
            result = {}
            for key, k in ids.items():
                trace = original[key]
                check_account(rows, trace, 100000, 5, 0)
                tape = [int(r[0]) for r in trace]
                for i, (a, b) in enumerate(zip(tape, stream(key, rows), strict=True)):
                    if a != b:
                        raise ValueError((key, m, i, a, b))
                result[k] = tape
            return result

        modes = [*bt.MODES, "demo"]
        with ThreadPoolExecutor(3) as pool:
            cases = dict(zip(modes, pool.map(single, modes), strict=True))
        return {k: {m: cases[m][k] for m in modes} for k in ids.values()}


def check_demo(data):
    import csv
    import io

    req = {"source": "demo", "years": 0, "action": "run", "fee": 0.05, "stake": 1}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(("Date", "Open", "High", "Low", "Close", "Volume"))
    writer.writerows(studio.history(req)[1])
    catalog = {r["id"]: r for r in bt.oss_catalog.load()["entries"]}

    def check(k):
        r = catalog[k]
        for cash in (10000, 100000):
            exp = ledger({"prices": buf.getvalue()}, data[k]["demo"], initial=cash)
            if exp["rejected"]:
                raise ValueError("Margin changed original")
            actual = studio.handle(
                {**req, "cash": cash, "code": r["code"], "entry": r["entry"], "params": r["params"]}
            )
            compare(exp, actual)
            print(r["entry"], cash, len(exp["fills"]), min(exp["equity"]), flush=True)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(check, data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "prefix", "proofs"):
        p.add_argument(arg, type=Path)
    p.add_argument("--write", action="store_true")
    p.add_argument("--demo", action="store_true")
    args = p.parse_args()
    all_data = collect(args.root, args.prefix)
    data = {k: {m: t[m] for m in bt.MODES} for k, t in all_data.items()}
    print(verify(data, args.proofs), "verified ledgers")
    if args.write:
        ORDERS.write_text(bt.encode(data))
    if ORDERS.read_text() != bt.encode(data):
        raise ValueError("Rust orders changed")
    if args.demo:
        check_demo(all_data)
