"""Local snapshots and incremental updates use only synthetic data."""

import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from stocklab.cli import main
from stocklab.demo import generate
from stocklab.experiment import run_experiment
from stocklab.market import read_market
from stocklab.snapshots import create_snapshot, load_snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        generate(self.root / "raw", extra=True)
        self.price = self.root / "raw" / "DEMO.csv"
        self.ref = self.price.with_name("INDEX.csv")
        self.target = self.root / "snap"
        self.v2 = self.root / "revision"
        self.plan = self.root / "plan.toml"
        self.rows = self.price.read_text(encoding="utf8").splitlines()

    def fragment(self, name, rows):
        path = self.root / (name + ".csv")
        path.write_text("\n".join([self.rows[0], *rows]) + "\n", encoding="utf8")
        return path

    def test_snapshot_cli_and_experiment_pinning(self):
        with redirect_stdout(StringIO()) as out:
            main(
                [
                    "data",
                    "snapshot",
                    str(self.price),
                    "--source",
                    "example",
                    "--out",
                    str(self.target),
                    "--calendar",
                    str(self.ref),
                    "--benchmark",
                    str(self.ref),
                ]
            )
        info = json.loads(out.getvalue())
        self.assertEqual(info["series"]["DEMO"]["sessions"], 1005)
        self.assertEqual(info["series"]["DEMO"]["splits"], 1)
        self.assertEqual(info["series"]["DEMO"]["dividends"], 1)
        self.assertNotIn(self.root.name, out.getvalue())
        self.plan.write_text(
            'snapshot="snap"\nsnapshot_id="' + info["id"] + '"\nrules=["market"]\n', encoding="utf8"
        )
        baseline = run_experiment(self.plan, self.root / "first")
        self.assertTrue(baseline["calendar_checked"])
        self.assertEqual(baseline["benchmark"], "INDEX")
        self.price.write_text("changed outside the snapshot", encoding="utf8")
        self.ref.unlink()
        self.assertEqual(run_experiment(self.plan, self.root / "replay"), baseline)
        with redirect_stdout(StringIO()) as out:
            main(["data", "verify", str(self.target), "--id", info["id"]])
        self.assertEqual(json.loads(out.getvalue()), info)
        with self.assertRaisesRegex(ValueError, "pinned"):
            load_snapshot(self.target, "0" * 64)
        with self.assertRaises(FileExistsError):
            create_snapshot([self.price], self.target)

    def test_new_revision_handles_overlap_single_row_and_split(self):
        first = self.fragment("first", self.rows[1:-1])
        end = self.fragment("end", self.rows[-1:])
        v1 = create_snapshot([first], self.target, calendar=self.ref)
        old = load_snapshot(self.target)
        v2 = create_snapshot([first, end], self.v2, base=self.target)
        self.assertEqual(v2["parent"], v1["id"])
        self.assertNotEqual(v1["id"], v2["id"])
        self.assertEqual(load_snapshot(self.target), old)
        full = create_snapshot([self.price], self.root / "complete", calendar=self.ref)
        self.assertEqual(full["series"], v2["series"])
        a, b = self.fragment("a", self.rows[1:300]), self.fragment("b", self.rows[299:])
        joined = create_snapshot([b, a], self.root / "joined", calendar=self.ref)
        self.assertEqual(joined["id"], full["id"])

    def test_conflicts_and_missing_sessions_never_publish(self):
        create_snapshot([self.price], self.target)
        for i in [6, 7, 8]:
            row = self.rows[5].split(",")
            row[i] = str(int(row[i]) + 1) if i != 8 else "0.75"
            if i == 8:
                row[-1] = row[1]
            update = self.fragment("update", [",".join(row)])
            with self.subTest(field=i), self.assertRaisesRegex(ValueError, "conflicting"):
                create_snapshot([update], self.v2, base=self.target)
            self.assertFalse(self.v2.exists())
        gap = self.fragment("gap", self.rows[1:4] + self.rows[5:])
        with self.assertRaisesRegex(ValueError, "missing session"):
            create_snapshot([gap], self.v2, calendar=self.ref)
        with self.assertRaisesRegex(ValueError, "benchmark"):
            create_snapshot([self.price], self.v2, benchmark=self.price)
        with self.assertRaisesRegex(ValueError, "source"):
            create_snapshot([self.price], self.v2, source=str(self.root / "somewhere"))
        self.assertFalse(self.v2.exists())

    def test_reject_tampering_without_starting_an_experiment(self):
        create_snapshot([self.price], self.target, calendar=self.ref)
        self.plan.write_text('snapshot="snap"\n', encoding="utf8")
        for filename in ("series-0001.csv", "sessions.csv", "snapshot.json"):
            path = self.target / filename
            original = path.read_bytes()
            with self.subTest(file=filename):
                path.write_bytes(
                    original + b"\n" if path.suffix == ".csv" else original.replace(b"USD", b"EUR")
                )
                with self.assertRaisesRegex(ValueError, "invalid snapshot"):
                    run_experiment(self.plan, self.root / "out")
                self.assertFalse((self.root / "out").exists())
                path.write_bytes(original)
        for option in ("demo=true", 'exchange="NYSE"', 'prices=["another.csv"]', 'calendar="x"'):
            self.plan.write_text('snapshot="snap"\n' + option, encoding="utf8")
            with self.assertRaisesRegex(ValueError, "snapshot supplies"):
                run_experiment(self.plan)

    def test_frozen_calendar_does_not_need_the_provider(self):
        days = frozenset(r.split(",")[1] for r in self.rows[1:])
        with (
            patch("stocklab.snapshots.exchange_days", return_value=days),
            patch("stocklab.snapshots.library_versions", return_value={"provider": "1"}),
        ):
            meta = create_snapshot([self.price], self.target, exchange="NYSE")
        with patch("stocklab.snapshots.exchange_days", side_effect=AssertionError):
            frozen = load_snapshot(self.target)
            self.assertEqual(meta, frozen.metadata)
            self.assertEqual(days, frozen.calendar)
        self.assertTrue(frozen.series["DEMO"][-1].month_end)
        with self.assertRaisesRegex(ValueError, "calendar source"):
            create_snapshot([self.price], self.v2, base=self.target, calendar=self.ref)

    def test_month_end_needs_evidence(self):
        dates = self.rows[1:]
        jan = [r for r in dates if r.startswith("DEMO,2022-01-")]
        limit = self.fragment("jan", jan)
        self.assertFalse(read_market(limit)[1][-1].month_end)
        days = {r.split(",")[1] for r in dates}
        self.assertTrue(read_market(limit, calendar=days)[1][-1].month_end)
        short = self.fragment("short", jan[:-1])
        self.assertFalse(read_market(short, calendar=days)[1][-1].month_end)
