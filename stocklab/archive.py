"""Read-only verification and atomic publication of local experiment outputs."""

import hashlib
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .artifacts import BOOK_FILES, digest, source_name, write_rows
from .reports import aggregate, paired_rows, report

SCHEMA = "stocklab.experiment.v1"
OUTPUTS = ("results.csv", "statistics.csv", "report.md", "summary.json")


def encode(data):
    return json.dumps(data, indent=2, allow_nan=False) + "\n"


def identifier(plan):
    return hashlib.sha256(encode({k: v for k, v in plan.items() if k != "id"}).encode()).hexdigest()


def group_keys(plan):
    groups = product(plan["symbols"], plan["intervals"], plan["scenarios"])
    for n, (symbol, interval, scenario) in enumerate(groups, 1):
        yield dict(
            group=f"g{n:04d}",
            symbol=symbol,
            start=interval["start"],
            end=interval["end"],
            sample=interval["sample"],
            months=interval["months"],
            scenario=scenario,
        )


def checksum(directory, group):
    parts = [encode(group)] + [digest(directory / f) for f in BOOK_FILES]
    return hashlib.sha256("".join(parts).encode()).hexdigest()


def checkpoint(directory, group):
    try:
        expected = (directory / "complete.sha256").read_text(encoding="ascii")
        if expected == checksum(directory, group):
            data = json.loads((directory / "summary.json").read_text(encoding="utf8"))
            results = data.pop("results")
            if data == group and isinstance(results, dict):
                return results
    except (FileNotFoundError, UnicodeError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def load_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"missing or invalid {path.name}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"invalid {path.name}")
    return data


def compare_plan(expected, actual):
    if actual != expected:
        fields = sorted(
            k
            for k in expected.keys() | actual.keys()
            if k != "id" and expected.get(k) != actual.get(k)
        )
        raise ValueError(
            "inputs or settings changed ("
            + ", ".join(fields or ["id"])
            + "), choose a fresh output directory"
        )


def publish(out, plan, rows, signatures):
    if len(rows) != plan["comparisons"]:
        raise ArithmeticError("incomplete experiment")
    summary = dict(**plan, results=rows, statistics=aggregate(rows))
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        for field in ("results", "statistics"):
            records = summary[field]
            write_rows(stage / (field + ".csv"), list(records[0]), (r.values() for r in records))
        (stage / "report.md").write_text(report(summary), encoding="utf8", newline="\n")
        (stage / "summary.json").write_text(encode(summary), encoding="utf8", newline="\n")
        checks = dict(
            experiment=plan["id"], groups=signatures, files={k: digest(stage / k) for k in OUTPUTS}
        )
        (stage / "integrity.json").write_text(encode(checks), encoding="utf8", newline="\n")
        for name in (*OUTPUTS, "integrity.json"):
            (stage / name).replace(out / name)
    return summary


def verify_archive(directory):
    """Verify internal consistency without importing a strategy or reading original inputs."""
    root = Path(directory)
    plan = load_json(root / "manifest.json")
    if plan.get("schema") != SCHEMA:
        raise ValueError("verification requires a v0.3 experiment archive")
    if plan.get("id") != identifier(plan):
        raise ValueError("manifest.json checksum mismatch")
    checks = load_json(root / "integrity.json")
    if checks.get("experiment") != plan["id"]:
        raise ValueError("integrity.json belongs to a different experiment")
    try:
        for name in OUTPUTS:
            if checks["files"][name] != digest(root / name):
                raise ValueError(f"{name} checksum mismatch")
        for key, expected in plan["inputs_sha256"].items():
            if key == "custom" or key.startswith("signal/"):
                name = key.removeprefix("signal/")
                if digest(root / source_name(name)) != expected:
                    raise ValueError(f"{name} signal snapshot changed")
        summary = load_json(root / "summary.json")
        stats, rows = summary.pop("statistics"), summary.pop("results")
        if summary != plan or len(rows) != plan["comparisons"]:
            raise ValueError("summary.json does not match the manifest")
        count = 0
        for key in group_keys(plan):
            name = key["group"]
            folder = root / "books" / name
            results = checkpoint(folder, dict(experiment=plan["id"], **key))
            if results is None or list(results) != plan["rules"]:
                raise ValueError(f"incomplete or damaged group {name}")
            if checks["groups"].get(name) != (folder / "complete.sha256").read_text(
                encoding="ascii"
            ):
                raise ValueError(f"group {name} changed since publication")
            for row in paired_rows(key, results):
                if row != rows[count]:
                    raise ValueError(f"summary mismatch in group {name}")
                count += 1
        if count != len(rows) or len(checks["groups"]) * len(plan["rules"]) != count:
            raise ValueError("unexpected group or account count")
        if aggregate(rows) != stats:
            raise ValueError("aggregate statistics mismatch")
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError("malformed experiment archive") from exc
    return dict(id=plan["id"], groups=len(checks["groups"]), comparisons=count, verified=True)


def list_runs(root, *, symbol=None, rule=None):
    """A malformed experiment must not hide the remaining runs."""
    for path in sorted(Path(root).glob("*/manifest.json")):
        try:
            plan = load_json(path)
            if not {"id", "comparisons", "engine_sha256"} <= plan.keys():
                continue
            if not isinstance(plan["id"], str) or type(plan["comparisons"]) is not int:
                raise ValueError("invalid experiment metadata")
            if (symbol and symbol not in plan["symbols"]) or (rule and rule not in plan["rules"]):
                continue
            folder = path.parent
            current = plan.get("schema") == SCHEMA
            if current and plan["id"] != identifier(plan):
                raise ValueError("manifest mismatch")
            status = "partial"
            if (folder / "summary.json").is_file() and (
                not current or (folder / "integrity.json").is_file()
            ):
                status = "complete" if current else "legacy"
            yield dict(
                name=folder.name, id=plan["id"], state=status, comparisons=plan["comparisons"]
            )
        except (ValueError, KeyError, TypeError):
            yield dict(name=path.parent.name, id="", state="invalid", comparisons=None)


def experiment_status(directory):
    """Inspect each planned group, including partially written experiment folders."""
    root = Path(directory)
    plan = load_json(root / "manifest.json")
    if plan.get("schema") != SCHEMA or plan.get("id") != identifier(plan):
        raise ValueError("invalid v0.3 experiment manifest")
    missing, damaged = [], []
    completed = 0
    for key in group_keys(plan):
        name = key["group"]
        path = root / "books" / name
        if not path.is_dir():
            missing.append(name)
        else:
            saved = checkpoint(path, dict(experiment=plan["id"], **key))
            if saved is not None and list(saved) == plan["rules"]:
                completed += 1
            else:
                damaged.append(name)
    result = dict(
        id=plan["id"],
        completed_groups=completed,
        completed_comparisons=completed * len(plan["rules"]),
        comparisons=plan["comparisons"],
        missing=missing,
        damaged=damaged,
    )
    state = "damaged" if damaged else "partial"
    if not damaged and not missing and (root / "integrity.json").is_file():
        try:
            verify_archive(root)
            state = "complete"
        except (OSError, ValueError):
            state = "damaged"
    return dict(**result, state=state)
