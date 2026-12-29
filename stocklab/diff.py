"""Pair two verified runs by economic identity, independent of row and group order."""

from collections import Counter
from operator import itemgetter
from pathlib import Path

from .archive import encode, new_export, verified_summary
from .artifacts import write_rows
from .audit import DIMENSIONS, ledger_digests
from .ledger import cents

KEY = itemgetter(*DIMENSIONS)
CONDITIONS = (
    "version",
    "engine_sha256",
    "demo",
    "benchmark",
    "exchange",
    "indicators",
    "libraries",
    "calendar_checked",
    "snapshot_calendar",
    "initial_base",
    "fx",
    "warmup_sessions",
    "holdout_from",
)
STATES = ("unchanged", "changed", "incompatible", "left_only", "right_only")
METRICS = ("ret", "dd", "fee_usd", "orders")


def _conditions(summary, row):
    hashes = summary["inputs_sha256"]
    rule = row["rule"]
    source = "custom" if rule == "custom" else "signal/" + rule
    return dict(
        **{key: summary[key] for key in CONDITIONS},
        assumptions=summary["scenarios"][row["scenario"]],
        prices=hashes["prices/" + row["symbol"]],
        calendar=hashes.get("calendar"),
        benchmark_data=hashes.get("benchmark"),
        signal=hashes.get(source),
    )


def _indexed(directory):
    summary = verified_summary(directory)
    ledgers = dict(ledger_digests(directory, summary))
    indexed = {}
    for row in summary["results"]:
        key = KEY(row)
        if key in indexed:
            raise ValueError("ambiguous account key in experiment")
        indexed[key] = (row, _conditions(summary, row), ledgers[row["group"], row["rule"]])
    return summary, indexed


def _fields(a, b):
    return sorted(k for k in a.keys() | b.keys() if k not in a or k not in b or a[k] != b[k])


def _pair(key, a, b):
    left, right = a[0] if a else {}, b[0] if b else {}
    conditions, metrics, ledgers = [], [], []
    if not (a and b):
        state = "left_only" if a else "right_only"
    else:
        conditions = _fields(a[1], b[1])
        metrics = [k for k in _fields(left, right) if k != "group"]
        ledgers = _fields(a[2], b[2])
        state = "changed" if metrics or ledgers else "unchanged"
        if conditions:
            state = "incompatible"
    paired = state in ("unchanged", "changed")
    row = dict(
        zip(DIMENSIONS, key, strict=True),
        left_group=left.get("group"),
        right_group=right.get("group"),
        state=state,
        conditions=conditions,
        metrics=metrics,
        ledgers=ledgers,
    )
    for name in METRICS:
        row["left_" + name] = left.get(name)
        row["right_" + name] = right.get(name)
    row["ret_delta_pp"] = (right["ret"] - left["ret"]) * 100 if paired else None
    row["dd_delta_pp"] = (right["dd"] - left["dd"]) * 100 if paired else None
    row["fee_delta_usd"] = (
        (cents(right["fee_usd"]) - cents(left["fee_usd"])) / 100 if paired else None
    )
    row["orders_delta"] = right["orders"] - left["orders"] if paired else None
    return row


def diff_experiments(left, right, *, out=None):
    """Return account comparisons. Incompatible or absent accounts never get deltas."""
    if out is not None and Path(out).exists():
        raise FileExistsError("choose a fresh directory for the comparison")
    before, a = _indexed(left)
    after, b = _indexed(right)
    rows = [_pair(k, a.get(k), b.get(k)) for k in sorted(a.keys() | b.keys())]
    counts = Counter(r["state"] for r in rows)
    result = dict(
        schema="stocklab.diff.v1",
        left_id=before["id"],
        right_id=after["id"],
        left_snapshot=before["snapshot_id"],
        right_snapshot=after["snapshot_id"],
        counts={state: counts[state] for state in STATES},
        comparable=counts["unchanged"] + counts["changed"],
        equivalent=counts["unchanged"] == len(rows),
        accounts=rows,
    )
    if out is not None:
        _save(result, Path(out))
    return result


def diff_report(result):
    counts = result["counts"]
    lines = [
        f"# Account comparison · {result['left_id'][:12]} → {result['right_id'][:12]}",
        "",
        " | ".join(f"{name}: {count}" for name, count in counts.items()),
        "",
        "Positive changes mean higher return or smaller drawdown (right minus left, pp). "
        "No deltas for missing accounts or different conditions.",
    ]
    differences = [r for r in result["accounts"] if r["state"] != "unchanged"]
    if differences:
        lines.extend(
            [
                "",
                "| Symbol | Period | Sample | Window | Scenario | Rule | State | Return Δ | DD Δ | Differences |",
                "|---|---|---|---|---|---|---|---:|---:|---|",
            ]
        )
        for row in differences[:20]:
            horizon = f"{row['months']}m" if row["months"] else "period"
            changes = row["conditions"] or row["metrics"] + row["ledgers"]
            ret = row["ret_delta_pp"]
            dd = row["dd_delta_pp"]
            deltas = "— | —" if ret is None else f"{ret:+.4f} | {dd:+.4f}"
            lines.append(
                f"| {row['symbol']} | {row['start']} – {row['end']} | {row['sample']} | {horizon} "
                f"| {row['scenario']} | {row['rule']} | {row['state']} | {deltas} | {', '.join(changes) or '—'} |"
            )
        if len(differences) > 20:
            lines.extend(
                ["", f"Showing 20 of {len(differences)} differences. Use `--json` for all rows."]
            )
    return "\n".join(lines) + "\n"


def _save(result, out):
    rows = result["accounts"]
    with new_export(out) as folder:
        write_rows(
            folder / "diff.csv",
            list(rows[0]),
            ([" ".join(v) if isinstance(v, list) else v for v in row.values()] for row in rows),
        )
        (folder / "diff.json").write_text(encode(result), encoding="utf8", newline="\n")
        (folder / "report.md").write_text(diff_report(result), encoding="utf8", newline="\n")
