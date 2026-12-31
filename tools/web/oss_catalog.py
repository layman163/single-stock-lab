"""Load the public catalog with optional pinned, bounded strategy shards."""

import ast
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

STATIC = Path(__file__).resolve().parent / "static"
MANIFEST = "opensource-strategies.json"
CHUNK = re.compile(r"opensource-strategies-[0-9]{3}\.json")
MAX_SHARDS = 128
MAX_BYTES = 1_000_000
# More small releases, same aggregate budget as the first 32 shards.
MAX_SHARD_BYTES = 32 * MAX_BYTES


def _read(root, name):
    file = root / name
    if file.is_symlink() or not file.is_file() or file.stat().st_size > MAX_BYTES:
        raise ValueError("Invalid open-source catalog file")
    raw = file.read_bytes()
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or data.get("schema") != 1
        or not isinstance(data.get("entries"), list)
    ):
        raise ValueError("Invalid open-source catalog schema")
    return raw, data


def rule_key(code):
    """Executable AST identity, ignoring comments, locations and formatting."""
    tree = ast.parse(code)
    return hashlib.sha256(ast.dump(tree, include_attributes=False).encode()).hexdigest()


# Same upstream signal families under different adapters (docs/oss-round5.md).
# Match the exact reviewed source bytes, independent of Python AST dump versions.
# Map identical ASTs to that family too, even if comments or labels differ.
SIGNAL_FAMILIES = {
    # Pine_7GmXKfig
    "ad24d761e0a09ae5512d5bc4bb11acce4c059f1bb9644c1b86642c10b0512017": "bobbarker-vote",
    # Pine_AHxkEMXm
    "cdd706de4df8039ec9ad6e43b72e2e90dcbee3724f1be85b649ebb649b44c490": "racer8-dip",
    # Pine_FMZ_TwoVotes
    "fba6610de99302212e058844a70ea32feebc09dfc5064ef5bc1a84bd5c956230": "bobbarker-vote",
    # Pine_FMZ_DipBracket
    "df81a5885665756cb15fa9ff1bb90998d547f94d92bcfbccc7824c0e31bbc988": "racer8-dip",
}


def distinct(entries):
    # Keep the AST identity fallback for all other catalog entries.
    by_ast = {}
    aliases = {}
    for row in entries:
        if row["status"] == "excluded":
            continue
        key = rule_key(row["code"])
        source = hashlib.sha256(row["code"].encode()).hexdigest()
        if source in SIGNAL_FAMILIES:
            aliases[key] = SIGNAL_FAMILIES[source]
        by_ast[key] = by_ast.get(key, False) or row["status"] == "validated"
    rules = {}
    for key, active in by_ast.items():
        family = aliases.get(key, key)
        rules[family] = rules.get(family, False) or active
    filled = sum(rules.values())
    return dict(total=len(rules), validated=filled, noTrades=len(rules) - filled)


def load(root=STATIC):
    _, manifest = _read(root, MANIFEST)
    entries = list(manifest["entries"])
    chunks = manifest.get("chunks", [])
    if not isinstance(chunks, list) or len(chunks) > MAX_SHARDS:
        raise ValueError("Invalid open-source catalog shard list")
    seen_names = set()
    shard_bytes = 0
    for shard in chunks:
        if not isinstance(shard, dict) or set(shard) != {"file", "sha256"}:
            raise ValueError("Invalid open-source catalog shard")
        name, sha = shard["file"], shard["sha256"]
        if not isinstance(name, str) or not CHUNK.fullmatch(name) or name in seen_names:
            raise ValueError("Invalid open-source catalog shard name")
        seen_names.add(name)
        raw, data = _read(root, name)
        shard_bytes += len(raw)
        if shard_bytes > MAX_SHARD_BYTES:
            raise ValueError("Catalog shard byte budget exceeded")
        if not isinstance(sha, str) or hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("Open-source catalog shard digest mismatch")
        entries.extend(data["entries"])
    known = set()
    counts = Counter()
    for row in entries:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("id"), str)
            or not re.fullmatch(r"[a-f0-9]{16}", row["id"])
            or row["id"] in known
        ):
            raise ValueError("Invalid or duplicate strategy ID")
        known.add(row["id"])
        status = row.get("status")
        if status not in ("validated", "no_trades", "excluded"):
            raise ValueError("Unverified strategy in public catalog")
        if (status != "excluded") != bool(row.get("code")):
            raise ValueError("Runnable strategy code and status disagree")
        if status != "excluded":
            fills = row.get("fills")
            bars = row.get("bars")
            if (
                type(fills) is not int
                or fills < 0
                or (fills > 0) != (status == "validated")
                or type(bars) is not int
                or bars <= 0
                or not isinstance(row.get("params"), dict)
            ):
                raise ValueError("Missing or inconsistent Studio result")
        counts[status] += 1
    summary = {
        "total": len(entries),
        "validated": counts["validated"],
        "noTrades": counts["no_trades"],
        "excluded": counts["excluded"],
    }
    if manifest.get("summary") != summary:
        raise ValueError("Open-source catalog summary mismatch")
    return {**manifest, "entries": entries, "rules": distinct(entries)}
