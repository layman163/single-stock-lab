"""Compare signed upstream market orders to the three isolated StockLab ledgers."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify_daily_bt as bt
from import_bt_cohort import BENCH, BIT, DIP, FIN, PROJECTS, records

ORDERS = bt.ORDERS.with_name("cohort_orders.txt")


def generate(roots):
    markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    tasks = [
        (rec, src) for owner in PROJECTS for rec, row, src in records(owner, roots[owner]) if row
    ]

    def replay(task):
        rec, src = task
        owner = rec["owner"]
        return rec["id"], bt.isolated(
            bt.reference,
            {
                "name": rec["name"],
                "source": src,
                "percent": False,
                "fractional": owner == BIT,
                "all_in": owner == FIN,
                "params": DIP if owner == FIN else {},
                "markets": markets,
            },
        )

    with ThreadPoolExecutor(3) as pool:
        return dict(pool.map(replay, tasks))


def verify(data, proofs=None):
    return bt.verify(
        data,
        proofs,
        frameworks={v[-1] for v in PROJECTS.values()},
        short_frameworks={PROJECTS[BENCH][-1]},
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
