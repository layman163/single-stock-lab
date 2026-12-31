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
MAX_SHARDS = 32
MAX_BYTES = 1_000_000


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


def distinct(entries):
    rules = {}
    for row in entries:
        if row["status"] == "excluded":
            continue
        key = rule_key(row["code"])
        rules[key] = rules.get(key, False) or row["status"] == "validated"
    filled = sum(rules.values())
    return dict(total=len(rules), validated=filled, noTrades=len(rules) - filled)


def load(root=STATIC):
    _, manifest = _read(root, MANIFEST)
    entries = list(manifest["entries"])
    chunks = manifest.get("chunks", [])
    if not isinstance(chunks, list) or len(chunks) > MAX_SHARDS:
        raise ValueError("Invalid open-source catalog shard list")
    seen_names = set()
    for shard in chunks:
        if not isinstance(shard, dict) or set(shard) != {"file", "sha256"}:
            raise ValueError("Invalid open-source catalog shard")
        name, sha = shard["file"], shard["sha256"]
        if not isinstance(name, str) or not CHUNK.fullmatch(name) or name in seen_names:
            raise ValueError("Invalid open-source catalog shard name")
        seen_names.add(name)
        raw, data = _read(root, name)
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
