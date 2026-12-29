"""Read-only views of verified per-account ledgers. No strategy or original data required."""

import csv
from hashlib import sha256
from pathlib import Path

from .archive import group_keys, verified_summary
from .ledger import Cycle, Fill, Mark
from .market import iso

DIMENSIONS = ("symbol", "start", "end", "sample", "months", "scenario", "rule")
TABLES = {"daily": Mark, "fills": Fill, "cycles": Cycle}


def ledger_digests(root, summary):
    """Hash each rule's rows separately, independent of group IDs and neighboring rules."""
    for key in group_keys(summary):
        group = key["group"]
        by_rule = {name: {} for name in summary["rules"]}
        for table in TABLES:
            states = {name: sha256() for name in by_rule}
            # The first column is always a simple ASCII identifier. All other cells
            # are numbers, ISO dates or leg names, so a record fits on one line.
            with (Path(root) / "books" / group / f"{table}.csv").open("rb") as data:
                next(data, None)
                for line in data:
                    name = line.partition(b",")[0].decode("ascii")
                    if name not in states:
                        raise ValueError(f"unexpected rule in {group}/{table}.csv")
                    states[name].update(line)
            for name, state in states.items():
                by_rule[name][table] = state.digest()
        for name, hashes in by_rule.items():
            yield (group, name), hashes


def _records(folder, table, rule):
    cls = TABLES[table]
    with (folder / f"{table}.csv").open(encoding="utf-8-sig", newline="") as data:
        records = csv.reader(data)
        if next(records, None) != ["rule", *cls._fields]:
            raise ValueError(f"invalid header in {table}.csv")
        for values in records:
            if not values or values[0] != rule:
                continue
            yield cls(
                *(
                    kind(value)
                    for kind, value in zip(cls.__annotations__.values(), values[1:], strict=True)
                )
            )


def inspect_account(directory, group, rule, *, day=None):
    """Inspect one close. Final open-cycle results appear only on the last day."""
    summary = verified_summary(directory)
    row = next((r for r in summary["results"] if r["group"] == group and r["rule"] == rule), None)
    if row is None:
        raise ValueError("unknown group or rule, choose an account from results.csv")
    day = row["end"] if day is None else iso(day)
    folder = Path(directory) / "books" / row["group"]
    previous = None
    peak = 0
    for mark in _records(folder, "daily", rule):
        peak = max(peak, mark.equity)
        if mark.day == day:
            break
        previous = mark
    else:
        raise ValueError(f"{day} is not a recorded session for this account")

    fills = [item._asdict() for item in _records(folder, "fills", rule) if item.day == day]
    cycles = list(_records(folder, "cycles", rule))
    result = dict(
        schema="stocklab.close.v1",
        experiment=summary["id"],
        group=group,
        **{name: row[name] for name in DIMENSIONS},
        money_unit="USD cents",
        price_unit="USD per share",
        close=mark._asdict(),
        previous_equity=previous.equity if previous else None,
        change=mark.equity - previous.equity if previous else None,
        drawdown=(mark.equity - peak) / peak,
        fills=fills,
        closed_today=[item._asdict() for item in cycles if item.closed == day],
    )
    # A cycle record contains final P&L. Never show it early.
    if day == row["end"]:
        result["open_at_end"] = [item._asdict() for item in cycles if not item.closed]
    return result
