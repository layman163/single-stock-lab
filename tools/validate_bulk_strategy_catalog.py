#!/usr/bin/env python3
"""Validate bulk catalog candidates in secure Studio; publish only passed rows."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
from import_bulk_freqtrade_catalog import fingerprint
from import_backtrader_catalog import ROOT, validate
from near_duplicates import screen
import oss_catalog
import studio


def validate_candidates(files, results, workers):
    if not studio.local_available():
        raise SystemExit("No isolated Studio runtime")
    test = studio.handle(
        {"action": "inspect", "code": "import backtrader as bt\nclass Probe(bt.Strategy): pass"}
    )
    if not test.get("classes"):
        raise SystemExit("Sandbox self-test failed")
    rows = {}
    fingerprints = set()
    for path in files:
        data = json.loads(path.read_text(encoding="utf8"))
        for row in data["entries"]:
            if row["status"] != "pending" or not row.get("code"):
                continue
            if decision := screen(row):
                print(row["id"], decision, flush=True)
                continue
            if row.get("fingerprint") in fingerprints or row["id"] in rows:
                continue
            fingerprints.add(row["fingerprint"])
            rows[row["id"]] = row
    from release_batch import runner_hash
    from import_backtrader_catalog import DEFAULT

    runtime = runner_hash()
    for row in rows.values():
        row["candidateDigest"] = hashlib.sha256(
            json.dumps([runtime, DEFAULT, row], sort_keys=True).encode()
        ).hexdigest()
    existing = set()
    if results.exists():
        for line in results.read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            if (
                row["id"] not in rows
                or row["id"] in existing
                or row.get("candidateDigest") != rows[row["id"]]["candidateDigest"]
            ):
                raise ValueError("Invalid validation checkpoint")
            existing.add(row["id"])
    pending = [v for k, v in rows.items() if k not in existing]
    if hasattr(os, "sched_getaffinity"):
        allowed = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, set(allowed[:workers]))
        os.nice(15)
    print("Total", len(rows), "already validated", len(existing), flush=True)
    with (
        results.open("a", encoding="utf8") as sink,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        for i, row in enumerate(pool.map(validate, pending), len(existing) + 1):
            sink.write(
                json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
            )
            sink.flush()
            os.fsync(sink.fileno())
            print(i, len(rows), row["status"], row["entry"], flush=True)


def verify_again(row, proof_dir=None):
    # A JSONL checkpoint is editable. Only fresh sandbox output is publishable.
    expected = (row["status"], row["fills"], row["bars"], row["params"])
    candidate = dict(row, status="pending")
    candidate.pop("candidateDigest", None)
    candidate["testParams"] = row["params"]
    verified = validate(candidate)
    verified.pop("testParams", None)
    if (
        verified["status"],
        verified.get("fills"),
        verified.get("bars"),
        verified.get("params"),
    ) != expected:
        raise ValueError(f"Studio replay failed for {row['entry']}: {verified['reason']}")
    if row.get("sourceSha256"):
        from verify_causal_ports import check_prefix

        verified["prefixChecks"] = check_prefix(verified, proof_dir)
    return verified


def publish(results, root, workers, proof_dir=None):
    if proof_dir is not None:
        proof_dir.mkdir(mode=0o700, exist_ok=True)
    manifest_path = root / oss_catalog.MANIFEST
    manifest = json.loads(manifest_path.read_text(encoding="utf8"))
    catalog = oss_catalog.load(root)
    existing = {r["id"] for r in catalog["entries"]}
    known_sources = {(s["repository"], s["commit"]) for s in manifest["sources"]}
    existing_fingerprints = {
        r.get("fingerprint") or fingerprint(r["code"]) for r in catalog["entries"] if r.get("code")
    }
    known_rules = {oss_catalog.rule_key(r["code"]) for r in catalog["entries"] if r.get("code")}
    names = {r["entry"].casefold() for r in catalog["entries"] if r.get("code")}
    additions = []
    for line in results.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        if row.get("status") not in ("validated", "no_trades") or not row.get("code"):
            continue
        if decision := screen(row):
            raise ValueError(decision)
        if row["id"] in existing or row.get("fingerprint") in existing_fingerprints:
            continue
        if not any(
            row["sourceUrl"] == repo + "/blob/" + commit + "/" + row["path"]
            for repo, commit in known_sources
        ):
            raise ValueError("Source not pinned in manifest")
        if (
            not isinstance(row.get("fills"), int)
            or not isinstance(row.get("bars"), int)
            or row["bars"] <= 0
        ):
            raise ValueError("Missing sandbox result")
        rule = oss_catalog.rule_key(row["code"])
        name = row["entry"].casefold()
        if name in names or rule in known_rules:
            continue
        if (
            not row.get("fingerprint")
            or row["sourceUrl"] not in row["code"]
            or "SPDX-License-Identifier: " + row["license"] not in row["code"]
        ):
            raise ValueError("Missing provenance or fingerprint")
        if (
            row["framework"].startswith("Freqtrade")
            and fingerprint(row["code"]) != row["fingerprint"]
        ):
            raise ValueError("Incorrect signal family")
        names.add(name)
        known_rules.add(rule)
        additions.append(row)
        existing.add(row["id"])
        existing_fingerprints.add(row.get("fingerprint"))
    if not additions:
        print("No new validated entries")
        return
    with ThreadPoolExecutor(max_workers=workers) as pool:
        additions = list(pool.map(lambda row: verify_again(row, proof_dir), additions))
    from verify_causal_ports import check_distinct

    seen = set()
    for row in [*catalog["entries"], *additions]:
        if row.get("sourceSha256"):
            check_distinct(row, row["prefixChecks"], seen)
    chunks = list(manifest.get("chunks", []))
    next_index = max((int(s["file"][-8:-5]) for s in chunks), default=0) + 1

    def serialize(rows):
        return (
            json.dumps({"schema": 1, "entries": rows}, ensure_ascii=False, indent=2) + "\n"
        ).encode()

    block = []
    shard_bytes = sum((root / item["file"]).stat().st_size for item in chunks)

    def write_block(entries):
        nonlocal next_index, shard_bytes
        if len(chunks) >= oss_catalog.MAX_SHARDS:
            raise ValueError("Shard limit reached")
        raw = serialize(entries)
        shard_bytes += len(raw)
        if shard_bytes > oss_catalog.MAX_SHARD_BYTES:
            raise ValueError("Catalog shard byte budget exceeded")
        if len(raw) > oss_catalog.MAX_BYTES:
            raise ValueError("Oversized shard")
        name = f"opensource-strategies-{next_index:03d}.json"
        path = root / name
        if path.exists():
            raise FileExistsError("Refusing to overwrite existing shard")
        path.write_bytes(raw)
        chunks.append({"file": name, "sha256": hashlib.sha256(raw).hexdigest()})
        next_index += 1

    for row in additions:
        if block and len(serialize([*block, row])) > 600_000:
            write_block(block)
            block = []
        block.append(row)
    if block:
        write_block(block)
    counts = Counter(r["status"] for r in [*catalog["entries"], *additions])
    manifest["chunks"] = chunks
    manifest["summary"] = {
        "total": sum(counts.values()),
        "validated": counts["validated"],
        "noTrades": counts["no_trades"],
        "excluded": counts["excluded"],
    }
    tmp = manifest_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    tmp.replace(manifest_path)
    result = oss_catalog.load(root)
    print("Added", len(additions), "summary", result["summary"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("validate")
    run.add_argument("candidates", nargs="+", type=Path)
    run.add_argument("--results", type=Path, required=True)
    run.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    pub = sub.add_parser("publish")
    pub.add_argument("--results", type=Path, required=True)
    pub.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    pub.add_argument("--proof-dir", type=Path, help="Private output for synthetic ledger checks")
    pub.add_argument("--root", type=Path, default=ROOT / "tools/web/static")
    a = parser.parse_args()
    if a.action == "validate":
        validate_candidates(a.candidates, a.results, a.workers)
    else:
        publish(a.results, a.root, a.workers, a.proof_dir)


if __name__ == "__main__":
    main()
