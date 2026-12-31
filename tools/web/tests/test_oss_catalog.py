"""Verify public catalog shards remain bounded, pinned and fail closed."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import oss_catalog


class ShardedCatalogTests(unittest.TestCase):
    def setup_files(self, root, rows, chunk_rows=None):
        def row(i, status="validated"):
            return {
                "id": f"{i:016x}",
                "status": status,
                **(
                    {"code": "pass", "fills": 1, "bars": 10, "params": {}}
                    if status != "excluded"
                    else {}
                ),
            }

        entries = [row(i) for i in rows]
        chunk_entries = [row(i) for i in chunk_rows or []]
        catalog = {
            "schema": 1,
            "entries": entries,
            "summary": {
                "total": len(entries) + len(chunk_entries),
                "validated": len(entries) + len(chunk_entries),
                "noTrades": 0,
                "excluded": 0,
            },
        }
        if chunk_entries:
            p = root / "opensource-strategies-001.json"
            p.write_text(json.dumps({"schema": 1, "entries": chunk_entries}), encoding="utf8")
            catalog["chunks"] = [
                {"file": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            ]
        (root / "opensource-strategies.json").write_text(json.dumps(catalog), encoding="utf8")
        return catalog

    def test_load_multiple_shards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.setup_files(root, [1, 2], [3, 4])
            data = oss_catalog.load(root)
            self.assertEqual(len(data["entries"]), 4)
            self.assertEqual(data["summary"]["validated"], 4)

    def test_duplicate_or_modified_shard_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.setup_files(root, [1], [1])
            with self.assertRaises(ValueError):
                oss_catalog.load(root)
            self.setup_files(root, [1], [2])
            (root / "opensource-strategies-001.json").write_text("{}", encoding="utf8")
            with self.assertRaises(ValueError):
                oss_catalog.load(root)

    def test_pending_not_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = self.setup_files(root, [1])
            data["entries"][0]["status"] = "pending"
            (root / "opensource-strategies.json").write_text(json.dumps(data), encoding="utf8")
            with self.assertRaises(ValueError):
                oss_catalog.load(root)

    def test_fabricated_status_without_evidence_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = self.setup_files(root, [1])
            data["entries"][0]["fills"] = 0
            (root / oss_catalog.MANIFEST).write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Studio result"):
                oss_catalog.load(root)

    def test_comment_only_differences_are_not_new_rules(self):
        self.assertEqual(oss_catalog.rule_key("x = 1 # author"), oss_catalog.rule_key("x=1"))
        self.assertNotEqual(oss_catalog.rule_key("x = a < b"), oss_catalog.rule_key("x = a > b"))
