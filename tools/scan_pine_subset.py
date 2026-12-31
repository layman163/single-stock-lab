"""Reproduce round-three and round-four static screening. Never run upstream scripts."""

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import import_fmz_signals as fmz
import import_pine_signals as pine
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


def scan(pine_root, fmz_root, stateful=False):
    reference = (Path(__file__).resolve().parents[1] / "docs/oss-round2.md").read_text(
        encoding="utf8"
    )
    pending = {}
    for line in reference.splitlines():
        if line.startswith("| [") and ("待逐条" in line or "订单、退出" in line):
            path = line.split(pine.COMMIT + "/")[1].split(")")[0]
            pending[path] = "signal" if "待逐条" in line else "order"
    for path, source in blobs(pine_root, pine.COMMIT, pending):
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
    parser.add_argument("--stateful", action="store_true")
    args = parser.parse_args()
    if args.candidates:
        entries = [
            r
            for r in ([] if args.stateful else pine.collect(args.pine)["entries"])
            if r["entry"].removeprefix("Pine_") in pine.SUBSET
        ]
        selected = fmz.STATEFUL if args.stateful else fmz.REVIEWED
        entries.extend(r for r in fmz.collect(args.fmz)["entries"] if r["path"] in selected)
        args.candidates.write_text(
            json.dumps({"entries": entries}, ensure_ascii=False), encoding="utf8"
        )
    rows = list(scan(args.pine, args.fmz, args.stateful))
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    print(Counter((kind, result == "syntax pass only") for kind, _, result in rows))
