"""Discover explicit class methods in a fixed offline Git tree, without importing it."""

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import import_daily64 as batch
from import_daily_bt import read
from near_duplicates import identity
from verify_daily64 import bt


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def methods(raw, method):
    tree = ast.parse(raw)
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        functions = {f.name: f for f in cls.body if isinstance(f, ast.FunctionDef)}
        if method not in functions:
            continue
        f = functions[method]
        yield {
            "class": cls.name,
            "method": method,
            "signature": ast.unparse(f.args),
            "constructor": ast.unparse(functions["__init__"].args)
            if "__init__" in functions
            else None,
            "lines": [cls.lineno, cls.end_lineno],
            "astSha256": sha(ast.dump(cls).encode()),
            "review": risk(f),
        }


def risk(f):
    for n in ast.walk(f):
        if isinstance(n, ast.Call):
            if (
                getattr(n.func, "attr", None) == "shift"
                and n.args
                and isinstance(n.args[0], ast.UnaryOp)
                and isinstance(n.args[0].op, ast.USub)
            ):
                return "future shift requires review"
            if any(
                x.arg == "center" and isinstance(x.value, ast.Constant) and x.value.value
                for x in n.keywords
            ):
                return "centered window"
    return "unverified input, timing and broker requirements"


def notebook(raw, method):
    result = []
    for index, cell in enumerate(json.loads(raw)["cells"]):
        if cell["cell_type"] != "code":
            continue
        text = "".join(cell["source"])
        try:
            entries = list(methods(text, method))
        except SyntaxError:
            entries = [{"review": "non-Python or invalid cell"}]
        result.extend(
            {**entry, "cell": index, "cellSha256": sha(text.encode())} for entry in entries
        )
    return result or [{"review": "no explicit method found"}]


def scan(root, revision, license_hash, folder, method):
    if (
        not re.fullmatch("[a-f0-9]{40}", revision)
        or not re.fullmatch("[a-zA-Z0-9_/]+", folder)
        or folder.startswith("/")
    ):
        raise ValueError("Expected fixed SHA and relative directory")
    if sha(read(root, revision, "LICENSE")) != license_hash:
        raise ValueError("License changed")
    paths = (
        subprocess.check_output(
            ["git", "-C", str(root), "ls-tree", "-rz", "--name-only", revision, "--", folder]
        )
        .decode()
        .split("\0")
    )
    rows = []
    for path in paths:
        if not path.endswith((".py", ".ipynb")):
            continue
        raw = read(root, revision, path)
        try:
            items = notebook(raw, method) if path.endswith(".ipynb") else list(methods(raw, method))
        except SyntaxError:
            items = [{"review": "unparseable module"}]
        rows.extend({**item, "path": path, "sourceSha256": sha(raw)} for item in items)
    return rows


def collect(root, base, batch=batch):
    project, rev, license_hash, author, spdx, _ = batch.PROJECTS[batch.X]
    repo = f"https://github.com/{batch.X}/{project}"
    prior = {identity(r): r for r in base if r.get("code")}
    found = scan(root, rev, license_hash, "src/strategies", "generate_signals")
    candidates, inventory = batch.collect({batch.X: root})
    prepared = {identity(r): r for r in candidates["entries"]}
    if len(prepared) != len(candidates["entries"]):
        raise ValueError("Duplicate class")
    pending = set()
    for row in found:
        row["sourceUrl"] = repo + "/blob/" + rev + "/" + row["path"]
        if "cell" in row or "lines" not in row:
            continue
        key = identity({**row, "sourceLines": row["lines"]})
        candidate = prepared.pop(key, None)
        existing = prior.get(key)
        if candidate:
            if candidate["sourceClass"] != row["class"] or "unverified" not in row["review"]:
                raise ValueError("Review class identity or timing")
            if existing and existing["code"] != candidate["code"]:
                raise ValueError("Published implementation changed")
        item = existing or candidate
        if item:
            row.update(
                id=item["id"],
                entry=item["entry"],
                dependencies=item["sourceFiles"],
                review="published" if existing else "pending",
            )
            if not existing:
                pending.add(item["id"])
        elif row["class"] in {"GapFill", "CommoditySuperCycle"}:
            row["review"] = "inactive on all three probes"
        elif row["class"] == "BaseStrategy":
            row["review"] = "abstract base"
        elif "risk_management/advanced_risk" in row["path"]:
            row["review"] = "sizing class with inactive scorer"
        elif "optimized" in row["path"] or "optimization" in row["path"]:
            row["review"] = "optimized wrapper needs separate dependency audit"
    if prepared:
        raise ValueError("Incomplete class discovery")
    report = {
        "repository": repo,
        "commit": rev,
        "license": spdx,
        "licenseSha256": license_hash,
        "author": author,
        "contract": "Daily OHLCV, raw StrategyScorer direction -> DAILY, next open, integer shares, 5 bps",
        "counts": dict(Counter(r["review"] for r in found)),
        "records": found,
    }
    return (
        report,
        {"entries": [r for r in candidates["entries"] if r["id"] in pending]},
        {
            "records": [r for r in inventory["records"] if r["id"] in pending],
            "counts": {"reviewed": len(pending)},
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    a = sub.add_parser("build")
    a.add_argument("root", type=Path)
    a.add_argument("base", type=Path)
    a.add_argument("out", type=Path)
    a = sub.add_parser("scan")
    a.add_argument("root", type=Path)
    a.add_argument("revision")
    a.add_argument("license_hash")
    a.add_argument("folder")
    a.add_argument("method")
    args = p.parse_args()
    if args.mode == "scan":
        print(
            json.dumps(
                scan(args.root, args.revision, args.license_hash, args.folder, args.method),
                indent=2,
            )
        )
    else:
        result = collect(args.root, bt.oss_catalog.load(args.base)["entries"])
        args.out.mkdir(parents=True, exist_ok=False)
        for name, obj in zip(("classes", "candidates", "inventory"), result, strict=True):
            (args.out / (name + ".json")).write_text(
                json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8"
            )
        print(result[0]["counts"])
