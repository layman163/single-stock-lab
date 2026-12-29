"""The SQLite catalog is a local cache. Archives remain authoritative."""

from contextlib import closing, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.catalog import INDEX, build_index, search_index
from stocklab.cli import main
from stocklab.experiment import run_experiment


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "demo #1"
        self.root.mkdir()
        cfg = self.root / "trial.toml"
        cfg.write_text(
            'demo=true\nrules=["w75"]\nscenarios=["cost","base"]\n'
            "periods=[[2021-12-31,2022-01-10]]",
            encoding="utf8",
        )
        self.run_dir = self.root / "first"
        self.run = run_experiment(cfg, self.run_dir)
        self.db = self.root / INDEX

    def cli(self, action, *args):
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["experiment", action, str(self.root), *args]), 0)
        return json.loads(output.getvalue())

    def test_replays_coexist_and_pagination_is_stable(self):
        shutil.copytree(self.run_dir, self.root / "重复")
        self.assertEqual(self.cli("index"), dict(runs=2, accounts=24, skipped={}))
        first = self.cli("search", "--limit", "5", "--json")["accounts"]
        rest = search_index(self.root, offset=5)["accounts"]
        all_rows = search_index(self.root)
        self.assertEqual(first + rest, all_rows["accounts"])
        self.assertEqual(all_rows["total"], 24)
        self.assertEqual(first[0]["name"], "first")
        self.assertEqual(rest[-1]["name"], "重复")
        self.assertEqual(first[0]["id"], rest[-1]["id"])
        filtered = self.cli(
            "search",
            "--symbol",
            "DEMO",
            "--rule",
            "hold",
            "--sample",
            "main",
            "--scenario",
            "cost",
            "--run",
            "重复",
            "--months",
            "0",
            "--verify",
            "--json",
        )
        self.assertEqual(filtered["total"], 1)
        self.assertTrue(filtered["archives_checked"])
        self.assertEqual(filtered["accounts"][0]["group"], "g0001")
        self.assertEqual(search_index(self.root, months=12)["total"], 0)
        self.assertEqual(search_index(self.root, symbol="DEMO' OR 1=1")["total"], 0)
        self.assertNotIn(self.root.parent.name.encode(), self.db.read_bytes())

    def test_skips_partial_invalid_legacy_and_damaged_without_losing_good_runs(self):
        partial = self.root / "partial"
        partial.mkdir()
        shutil.copy(self.run_dir / "manifest.json", partial)
        damaged = self.root / "bad"
        shutil.copytree(self.run_dir, damaged)
        (damaged / "books" / "g0001" / "fills.csv").write_bytes(b"truncated")
        legacy = self.root / "v2"
        legacy.mkdir()
        (legacy / "manifest.json").write_text(
            '{"id":"old","comparisons":1,"engine_sha256":{}}', encoding="utf8"
        )
        (legacy / "summary.json").write_bytes(b"{}")
        invalid = self.root / "invalid"
        invalid.mkdir()
        (invalid / "manifest.json").write_bytes(b"{")
        result = build_index(self.root)
        self.assertEqual(result["runs"], 1)
        self.assertEqual(result["accounts"], 12)
        self.assertEqual(
            result["skipped"],
            dict(bad="damaged", invalid="invalid", partial="partial", v2="legacy"),
        )
        check = search_index(self.root, verify=True)
        self.assertEqual(check["skipped"], result["skipped"])
        self.assertEqual(check["total"], 12)

    def test_rebuild_and_renamed_removed_or_incomplete_runs(self):
        with self.assertRaisesRegex(ValueError, "index"):
            search_index(self.root)
        build_index(self.root)
        self.run_dir.rename(self.root / "moved")
        with self.assertRaisesRegex(ValueError, "rebuild"):
            search_index(self.root)
        build_index(self.root)
        self.assertEqual(search_index(self.root, run="moved")["total"], 12)
        (self.root / "moved" / "integrity.json").unlink()
        with self.assertRaisesRegex(ValueError, "rebuild"):
            search_index(self.root)
        build_index(self.root)
        self.assertEqual(search_index(self.root)["total"], 0)
        self.assertEqual(search_index(self.root)["skipped"], {"moved": "partial"})

    def test_optional_verification_checks_both_cache_and_books(self):
        build_index(self.root)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("UPDATE accounts SET orders=orders+1")
            db.commit()
        with self.assertRaisesRegex(ValueError, "indexed result differs"):
            search_index(self.root, verify=True)
        build_index(self.root)
        (self.run_dir / "books" / "g0001" / "daily.csv").write_bytes(b"changed")
        self.assertFalse(search_index(self.root)["archives_checked"])
        with self.assertRaisesRegex(ValueError, "damaged group"):
            search_index(self.root, verify=True)

    def test_interrupted_rebuild_keeps_previous_database(self):
        build_index(self.root)
        previous = self.db.read_bytes()
        with patch("stocklab.catalog.verified_summary", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                build_index(self.root)
        self.assertEqual(previous, self.db.read_bytes())
        self.assertEqual(search_index(self.root, verify=True)["total"], 12)
        self.db.unlink()
        self.assertEqual(build_index(self.root)["accounts"], 12)

    def test_foreign_files_are_never_replaced(self):
        for payload in (b"unrelated text", b""):
            self.db.write_bytes(payload)
            with self.assertRaisesRegex(ValueError, "index"):
                build_index(self.root)
            self.assertEqual(self.db.read_bytes(), payload)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TABLE original(value TEXT)")
            db.commit()
        previous = self.db.read_bytes()
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            build_index(self.root)
        self.assertEqual(self.db.read_bytes(), previous)

    def test_bad_pagination_and_window_fail_early(self):
        for kwargs in (dict(limit=0), dict(limit=1001), dict(offset=-1), dict(months=-12)):
            with self.assertRaises(ValueError):
                search_index(self.root, **kwargs)
