"""Inventory pinned MIT strategies and broker requirements without executing Pine."""

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from import_community_catalog import sha
from pine_persistent import persistent
from pine_subset import require
from scan_pine_subset import blobs, classify

REPO = "https://github.com/sidechairhq/pine-strategies-backtested"
COMMIT = "7c2269a54c1ce42c2a6ec0f22d15012e0224fefb"
LICENSE_SHA = "6a6126a40992d638aee00f36e7ed7fd7e5905428a7df6f44b43f88d41a4866cf"


def inventory(root):
    require(sha(root) == COMMIT, "Unexpected Sidechair revision")
    files = (
        subprocess.check_output(["git", "-C", str(root), "ls-tree", "-rz", "--name-only", COMMIT])
        .decode()
        .split("\0")
    )
    paths = [p for p in files if p.endswith(".pine") and not p.startswith("indicators/")]
    license_text, readme = [s for _, s in blobs(root, COMMIT, ["LICENSE", "README.md"])]
    require(
        hashlib.sha256(license_text.encode()).hexdigest() == LICENSE_SHA
        and "The strategies are MIT licensed" in readme,
        "Unexpected license or scope",
    )
    for path, source in blobs(root, COMMIT, paths):
        if "strategy.entry(" not in source:
            continue
        require(
            "\ufffd" not in source and "Mozilla Public License" not in source, "Ambiguous source"
        )
        code = re.sub(r"//.*", "", source)
        settings = dict(
            re.findall(
                r"\b(slippage|margin_long|margin_short|process_orders_on_close)\s*=\s*([\w.]+)",
                code,
            )
        )
        yield {
            "path": path,
            "sourceUrl": f"{REPO}/blob/{COMMIT}/{path}",
            "sourceSha256": hashlib.sha256(source.encode()).hexdigest(),
            "license": "MIT",
            "notice": "Copyright (c) 2026 Sidechair",
            "settings": settings,
            "priceExit": "strategy.exit(" in code,
            "syntax": classify(source, persistent),
            "status": "unverified",
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = list(inventory(args.root))
    args.output.write_text(
        json.dumps(
            {"revision": COMMIT, "licenseSha256": LICENSE_SHA, "inventory": rows},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf8",
    )
    print(len(rows), Counter(r["syntax"] for r in rows))
    print("Slippage ticks", Counter(r["settings"].get("slippage") for r in rows))
    print(
        "Market on close", sum(r["settings"].get("process_orders_on_close") == "true" for r in rows)
    )
    print("Price exits", sum(r["priceExit"] for r in rows))
