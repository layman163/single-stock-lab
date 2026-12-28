"""Shared local signal loading and ledger exports."""

import csv
import hashlib
import importlib.util
import json
import sys

from .ledger import Fill, Mark


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_factory(path):
    spec = importlib.util.spec_from_file_location("stocklab_user_signal", path)
    if path.suffix != ".py" or not spec or not spec.loader:
        raise ValueError("--custom expects a trusted Python source file")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    # Load the current source even if a rapid edit left a same-sized cached file.
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    factory = getattr(module, "Signal", None)
    if not callable(factory):
        raise ValueError("custom file needs a Signal class with on_close(bar)")
    return factory


def write_rows(path, header, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(header)
        out.writerows(rows)


def save(directory, meta, books, rolling, custom):
    directory.mkdir(parents=True, exist_ok=False)
    for filename, cls, attr in (("daily", Mark, "path"), ("fills", Fill, "fills")):
        write_rows(
            directory / (filename + ".csv"),
            ["rule", *cls._fields],
            ((k, *row) for k, b in books.items() for row in getattr(b, attr)),
        )
    if rolling:
        write_rows(directory / "rolling.csv", list(rolling[0]), (r.values() for r in rolling))
    if custom:
        (directory / "signal.py.txt").write_bytes(custom.read_bytes())
    # The summary is the completion marker. Never overwrite an existing run.
    (directory / "summary.json").write_text(
        json.dumps(meta, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
