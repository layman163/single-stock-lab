"""Isolated daily direction, cost and standardized daily ledger comparison."""

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_daily32 import ROOT, read
from import_daily34 import OWNER, PROJECTS, records
from verify_daily32 import reference

ORDERS = bt.ORDERS.with_name("batch34_orders.txt")


def reference_source(path, source):
    # The pinned copula module imports scipy.stats but uses NumPy alone.
    # Keep the original digest in the catalog. Never substitute an implementation.
    if path == ROOT + "strategies/stat_arb/copula_arb.py":
        line = "from scipy import stats\n"
        if source.count(line) != 1 or any(
            isinstance(n, ast.Name) and n.id == "stats" for n in ast.walk(ast.parse(source))
        ):
            raise ValueError("Unexpected scipy dependency")
        return source.replace(line, "\n")
    return source


def generate(roots):
    root = roots[OWNER]
    markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    rules = {}
    files = {}
    for r, row, logic in records(OWNER, root):
        rules[r["id"]] = (r["name"], row["path"], logic)
        for path in row["sourceFiles"]:
            if path.endswith(".py") and path not in files:
                files[path] = reference_source(path, read(root, r["revision"], path).decode())

    # Keep the existing sandbox deadline. Each market has a fresh process.
    def replay(mode):
        return bt.isolated(
            reference,
            {"root": ROOT, "markets": {mode: markets[mode]}, "rules": rules, "files": files},
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        outputs = dict(zip(markets, pool.map(replay, markets), strict=True))
    return {key: {mode: result[key][mode] for mode, result in outputs.items()} for key in rules}


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={r[-1] for r in PROJECTS.values()},
        short_frameworks={"XiaoDaily"},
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
