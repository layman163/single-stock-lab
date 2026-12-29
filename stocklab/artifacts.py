"""Shared local signal loading and ledger exports."""

import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from .ledger import Cycle, Fill, Mark
from .rules import check_name

BOOK_FILES = ("summary.json", "daily.csv", "fills.csv", "cycles.csv")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_files(custom, signals):
    sources = {"custom": Path(custom)} if custom else {}
    sources.update({check_name(k): Path(v) for k, v in (signals or {}).items()})
    if any(p.suffix != ".py" for p in sources.values()):
        raise ValueError("each signal must be a trusted .py file")
    return sources


def source_key(name):
    return "custom" if name == "custom" else "signal/" + check_name(name)


def source_name(name):
    return "signal.py.txt" if name == "custom" else "signal-" + check_name(name) + ".py.txt"


def archive_sources(directory, sources, hashes):
    for name, path in sources.items():
        saved = directory / source_name(name)
        if not saved.exists():
            with saved.open("xb") as file:
                file.write(path.read_bytes())
        if digest(saved) != hashes[source_key(name)]:
            raise ValueError(f"{name} signal snapshot changed")


def load_factory(path, *, expected=None, name="custom"):
    source = path.read_bytes()
    if expected and hashlib.sha256(source).hexdigest() != expected:
        raise ValueError("custom source changed after preflight")
    spec = importlib.util.spec_from_file_location(f"stocklab_user_signal_{name}", path)
    if path.suffix != ".py" or not spec or not spec.loader:
        raise ValueError("--custom expects a trusted Python source file")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    # Load the current source even if a rapid edit left a same-sized cached file.
    exec(compile(source, str(path), "exec"), module.__dict__)
    factory = getattr(module, "Signal", None)
    if not callable(factory):
        raise ValueError("custom file needs a Signal class with on_close(bar)")
    return factory


def write_rows(path, header, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(header)
        out.writerows(rows)


def save(directory, meta, books, rolling, custom, signals=None):
    directory.mkdir(parents=True, exist_ok=False)
    for filename, cls, attr in (
        ("daily", Mark, "path"),
        ("fills", Fill, "fills"),
        ("cycles", Cycle, "cycles"),
    ):
        write_rows(
            directory / (filename + ".csv"),
            ["rule", *cls._fields],
            ((k, *row) for k, b in books.items() for row in getattr(b, attr)),
        )
    if rolling:
        write_rows(directory / "rolling.csv", list(rolling[0]), (r.values() for r in rolling))
    if custom or signals:
        archive_sources(directory, source_files(custom, signals), meta["inputs_sha256"])
    # The summary is the completion marker. Never overwrite an existing run.
    (directory / "summary.json").write_text(
        json.dumps(meta, indent=2, allow_nan=False) + "\n", encoding="utf8", newline="\n"
    )
