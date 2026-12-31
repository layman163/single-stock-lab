"""Compare bounded Pine compiler versions against pinned Git blobs. Never run upstream scripts."""

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import import_fmz_signals as fmz
import import_pine_archive as archive
import import_pine_signals as pine
from pine_daily import daily
from pine_functions import functions
from pine_persistent import persistent
from pine_stateful import parse
from pine_subset import compile_signals, require

SKIP = re.compile(
    r"security\s*\(|request\.|lookahead|strategy\.(?:exit|order|cancel)|"
    r"\b(?:time|hour|minute|session|timestamp|import|timeframe|barstate)\b|"
    r"(?:limit|stop|qty)\s*=|:=|=>|\?",
    re.IGNORECASE,
)


def blobs(root, commit, paths):
    require(pine.sha(root) == commit, "Unexpected revision")
    with subprocess.Popen(
        ["git", "-C", str(root), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as git:
        for path in paths:
            require("\n" not in path and "\r" not in path, "Invalid source path")
            git.stdin.write(f"{commit}:{path}\n".encode())
            git.stdin.flush()
            _, kind, size = git.stdout.readline().split()
            require(kind == b"blob", "Expected file")
            raw = git.stdout.read(int(size))
            require(git.stdout.read(1) == b"\n", "Short read")
            yield path, raw.decode(errors="replace")
        git.stdin.close()
        require(git.wait() == 0, "Git read failed")


def classify(script, compiler=compile_signals):
    try:
        compiler(script)
    except (ValueError, SyntaxError, TypeError) as err:
        return str(err).split(" (")[0]
    return "syntax pass only"


def category(block):
    source = re.sub("//.*", "", re.sub(r"/\*.*?\*/", "", block, flags=re.DOTALL))
    for key, regex in (
        (
            "external",
            r"\bsecurity\s*\(|request\.|lookahead|\b(hour|minute|session|timeframe|second)\b",
        ),
        ("orders", r"strategy\.(exit|order|cancel)|\b(limit|stop|qty)\s*="),
        ("dates", r"\b(time|timestamp)\b"),
        ("state", r"=>|:="),
        ("ternary", r"\?"),
    ):
        if re.search(regex, source, re.IGNORECASE):
            return key
    return "other"


def scan(pine_root, fmz_root, stateful=False, comparison=False, extended=False, mutable=False):
    reference = (Path(__file__).resolve().parents[1] / "docs/oss-round2.md").read_text(
        encoding="utf8"
    )
    pending = {}
    for line in reference.splitlines():
        if line.startswith("| [") and ("待逐条" in line or "订单、退出" in line):
            path = line.split(pine.COMMIT + "/")[1].split(")")[0]
            pending[path] = "signal" if "待逐条" in line else "order"
    for path, source in blobs(pine_root, pine.COMMIT, pending):
        if not comparison:
            yield pending[path], path, classify(source, parse if stateful else compile_signals)
    names = (
        subprocess.check_output(
            ["git", "-C", str(fmz_root), "ls-tree", "-z", "--name-only", fmz.COMMIT]
        )
        .decode()
        .split("\0")
    )
    for path, article in blobs(fmz_root, fmz.COMMIT, [p for p in names if p.endswith(".md")]):
        for block in article.split(chr(96) * 3)[1::2]:
            if not all(
                marker in block for marker in ("Mozilla Public License 2.0", "©", "strategy.entry(")
            ):
                continue
            if comparison:
                header, sep, script = block.partition("*/")

                def status(compiler, script=script, sep=sep, header=header):
                    return (
                        classify(script, compiler)
                        if sep and "/*backtest" in header
                        else "Unknown header"
                    )

                yield (
                    category(block),
                    path,
                    status(functions if mutable else daily if extended else parse),
                    status(persistent if mutable else functions if extended else daily),
                    path in (fmz.STATEFUL | fmz.REVIEWED)
                    or (extended and path in fmz.DAILY)
                    or (mutable and path in fmz.FUNCTIONS),
                    path
                    in (fmz.PERSISTENT if mutable else fmz.FUNCTIONS if extended else fmz.DAILY),
                )
                continue
            if stateful:
                header, sep, script = block.partition("*/")
                if not sep or "/*backtest" not in header:
                    yield "fmz", path, "Unknown header"
                else:
                    yield "fmz", path, classify(script, parse)
                continue
            source = re.sub(r"/\*.*?\*/", "", block, flags=re.DOTALL)
            if SKIP.search(source):
                yield "complex", path, "requires review"
            else:
                yield "simple", path, classify(source.removeprefix(" pinescript").strip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pine", type=Path)
    parser.add_argument("fmz", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidates", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stateful", action="store_true")
    mode.add_argument("--daily", action="store_true")
    mode.add_argument("--functions", type=Path, metavar="ARCHIVE")
    mode.add_argument("--persistent", type=Path, metavar="ARCHIVE")
    mode.add_argument("--history", type=Path, metavar="ARCHIVE")
    args = parser.parse_args()
    if args.history:
        args.persistent = args.history
    if args.persistent:
        args.functions = args.persistent
    if args.functions:
        args.daily = True
    if args.candidates:
        entries = [
            r
            for r in ([] if args.stateful or args.daily else pine.collect(args.pine)["entries"])
            if r["entry"].removeprefix("Pine_") in pine.SUBSET
        ]
        selected = fmz.DAILY if args.daily else fmz.STATEFUL if args.stateful else fmz.REVIEWED
        if args.functions:
            selected = fmz.PERSISTENT if args.persistent else fmz.FUNCTIONS
            paths = archive.PERSISTENT if args.persistent else archive.REVIEWED
            if args.history:
                selected, paths = fmz.HISTORY, {}
            entries.extend(
                r for r in archive.collect(args.functions)["entries"] if r["path"] in paths
            )
        entries.extend(r for r in fmz.collect(args.fmz)["entries"] if r["path"] in selected)
        args.candidates.write_text(
            json.dumps({"entries": entries}, ensure_ascii=False), encoding="utf8"
        )
    rows = list(
        scan(
            args.pine,
            args.fmz,
            args.stateful,
            args.daily,
            bool(args.functions),
            bool(args.persistent),
        )
    )
    if args.functions:
        paths = (
            subprocess.check_output(
                ["git", "-C", str(args.functions), "ls-tree", "-rz", "--name-only", archive.COMMIT]
            )
            .decode()
            .split("\0")
        )
        for path, text in blobs(
            args.functions, archive.COMMIT, [p for p in paths if p.endswith(".pine")]
        ):
            try:
                source = archive.extract(text)
            except ValueError:
                continue
            rows.append(
                (
                    "archive",
                    path,
                    classify(source, functions if args.persistent else daily),
                    classify(source, persistent if args.persistent else functions),
                    bool(args.persistent) and path in archive.REVIEWED,
                    path in (archive.PERSISTENT if args.persistent else archive.REVIEWED),
                )
            )
    if args.history:
        rows = [(*r[:4], r[4] or r[5], r[1] in fmz.HISTORY) for r in rows]
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    if args.daily:
        print("group total previous previous_published current either new_reviewed")
        for kind in sorted({r[0] for r in rows}):
            group = [r for r in rows if r[0] == kind]
            prev = [r for r in group if r[2] == "syntax pass only"]
            print(
                kind,
                len(group),
                len(prev),
                sum(r[4] for r in prev),
                sum(r[3] == "syntax pass only" for r in group),
                sum("syntax pass only" in r[2:4] for r in group),
                sum(r[5] for r in group),
            )
    else:
        print(Counter((kind, result == "syntax pass only") for kind, _, result in rows))
