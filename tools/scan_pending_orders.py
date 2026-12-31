"""Inventory basic long-only exit candidates, keeping only the pinned manual ports."""

import argparse
import json
import re
from pathlib import Path
from subprocess import check_output

import import_fmz_signals as fmz
import import_pine_archive as archive
from pine_pending import PENDING
from scan_pine_subset import blobs


def inventory(root, repo):
    paths = (
        check_output(["git", "-C", str(root), "ls-tree", "-rz", "--name-only", repo.COMMIT])
        .decode()
        .split("\0")
    )
    suffix = ".md" if repo is fmz else ".pine"
    for path, text in blobs(root, repo.COMMIT, [p for p in paths if p.endswith(suffix)]):
        if repo is fmz:
            blocks = [
                b
                for b in text.split("```")[1::2]
                if "strategy.entry(" in b and "Mozilla Public License 2.0" in b and "©" in b
            ]
            if len(blocks) != 1 or "/*backtest" not in blocks[0]:
                continue
            source = blocks[0].partition("*/")[2]
        else:
            try:
                source = archive.extract(text)
            except ValueError:
                continue
        code = re.sub(r"//.*", "", source)
        if "strategy.exit(" not in code or "strategy.entry(" not in code:
            continue
        if re.search(
            r"security\(|request\.|timeframe|hour\b|trail_|profit\s*=|loss\s*=|strategy.short|slippage\s*=|strategy.cash|calc_on|process_orders|qty\s*=|pyramiding|strategy\.close",
            code,
        ):
            continue
        yield {
            "repo": repo.REPO,
            "commit": repo.COMMIT,
            "path": path,
            "reviewed": repo is fmz and path in PENDING,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fmz", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidates", type=Path)
    args = parser.parse_args()
    rows = []
    for root, repo in ((args.fmz, fmz), (args.archive, archive)):
        group = list(inventory(root, repo))
        print(repo.REPO, len(group), sum(r["reviewed"] for r in group))
        rows.extend(group)
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    if args.candidates:
        candidates = [r for r in fmz.collect(args.fmz)["entries"] if r["path"] in PENDING]
        if {r["path"] for r in candidates} != {r["path"] for r in rows if r["reviewed"]}:
            raise ValueError("Missing approved source")
        args.candidates.write_text(
            json.dumps({"entries": candidates}, ensure_ascii=False), encoding="utf8"
        )
