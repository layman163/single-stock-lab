"""Replay MingCe source shares separately from signed and long-only target tapes."""

import argparse
from pathlib import Path

import verify_daily35 as signals
import verify_daily39 as targets
import verify_daily43 as events
import verify_daily65 as vip
import verify_daily_bt as bt
from import_daily67 import PROJECTS, E, M, Q, V, records
from import_daily_bt import read

ORDERS = bt.ORDERS.with_name("batch67_orders.txt")
VECTOR = {k: v for k, v in PROJECTS.items() if k != M}


def weights(roots, markets=None, workers=2):
    if markets is None:
        markets = {m: bt.market(m, 768)["prices"] for m in bt.MODES}
    rules = {}
    files = {}
    for owner in (E, Q):
        for rec, row, logic in records(owner, roots[owner]):
            rules[row["id"]] = [owner, rec["name"][1:], rec["path"], logic]
            for path in row["sourceFiles"]:
                if path.endswith(".py"):
                    files[path] = read(roots[owner], rec["revision"], path).decode()
    data = bt.isolated(
        signals.reference,
        {"files": files, "rules": rules, "markets": markets, "weights_only": True},
    )

    def replay(payload):
        return list(map(int, vip.replay(payload, module="signals")))

    data.update(
        targets.generate(
            roots, markets, workers, projects={V: PROJECTS[V]}, build=records, replay=replay
        )
    )
    return data


def generate(roots):
    return {**events.generate(roots, workers=2, build=records), **weights(roots)}


def verify(data, proofs=None):
    ids = {
        row["id"] for row in bt.oss_catalog.load()["entries"] if row["framework"] == PROJECTS[M][-1]
    }
    return bt.verify(
        {k: v for k, v in data.items() if k in ids}, proofs, frameworks={PROJECTS[M][-1]}
    ) + targets.verify({k: v for k, v in data.items() if k not in ids}, proofs, projects=VECTOR)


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
        raise ValueError("Source tapes differ")
    if args.demo:
        events.verify_demo(vars(args), build=records)
        targets.verify_demo(vars(args), generate_targets=weights)
