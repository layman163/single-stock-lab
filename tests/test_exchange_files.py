"""Local sharing, status and optional native cross-checks."""

import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from stocklab.archive import experiment_status
from stocklab.cli import main
from stocklab.experiment import check_lumibot, run_experiment
from stocklab.sharing import export_statistics

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "ma200.py"


class LocalFilesTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "trial"
        self.cfg = self.root / "plan.toml"
        self.cfg.write_text(
            'demo=true\ncapital=7234519\nfx=123.78\nrules=["hold"]\nperiods=[[2021-12-31,2022-01-14]]',
            encoding="utf8",
        )

    def cli(self, *args):
        with redirect_stdout(StringIO()) as stream:
            main(["experiment", *map(str, args)])
        return json.loads(stream.getvalue())

    def test_export_whitelist_and_pseudonyms(self):
        files = {"confidential": EXAMPLE, "example_only": EXAMPLE}
        summary = run_experiment(self.cfg, self.out, signals=files)
        share = self.root / "share"
        self.assertEqual(self.cli("export", self.out, "--out", share)["custom_aliases"], 2)
        self.assertEqual({p.name for p in share.iterdir()}, {"statistics.json", "statistics.csv"})
        for file in share.iterdir():
            text = file.read_text(encoding="utf-8-sig")
            for marker in (
                "confidential",
                "example_only",
                "7234519",
                "123.78",
                summary["id"],
                self.root.name,
                "terminal_base",
                "holdout_from",
                "2021-12-31",
                "DEMO",
                "Signal",
                "sha256",
            ):
                self.assertNotIn(marker, text)
            self.assertIn("signal_1", text)
            self.assertIn("signal_2", text)
        with self.assertRaises(FileExistsError):
            export_statistics(self.out, share)
        (self.out / "results.csv").write_bytes(b"interrupted")
        with self.assertRaisesRegex(ValueError, "results.csv"):
            export_statistics(self.out, self.root / "no-output")
        self.assertFalse((self.root / "no-output").exists())

    def test_status_reports_missing_and_damaged_groups(self):
        run_experiment(self.cfg, self.out)
        self.assertEqual(self.cli("status", self.out)["state"], "complete")
        (self.out / "books" / "g0002" / "cycles.csv").write_bytes(b"")
        (self.out / "books" / "g0003").rename(self.root / "removed")
        state = experiment_status(self.out)
        self.assertEqual(state["damaged"], ["g0002"])
        self.assertEqual(state["missing"], ["g0003"])
        self.assertEqual(state["completed_groups"], 1)
        run_experiment(self.cfg, self.out, resume=True)
        self.assertTrue(self.cli("verify", self.out)["verified"])
        self.assertEqual(
            self.cli("list", self.root, "--symbol", "DEMO", "--json")[0]["name"], "trial"
        )
        self.assertEqual(self.cli("list", self.root, "--rule", "market", "--json"), [])

    def test_native_check_is_scoped_and_read_only(self):
        summary = run_experiment(self.cfg, self.out)
        marker = (self.out / "integrity.json").read_bytes()
        with patch("stocklab.lumibot_check.check") as native:
            with self.assertRaisesRegex(ValueError, "unknown group"):
                check_lumibot(self.out, self.cfg, "not_a_group")
            native.assert_not_called()
            r = self.cli("check-lumibot", self.out, "--config", self.cfg, "--group", "g0002")
            self.assertEqual(native.call_count, 1)
            self.assertEqual(r["symbol"], "DEMO2")
            self.assertEqual(r["verified_rules"], summary["rules"])
            self.assertEqual((self.out / "integrity.json").read_bytes(), marker)
        with patch("stocklab.lumibot_check.check", side_effect=RuntimeError("mismatch")):
            with self.assertRaisesRegex(RuntimeError, "mismatch"):
                check_lumibot(self.out, self.cfg, "g0001")
