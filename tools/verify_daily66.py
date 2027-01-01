"""Replay reviewed Xiao classes through the original cost and signal oracle."""

import argparse
import ast
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily32 import ROOT, read
from import_daily66 import OWNER, PROJECTS, records
from verify_causal_ports import studio
from verify_daily32 import reference

ORDERS = bt.ORDERS.with_name("batch66_orders.txt")


def definitions(raw):
    tree = ast.parse(raw)
    tree.body = [
        n
        for n in tree.body
        if isinstance(n, (ast.Import, ast.ImportFrom, ast.ClassDef, ast.FunctionDef))
    ]
    return ast.unparse(tree)


def generate(roots, markets=None, workers=2):
    root = roots[OWNER]
    if markets is None:
        markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    files = {}
    rules = {}
    for r, row, logic in records(OWNER, root):
        rules[r["id"]] = (r["name"], row["path"], logic)
        for path in row["sourceFiles"]:
            if path.endswith(".py") and path not in files:
                files[path] = definitions(read(root, r["revision"], path))

    def replay(job):
        mode, group = job
        deps = {rule[1] for rule in group.values()}
        sources = {
            k: v
            for k, v in files.items()
            if k in deps or k.endswith(("/base.py", "/engine.py", "/metrics.py"))
        }
        return mode, bt.isolated(
            reference,
            {"root": ROOT, "markets": {mode: markets[mode]}, "rules": group, "files": sources},
        )

    keys = list(rules)
    jobs = [
        (m, {k: rules[k] for k in keys[i : i + 6]}) for m in markets for i in range(0, len(keys), 6)
    ]
    data = {k: {} for k in rules}
    with ThreadPoolExecutor(workers) as pool:
        for m, result in pool.map(replay, jobs):
            for key, value in result.items():
                data[key][m] = value[m]
    return data


def verify(data, proofs=None):
    frameworks = {PROJECTS[OWNER][-1]}
    return bt.verify(data, proofs, frameworks=frameworks, short_frameworks=frameworks)


def verify_demo(roots):
    req = {"source": "demo", "years": 0, "action": "run", "stake": 1, "fee": 0.05}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(("Date", "Open", "High", "Low", "Close", "Volume"))
    writer.writerows(studio.history(req)[1])
    markets = {"demo": buf.getvalue()}
    data = generate(roots, markets)
    rows = {r["id"]: r for r in bt.oss_catalog.load()["entries"]}

    def check(k):
        row = rows[k]
        stats = []
        for cash in (10000, 100000):
            expected = bt.ledger(
                {"prices": markets["demo"]}, data[k]["demo"], allow_short=True, initial=cash
            )
            if expected["rejected"]:
                raise ValueError("Delta tape requires explicit rejection handling")
            actual = studio.handle(
                {**req, **{f: row[f] for f in ("entry", "code", "params")}, "cash": cash}
            )
            bt.compare(expected, actual)
            stats.append((len(expected["fills"]), expected["rejected"], min(expected["equity"])))
        if (
            "、".join(f"{f}/{r}" for f, r, _ in stats) not in row["note"]
            or "、".join(f"{m:.0f}" for _, _, m in stats) not in row["note"]
        ):
            raise ValueError("Demo disclosure mismatch")
        return row["entry"], stats

    with ThreadPoolExecutor(2) as pool:
        for item in pool.map(check, data):
            print(*item, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(OWNER, type=Path)
    p.add_argument("proofs", type=Path)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    data = generate(vars(args))
    print(verify(data, args.proofs), "verified ledgers")
    if args.write:
        ORDERS.write_text(bt.encode(data))
    elif ORDERS.read_text() != bt.encode(data):
        raise ValueError("Source orders differ")
    verify_demo(vars(args))
