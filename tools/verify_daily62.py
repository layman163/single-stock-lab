"""Verify original scoring and weight paths before integer execution."""

import argparse
from functools import partial
from pathlib import Path

import verify_daily39 as prior
import verify_daily44 as liang
import verify_daily46 as daily
from import_daily62 import PROJECTS, records

ledger = prior.ledger

bt = prior.bt
ORDERS = prior.ORDERS.with_name("batch62_orders.txt")


def replay(payload):
    if payload["path"].startswith("src/strategies/"):
        return bt.isolated(prior.reference, payload)
    if payload["path"] == "src/strategies.py":
        return liang.replay(payload)
    return daily.replay(payload)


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
