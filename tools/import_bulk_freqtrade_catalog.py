#!/usr/bin/env python3
"""Inventory and selectively validate additional licensed Freqtrade strategy sources.

Source files are parsed as text, never imported. Candidate inventory is separate
from the public catalog; only verified sandbox results can become runnable.
"""

# SPDX-License-Identifier: GPL-3.0-only
import argparse
import ast
import copy
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from import_community_catalog import ft_port, sha, check_license
from import_expanded_catalog import ICHIMOKU_HELPER, KELTNER_HELPER, VWAP_HELPER

ROOT = Path(__file__).resolve().parents[1]
RESTRICTED = re.compile(
    r"all rights reserved|non[ -]commercial|proprietary|not for redistribution|no redistribution",
    re.I,
)
SECRET = re.compile(r"(?:api[_-]?key|password|token|client_secret)\s*[:=]\s*['\"][^'\"]{8,}", re.I)


class Normalize(ast.NodeTransformer):
    def visit_Constant(self, node):
        # Numerical tuning variants share a signal family; retain labels and logic.
        if type(node.value) in (float, int, complex):
            return ast.copy_location(ast.Constant(value=0), node)
        return node

    def visit_FunctionDef(self, node):
        node = self.generic_visit(node)
        if (
            node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            node.body = node.body[1:]
        return node


def fingerprint(code):
    tree = ast.parse(code)
    logic = next(
        (n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "_SourceSignals"), None
    )
    if logic is None:
        return None
    declared = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
        and getattr(node, "name", None) not in ("_Parameter", "qtpylib", "_SourceSignals")
        and not getattr(node, "name", "").startswith("FT_")
    ]
    # Ignore differences in common wrapper and numeric parameters while retaining
    # actual function/control structures and non-numeric indicator identifiers.
    relevant = ast.Module(body=[*declared, logic], type_ignores=[])
    return hashlib.sha256(
        ast.dump(Normalize().visit(copy.deepcopy(relevant)), include_attributes=False).encode()
    ).hexdigest()


def collect(catalog, source, repo, prefix, tech, output):
    scopes = {
        "https://github.com/freqtrade/freqtrade-strategies": "user_data/strategies",
        "https://github.com/davidzr/freqtrade-strategies": "strategies",
    }
    if scopes.get(repo) != prefix:
        raise ValueError("Unexpected source or strategy directory")
    check_license(source, "GNU GENERAL PUBLIC LICENSE")
    license_path = source / "LICENSE"
    if license_path.is_symlink() or "Version 3, 29 June 2007" not in license_path.read_text():
        raise ValueError("Expected GPLv3 checkout")
    commit = sha(source)
    pins = {(s["repository"], s["commit"]) for s in catalog["sources"]}
    if (repo, commit) not in pins or ("https://github.com/freqtrade/technical", tech) not in pins:
        raise ValueError("Unpinned adapter or source")
    if subprocess.check_output(["git", "-C", str(source), "status", "--porcelain", "--ignored"]):
        raise ValueError("Use a clean pinned checkout")
    old_paths = {r["sourceUrl"] for r in catalog["entries"]}
    fingerprints = {fingerprint(r["code"]) for r in catalog["entries"] if r.get("code")}
    entries = []
    summary = Counter()
    for path in sorted((source / prefix).rglob("*.py")):
        if path.is_symlink() or not path.resolve().is_relative_to(source.resolve()):
            raise ValueError("Unexpected source link")
        rel = path.relative_to(source / prefix).as_posix()
        url = f"{repo}/blob/{commit}/{prefix}/{rel}"
        if url in old_paths:
            summary["existing"] += 1
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
            tree = ast.parse(text)
        except (UnicodeError, SyntaxError, ValueError):
            summary["unparseable"] += 1
            continue
        cls = [
            c
            for c in tree.body
            if isinstance(c, ast.ClassDef) and any("IStrategy" in ast.unparse(b) for b in c.bases)
        ]
        if not cls:
            summary["not_strategy"] += 1
            continue
        if (
            RESTRICTED.search(text)
            or SECRET.search(text)
            or re.search(
                r"(?im)SPDX-License-Identifier:|__license__\s*=|CC[ -]BY|Mozilla Public License",
                text,
            )
        ):
            summary["license_or_secret_review"] += 1
            continue
        if "chikou_span" in re.sub(r"(?m)^\s*#.*$", "", text):
            summary["future_chikou_review"] += 1
            continue
        # Only documented, previously tested helper adaptations are reused.
        helpers = ""
        if re.search(r"\bichimoku\(", text):
            helpers += ICHIMOKU_HELPER
        if "qtpylib.keltner_channel(" in text:
            helpers += KELTNER_HELPER
        if "qtpylib.rolling_vwap(" in text:
            helpers += VWAP_HELPER
        row = ft_port(
            source,
            rel,
            cls[0].name,
            commit,
            tech,
            repo=repo,
            path_prefix=prefix,
            extra_helpers=helpers,
            framework="Freqtrade 社区" if prefix == "strategies" else "Freqtrade",
        )
        if row.get("code"):
            row["code"] = (
                row["code"]
                .replace("qtpylib.keltner_channel(", "_keltner(")
                .replace("qtpylib.rolling_vwap(", "_rolling_vwap(")
            )
            row["code"] = re.sub(
                r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}", "[see original source]", row["code"]
            )
            # NumPy 2 removed legacy NaN aliases. Restrict the change to
            # these four reviewed files from the pinned community tree.
            if prefix == "strategies" and row["entry"] in {
                "FT_MostOfAll", "FT_DIV_v1", "FT_cryptohassle", "FT_SuperTrend"
            }:
                row["code"] = re.sub(r"\bnp\.(?:NaN|NAN)\b", "np.nan", row["code"])
            sig = fingerprint(row["code"])
            if sig in fingerprints:
                summary["duplicate_signal_family"] += 1
                continue
            fingerprints.add(sig)
            row["fingerprint"] = sig
        summary[row["status"]] += 1
        entries.append(row)
    output.write_text(
        json.dumps(
            {
                "source": {"repository": repo, "commit": commit, "license": "GPL-3.0-only"},
                "summary": summary,
                "entries": entries,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )
    print(repo, dict(summary), flush=True)
    return entries


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--repo", required=True)
    p.add_argument("--prefix", default="strategies")
    p.add_argument("--technical-commit", required=True)
    p.add_argument(
        "--catalog", type=Path, default=ROOT / "tools/web/static/opensource-strategies.json"
    )
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if not re.fullmatch(
        r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", a.repo
    ) or not re.fullmatch(r"[a-f0-9]{40}", a.technical_commit):
        raise SystemExit("Expected pinned GitHub source")
    sys.path.insert(0, str(ROOT / "tools/web"))
    import oss_catalog

    if a.catalog.name != oss_catalog.MANIFEST:
        raise SystemExit("Expected catalog manifest")
    data = oss_catalog.load(a.catalog.parent)
    collect(data, a.source, a.repo, a.prefix, a.technical_commit, a.output)


if __name__ == "__main__":
    main()
