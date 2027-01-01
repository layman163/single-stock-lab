"""Verify original scoring and weight paths before integer execution."""

import argparse
import ast
from functools import partial
from pathlib import Path

import verify_daily39 as prior
from import_daily64 import PROJECTS, records

ledger = prior.ledger

bt = prior.bt
ORDERS = prior.ORDERS.with_name("batch64_orders.txt")


def replay(payload):
    # Only imports and audited class definitions reach the isolated process.
    files = {}
    for path, raw in payload["files"].items():
        tree = ast.parse(raw)
        tree.body = [
            n
            for n in tree.body
            if isinstance(n, (ast.Import, ast.ImportFrom))
            or (
                isinstance(n, ast.ClassDef)
                and (path != payload["path"] or n.name == payload["name"])
            )
        ]
        files[path] = ast.unparse(tree)
    return bt.isolated(prior.reference, {**payload, "files": files})


generate = partial(prior.generate, projects=PROJECTS, build=records, replay=replay)
verify = partial(prior.verify, projects=PROJECTS)
verify_demo = partial(prior.verify_demo, generate_targets=generate)
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        parser.add_argument(owner, type=Path)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    data = generate(vars(args))
    print(verify(data, args.proofs), "verified ledgers")
    if args.write:
        ORDERS.write_text(bt.encode(data))
    elif ORDERS.read_text() != bt.encode(data):
        raise ValueError("Source orders differ")
    if args.demo:
        verify_demo(vars(args))
