"""Offline static Git registry intake. Only local, reviewed builders can emit candidates."""

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import import_daily63 as batch
from import_daily63 import L, Q
from import_daily_bt import read
from near_duplicates import identity
from verify_daily63 import bt

MODULES = {
    L: {"src/strategies.py": "STRATEGY_REGISTRY"},
    Q: {"strategies/library.py": "STRATEGIES", "strategies/more.py": "MORE"},
}
HELD = {
    "vol_target_trend": "infer_ppy uses future calendar membership",
    "combined_strategy": "needs an explicit indicator configuration",
    "learning_strategy": "placeholder without a learning model",
    "buy_hold_strategy": "benchmark only, no entry or exit condition",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def registry(raw, key):
    """Literal name -> local function only. Never import or evaluate a repository."""
    tree = ast.parse(raw)
    functions = {}
    assignments = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            if node.name in functions:
                raise ValueError(f"Redefined function: {node.name}")
            functions[node.name] = node
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if not any(isinstance(t, ast.Name) and t.id == key for t in targets):
                continue
            if len(targets) != 1:
                raise ValueError("Shared registry binding requires review")
            assignments.append(node.value)
    if len(assignments) != 1 or not isinstance(assignments[0], ast.Dict):
        raise ValueError(f"Expected one literal registry: {key}")
    refs = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == key]
    if sum(isinstance(n.ctx, ast.Store) for n in refs) != 1:
        raise ValueError("Ambiguous registry binding")
    # Restrict module-level use to the definition. Even a second name can
    # hide a later update. Function bodies may read the registry at runtime.
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            continue
        if any(
            isinstance(n, ast.Name) and n.id == key and not isinstance(n.ctx, ast.Store)
            for n in ast.walk(node)
        ):
            raise ValueError("Registry alias or dynamic use requires review")
    mapping = assignments[0]
    labels = set()
    names = set()
    for label, target in zip(mapping.keys, mapping.values, strict=True):
        if (
            not isinstance(label, ast.Constant)
            or not isinstance(label.value, str)
            or label.value in labels
        ):
            raise ValueError("Dynamic or duplicate registry key")
        labels.add(label.value)
        if not isinstance(target, ast.Name) or target.id not in functions:
            raise ValueError(f"Unresolved registry entry: {label.value}")
        if target.id in names:
            raise ValueError(f"Alias of {target.id} requires review")
        names.add(target.id)
        func = functions[target.id]
        if func.lineno >= mapping.lineno or func.decorator_list:
            raise ValueError("Unresolved or decorated function requires review")
        for stmt in tree.body:
            if isinstance(stmt, ast.FunctionDef):
                continue
            if any(
                (
                    isinstance(x, ast.Name)
                    and x.id == func.name
                    and isinstance(x.ctx, (ast.Store, ast.Del))
                )
                or (isinstance(x, ast.alias) and (x.asname or x.name.split(".")[0]) == func.name)
                or (isinstance(x, (ast.ClassDef, ast.AsyncFunctionDef)) and x.name == func.name)
                for x in ast.walk(stmt)
            ):
                raise ValueError("Rebound registry function requires review")
        yield {
            "label": label.value,
            "function": func.name,
            "lines": [func.lineno, func.end_lineno],
            "signature": ast.unparse(func.args),
            "astSha256": digest(ast.dump(func).encode()),
        }


def inspect(root, repo, sha, modules, license_sha):
    if not re.fullmatch(r"[a-f0-9]{40}", sha) or not re.fullmatch(
        r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repo
    ):
        raise ValueError("Expected repository and full commit")
    actual = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", sha + "^{commit}"], text=True
    ).strip()
    if actual != sha or digest(read(root, sha, "LICENSE")) != license_sha:
        raise ValueError("Revision or license changed, manual review required")
    rows = []
    for path, key in modules.items():
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+\.py", path) or ".." in path or path.startswith("/"):
            raise ValueError("Invalid module path")
        raw = read(root, sha, path)
        for row in registry(raw, key):
            rows.append(
                {
                    **row,
                    "path": path,
                    "registry": key,
                    "sourceSha256": digest(raw),
                    "url": f"https://github.com/{repo}/blob/{sha}/{path}#L{row['lines'][0]}-L{row['lines'][1]}",
                }
            )
    return rows


def collect(roots, base):
    prior = {identity(r): r for r in base if r.get("code")}
    entries = []
    reports = []
    for owner, (project, sha, lic, author, spdx, _) in batch.PROJECTS.items():
        root = roots[owner]
        repo = f"{owner}/{project}"
        rows = inspect(root, repo, sha, MODULES[owner], lic)
        built = batch.importer(owner).collect(root)["entries"]
        mapping = {identity(r): r for r in built}
        if len(mapping) != len(built):
            raise ValueError("Duplicate source definition")
        for row in rows:
            key = identity({**row, "sourceUrl": row["url"], "sourceLines": row["lines"]})
            item = mapping.pop(key, None)
            if item is None:
                row.update(
                    status="review",
                    reason=HELD.get(
                        row["function"], "missing reviewed formula or execution contract"
                    ),
                )
                continue
            if item.get("sourceFunction", row["function"]) != row["function"]:
                raise ValueError("Function identity mismatch")
            row.update(
                id=item["id"],
                dependencies=item["sourceFiles"],
                entry=item["entry"],
                costs=batch.BUILDERS[owner].COSTS[owner],
            )
            if key in prior:
                original = prior[key]
                if any(
                    item[f] != original[f] for f in ("id", "code", "entry", "license", "sourceUrl")
                ):
                    raise ValueError(f"Published definition changed: {item['entry']}")
                row["status"] = "published"
            else:
                if item["status"] != "pending":
                    raise ValueError("Expected pending candidate")
                row["status"] = "pending"
                entries.append(item)
        if mapping:
            raise ValueError("Reviewed definition missing from registry")
        reports.append(
            {
                "repository": repo,
                "commit": sha,
                "license": spdx,
                "licenseSha256": lic,
                "author": author,
                "input": "single daily OHLCV",
                "output": "close target",
                "execution": "DAILY / integer shares / next open / 5 bps",
                "records": rows,
            }
        )
    return reports, entries


def changes(before, after):
    def index(rows):
        return {(r["path"], r["function"]): r["astSha256"] for r in rows}

    old, new = index(before), index(after)
    return [
        {
            "path": p,
            "function": f,
            "change": "added"
            if (p, f) not in old
            else "removed"
            if (p, f) not in new
            else "changed",
        }
        for p, f in sorted(old.keys() | new.keys())
        if old.get((p, f)) != new.get((p, f))
    ]


def review_changes(before, after):
    """Separate function changes from review triggers outside its AST."""

    def index(snapshot):
        return {(r["path"], r["function"]): r for r in snapshot["records"]}

    old, new = index(before), index(after)
    flags = []
    for key in sorted(old.keys() & new.keys()):
        fields = [
            field
            for field in ("sourceSha256", "dependencies", "costs", "label", "registry")
            if old[key].get(field) != new[key].get(field)
        ]
        fields += [
            field
            for field in (
                "licenseSha256",
                "dependencies",
                "execution",
                "contract",
                "input",
                "output",
            )
            if before.get(field) != after.get(field)
        ]
        if fields:
            flags.append({"path": key[0], "function": key[1], "review": sorted(set(fields))})
    return flags


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    for owner in batch.PROJECTS:
        build.add_argument(owner, type=Path)
    build.add_argument("--base", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    scan = sub.add_parser("scan", help="Static review only. Never emits runnable records.")
    scan.add_argument("root", type=Path)
    scan.add_argument("spec", type=Path)
    scan.add_argument("--before", type=Path)
    args = parser.parse_args()
    if args.action == "scan":
        spec = json.loads(args.spec.read_bytes())
        rows = inspect(
            args.root, spec["repository"], spec["commit"], spec["modules"], spec["licenseSha256"]
        )
        result = {**spec, "status": "manual-review", "records": rows}
        if args.before:
            old = json.loads(args.before.read_bytes())
            if old["repository"] != spec["repository"]:
                raise ValueError("Unrelated baseline")
            result["delta"] = changes(old["records"], rows)
            result["reviewChanges"] = review_changes(old, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        reports, entries = collect(vars(args), bt.oss_catalog.load(args.base)["entries"])
        args.output.mkdir(parents=True, exist_ok=False)
        for filename, value in [
            ("repositories.json", reports),
            ("candidates.json", {"entries": entries}),
        ]:
            (args.output / filename).write_text(
                json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8"
            )
        print(len(entries), "pending, require fresh isolated validation")
