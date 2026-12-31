"""Re-run StocksX upstream scoring and independent daily ledgers."""

import argparse
from functools import partial
from pathlib import Path

import verify_daily39 as prior
from import_daily40 import PROJECTS, records

ledger = prior.ledger

bt = prior.bt
ORDERS = prior.ORDERS.with_name("batch40_orders.txt")
generate = partial(prior.generate, projects=PROJECTS, build=records)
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
