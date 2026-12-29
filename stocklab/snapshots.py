"""Versioned local daily bars. No source paths or credentials in the metadata."""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from .artifacts import digest, write_rows
from .indicators import library_versions
from .market import EXCHANGES, FIELDS, Bar, exchange_days, month_limit, read_calendar, read_market

SCHEMA = "stocklab.snapshot.v1"


@dataclass(frozen=True)
class Snapshot:
    metadata: dict
    series: dict[str, tuple[Bar, ...]]
    calendar: frozenset[str] | None


def _identifier(info):
    raw = json.dumps(info, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def _source(label):
    if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", label):
        raise ValueError("source must be a short label, not a path or URL")
    return label


def _columns(bar):
    # Derived levels and month-end flags must be rebuilt after a merge.
    return (
        bar.day,
        bar.op,
        bar.high,
        bar.low,
        bar.close,
        bar.volume,
        bar.split,
        bar.dividend,
        bar.pay,
    )


def _price(root, i):
    # Never interpret a filename from the manifest. Symbols may be device names on Windows.
    return root / f"series-{i:04d}.csv"


def _file_summary(path, bars):
    return dict(
        sha256=digest(path),
        sessions=len(bars),
        start=bars[0].day,
        end=bars[-1].day,
        splits=sum(b.split != 1 for b in bars),
        dividends=sum(b.dividend > 0 for b in bars),
    )


def _read(root, count, source, parent, benchmark, kind, versions):
    calendar = None
    cal = dict(kind=kind, libraries=versions)
    if kind != "unchecked":
        if kind not in (*EXCHANGES, "csv"):
            raise ValueError("invalid calendar kind")
        path = root / "sessions.csv"
        calendar = read_calendar(path)
        cal.update(
            sha256=digest(path), sessions=len(calendar), start=min(calendar), end=max(calendar)
        )
    series, files = {}, {}
    for i in range(1, count + 1):
        path = _price(root, i)
        symbol, bars = read_market(path, calendar=calendar)
        if symbol in series:
            raise ValueError(f"duplicate symbol {symbol}")
        series[symbol] = bars
        files[symbol] = _file_summary(path, bars)
    if benchmark is not None and benchmark not in series:
        raise ValueError("missing benchmark data")
    if not set(series) - {benchmark}:
        raise ValueError("snapshot needs at least one tradable symbol")
    info = dict(
        schema=SCHEMA,
        source=_source(source),
        parent=parent,
        currency="USD",
        timezone="America/New_York",
        interval="1d",
        basis="unadjusted",
        benchmark=benchmark,
        calendar=cal,
        series=files,
    )
    info["id"] = _identifier(info)
    return Snapshot(info, series, calendar)


def load_snapshot(directory, expected_id=None):
    """Read and verify pinned data. A frozen exchange calendar needs no live provider."""
    root = Path(directory)
    try:
        info = json.loads((root / "snapshot.json").read_text(encoding="utf8"))
        if info["schema"] != SCHEMA or not isinstance(info["series"], dict):
            raise ValueError("unsupported snapshot schema")
        if expected_id is not None and info["id"] != expected_id:
            raise ValueError("snapshot id does not match the pinned id")
        if info["parent"] is not None and not re.fullmatch("[0-9a-f]{64}", info["parent"]):
            raise ValueError("invalid parent snapshot id")
        cal = info["calendar"]
        result = _read(
            root,
            len(info["series"]),
            info["source"],
            info["parent"],
            info["benchmark"],
            cal["kind"],
            cal["libraries"],
        )
        if info != result.metadata or info["id"] != _identifier(
            {k: v for k, v in info.items() if k != "id"}
        ):
            raise ValueError("checksum or metadata mismatch")
        return result
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"invalid snapshot: {exc}") from exc


def _merge(rows, file):
    symbol, bars = read_market(file, allow_single=True)
    days = rows.setdefault(symbol, {})
    for bar in bars:
        record = _columns(bar)
        if days.setdefault(bar.day, record) != record:
            raise ValueError(f"{symbol}: conflicting prices or corporate actions on {bar.day}")
    return symbol


def _calendar(base, rows, calendar, exchange):
    if calendar and exchange:
        raise ValueError("choose either calendar or exchange")
    prev = base.metadata["calendar"]["kind"] if base else "unchecked"
    kind = exchange or ("csv" if calendar else prev)
    if kind != prev and prev != "unchecked":
        raise ValueError("cannot change the calendar source of an existing snapshot")
    if kind == "unchecked":
        return kind, None, {}
    if kind == "csv":
        days = read_calendar(calendar) if calendar else base.calendar
        versions = {}
    else:
        first = min(min(records) for records in rows.values())
        limit = month_limit(max(max(records) for records in rows.values()))
        # A session in the following month proves coverage even for a weekend month end.
        through = (date.fromisoformat(limit) + timedelta(days=14)).isoformat()
        days = exchange_days(kind, first, through)
        versions = library_versions(kind)
    if base and base.calendar:
        lo, hi = min(base.calendar), max(base.calendar)
        if {d for d in days if lo <= d <= hi} != base.calendar:
            raise ValueError("calendar conflicts with the previous snapshot")
    return kind, days, versions


def create_snapshot(
    prices, out, *, base=None, benchmark=None, calendar=None, exchange=None, source=None
):
    """Canonicalize local fragments into a new checked directory. Never edit the parent."""
    root = Path(out)
    if root.exists():
        raise FileExistsError(f"snapshot destination already exists: {root}")
    previous = load_snapshot(base) if base else None
    existing = previous.metadata if previous else {}
    label = _source(source if source is not None else existing.get("source", "local-csv"))
    rows = {}
    if previous:
        for symbol, bars in previous.series.items():
            rows[symbol] = {b.day: _columns(b) for b in bars}
    ref = existing.get("benchmark")
    if not prices and not (previous and benchmark):
        raise ValueError("provide one or more price files")
    for file in prices:
        if _merge(rows, file) == ref:
            raise ValueError("extend the benchmark with --benchmark")
    if benchmark:
        symbols = set(rows) - {ref}
        new = _merge(rows, benchmark)
        if (ref and new != ref) or new in symbols:
            raise ValueError("use a single distinct benchmark across revisions")
        ref = new
    kind, sessions, versions = _calendar(previous, rows, calendar, exchange)
    root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root.parent) as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir()
        if sessions:
            write_rows(stage / "sessions.csv", ["Date"], ((d,) for d in sorted(sessions)))
        for i, (symbol, records) in enumerate(sorted(rows.items()), 1):
            write_rows(_price(stage, i), FIELDS, ((symbol, *records[d]) for d in sorted(records)))
        info = _read(stage, len(rows), label, existing.get("id"), ref, kind, versions).metadata
        (stage / "snapshot.json").write_text(
            json.dumps(info, indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
        if root.exists():
            raise FileExistsError("snapshot destination already exists")
        stage.rename(root)
    return info
