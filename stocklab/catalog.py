"""Optional, disposable SQLite search index for verified local experiment directories."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from .archive import list_runs, verified_summary
from .artifacts import digest

INDEX = ".stocklab.sqlite3"
APPLICATION = int.from_bytes(b"SLAB", "big")
VERSION = 1
SCHEMA = """
CREATE TABLE runs (
    name TEXT PRIMARY KEY, id TEXT NOT NULL, state TEXT NOT NULL,
    manifest TEXT NOT NULL, marker TEXT NOT NULL
);
CREATE TABLE accounts (
    name TEXT NOT NULL REFERENCES runs(name),
    group_id TEXT NOT NULL, symbol TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
    sample TEXT NOT NULL, months INTEGER NOT NULL, scenario TEXT NOT NULL, rule TEXT NOT NULL,
    ret REAL NOT NULL, dd REAL NOT NULL, orders INTEGER NOT NULL, fee_usd REAL NOT NULL,
    PRIMARY KEY (name, group_id, rule)
);
CREATE INDEX by_symbol ON accounts(symbol, rule);
CREATE INDEX by_rule ON accounts(rule, scenario, sample, months);
"""
COLUMNS = (
    "group",
    "symbol",
    "start",
    "end",
    "sample",
    "months",
    "scenario",
    "rule",
    "ret",
    "dd",
    "orders",
    "fee_usd",
)


def _markers(root):
    """Cheap inventory check. A full ledger check is explicit at search time."""

    def signature(path):
        return digest(path) if path.is_file() else ""

    return {
        p.parent.name: (signature(p), signature(p.with_name("integrity.json")))
        for p in sorted(root.glob("*/manifest.json"))
        if not p.parent.is_symlink() and p.parent.resolve().parent == root
    }


@contextmanager
def _readonly(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a local index file, run 'stocklab experiment index' first")
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if (
                db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION
                or db.execute("PRAGMA user_version").fetchone()[0] != VERSION
            ):
                raise ValueError("unrecognized index file, refusing to use or overwrite it")
            db.execute("SELECT name, id, state, manifest, marker FROM runs LIMIT 0")
            db.execute("SELECT name, group_id, rule FROM accounts LIMIT 0")
            yield db
    except sqlite3.Error as exc:
        raise ValueError("invalid or unreadable index, check the local database file") from exc


def _check_current(root, markers):
    if _markers(root) != markers:
        raise ValueError("experiment folders changed, rebuild with 'stocklab experiment index'")


def _populate(db, root, markers):
    db.execute(f"PRAGMA application_id={APPLICATION}")
    db.execute(f"PRAGMA user_version={VERSION}")
    db.executescript(SCHEMA)
    skipped = {}
    total = accounts = 0
    states = {row["name"]: row["state"] for row in list_runs(root)}
    for name, signatures in markers.items():
        state = states.get(name, "invalid")
        summary = None
        if state == "complete":
            try:
                summary = verified_summary(root / name)
            except (OSError, ValueError):
                state = "damaged"
        run_id = summary["id"] if summary else ""
        db.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?)", (name, run_id, state, *signatures))
        if not summary:
            skipped[name] = state
            continue
        rows = summary["results"]
        db.executemany(
            "INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ((name, *(row[key] for key in COLUMNS)) for row in rows),
        )
        total += 1
        accounts += len(rows)
    db.commit()
    return dict(runs=total, accounts=accounts, skipped=skipped)


def build_index(root="runs"):
    """Verify each complete run and publish a fresh index in one filesystem operation."""
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("expected an existing directory of experiments")
    target = root / INDEX
    if target.exists() or target.is_symlink():
        with _readonly(target):
            pass
    previous = digest(target) if target.is_file() else None
    markers = _markers(root)
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp) / INDEX
        try:
            with closing(sqlite3.connect(stage)) as db:
                result = _populate(db, root, markers)
        except sqlite3.Error as exc:
            raise ValueError("could not build the local experiment index") from exc
        _check_current(root, markers)
        if target.is_symlink() or (digest(target) if target.is_file() else None) != previous:
            raise ValueError("index changed while rebuilding, retry")
        stage.replace(target)
    return result


def _verify_rows(root, rows):
    """Check the entire contributing runs and confirm displayed values still match."""
    for name in sorted({r["name"] for r in rows}):
        summary = verified_summary(root / name)
        originals = {(r["group"], r["rule"]): r for r in summary["results"]}
        for r in rows:
            if r["name"] != name:
                continue
            original = originals.get((r["group"], r["rule"]))
            if (
                r["id"] != summary["id"]
                or not original
                or any(r[k] != original[k] for k in COLUMNS)
            ):
                raise ValueError("indexed result differs from its archive, rebuild the index")


def search_index(
    root="runs",
    *,
    run=None,
    symbol=None,
    rule=None,
    sample=None,
    scenario=None,
    months=None,
    limit=25,
    offset=0,
    verify=False,
):
    """Query the cache without opening any user code. Pagination follows stable account keys."""
    if (
        type(limit) is not int
        or not 1 <= limit <= 1000
        or type(offset) is not int
        or not 0 <= offset < 2**63
    ):
        raise ValueError("limit must be 1 to 1000 and offset must be nonnegative")
    if months is not None and (type(months) is not int or not 0 <= months < 2**63):
        raise ValueError("months must be nonnegative")
    root = Path(root).resolve()
    filters = dict(
        name=run, symbol=symbol, rule=rule, sample=sample, scenario=scenario, months=months
    )
    selected = {k: v for k, v in filters.items() if v is not None}
    source = " FROM accounts JOIN runs USING(name) WHERE runs.state = 'complete'"
    if selected:
        source += " AND " + " AND ".join(key + " = ?" for key in selected)
    values = tuple(selected.values())
    with _readonly(root / INDEX) as db:
        markers = {
            name: (m, i) for name, m, i in db.execute("SELECT name, manifest, marker FROM runs")
        }
        _check_current(root, markers)
        skipped = dict(
            db.execute("SELECT name, state FROM runs WHERE state != 'complete' ORDER BY name")
        )
        total = db.execute("SELECT COUNT(*)" + source, values).fetchone()[0]
        db.row_factory = sqlite3.Row
        cursor = db.execute(
            'SELECT name, id, group_id AS "group", symbol, start, end, sample, months, '
            "scenario, rule, ret, dd, orders, fee_usd"
            + source
            + " ORDER BY name, group_id, rule LIMIT ? OFFSET ?",
            (*values, limit, offset),
        )
        rows = [dict(r) for r in cursor]
    if verify:
        _verify_rows(root, rows)
    return dict(
        schema="stocklab.search.v1",
        total=total,
        offset=offset,
        limit=limit,
        archives_checked=bool(verify),
        skipped=skipped,
        accounts=rows,
    )
