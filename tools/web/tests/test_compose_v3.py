"""No private inputs or network. CLI-shaped public synthetic boards only."""

import csv
import gzip
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from tools import compose_v3 as c
from tools.web.tests.test_metrics_v3 import synthetic_board


class Pins(unittest.TestCase):
    def test_catalog_boundary(self):
        spec = json.loads(c.REPLAY.read_text())
        current = c.hub.originals()[0]
        old = {}
        for uid, item in current.items():
            if item["engine"] == "native":
                row = dict(item, codeHash=c.OLD_RUNTIME)
                del row["hash"]
                old[uid] = c.digest(row)
            else:
                old[uid] = item["hash"]
        old.update(
            {
                "oss:14aa38bc408e701c": "e877d3794eecb22ff44e9e8cc59520f15d9898d0aeea734cd709e30660e51083",
                "oss:65994c8ec9858be3": "97f7601421effcdb5442fd1aea0fee06beddb0003a8c4b6abb7281f5b6fdfde7",
                "oss:f1ffbb68272528fb": "f9d578874cf8d1f693074c1c4a1d995aeafeec1ec680ca23abdec1229a855d08",
            }
        )
        full = dict(runtime=c.OLD_RUNTIME, selection=old)
        patch = dict(
            runtime=c.NEW_RUNTIME,
            selection={r["uid"]: r["hash"] for r in spec["records"]},
            stake=1,
            capital=100000,
        )
        self.assertEqual(len(c.release(full, patch, spec["snapshot"])), 1031)
        for key, value in [("runtime", "unknown"), ("selection", {}), ("stake", 2)]:
            with self.assertRaises(ValueError):
                c.release(full, {**patch, key: value}, spec["snapshot"])
        with self.assertRaises(ValueError):
            c.release(full, patch, "different")
        old.pop("native:w75")
        with self.assertRaises(ValueError):
            c.release(full, patch, spec["snapshot"])


@unittest.skipUnless(sys.platform == "linux", "offline Linux/WSL2")
class Composition(unittest.TestCase):
    def test_rebuild_and_refusals(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("optional numpy")
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            old, new, out = root / "old", root / "new", root / "output"
            out.mkdir()
            raw = synthetic_board()
            snap = root / "input"
            snap.write_bytes(raw)
            cmd = [
                sys.executable,
                "-m",
                "tools.web.offline_v3",
                "--snapshot",
                str(snap),
                "--sha256",
                c.v.inputs.sha(raw),
                "--behavior",
                "--uid",
                "native:w75",
                "--uid",
                "native:w90",
            ]
            for board, extra in [(old, ["--uid", "native:w50"]), (new, [])]:
                subprocess.run([*cmd, str(board), *extra], check=True, timeout=120)
            catalog = c.hub.originals()[0]

            def run():
                with (
                    c.source(old) as a,
                    c.source(new) as b,
                    closing(sqlite3.connect(":memory:")) as db,
                ):
                    c.build(
                        a,
                        b,
                        raw,
                        out,
                        db,
                        catalog,
                        dict(
                            retained=1,
                            replayed=2,
                            scenarios=270,
                            consistent=30,
                            common=180,
                            commonTraces=20,
                        ),
                    )

            def hashes():
                return [c.v.inputs.sha((p / "board.db").read_bytes()) for p in (old, new)]

            before = hashes()
            run()
            self.assertEqual(hashes(), before)
            data = json.loads((out / "board.json").read_text())
            self.assertEqual(data["behavior"]["possible"], 3)
            self.assertEqual(data["summaries"]["native:w50"]["execution"]["commit"], c.OLD)
            self.assertEqual(data["summaries"]["native:w75"]["execution"]["commit"], c.NEW)
            self.assertNotIn("Symbol,Date", json.dumps(data))
            self.assertFalse((out / "board.db").exists())
            with gzip.open(out / "all-pairs.csv.gz", "rt", encoding="utf-8-sig") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 3)
            with (out / "rankings.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
                self.assertEqual(rows[0]["rank"], "1")
                self.assertGreaterEqual(float(rows[0]["score"]), float(rows[-1]["score"]))
            with c.source(old) as (db, m):
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("DELETE FROM results")
                for key, value in [
                    ("snapshot", "x"),
                    ("behavior", False),
                    ("capital", 50),
                    ("packages", {}),
                    ("weights", {}),
                ]:
                    with self.assertRaises(ValueError):
                        c.settings(m, {**m, key: value})
            with closing(sqlite3.connect(new / "board.db")) as db:

                def corrupt(change):
                    record = c.v.decode(
                        db.execute(
                            "SELECT body,digest FROM results WHERE uid='native:w75'"
                        ).fetchone()
                    )
                    change(record)
                    with db:
                        db.execute(
                            "UPDATE results SET body=?,digest=? WHERE uid='native:w75'",
                            c.v.encode(record),
                        )

                backup = (new / "board.db").read_bytes()
            for action in [
                lambda: corrupt(lambda r: r["summaries"][0].update(basis="bad")),
                lambda: corrupt(lambda r: r["rows"].pop()),
                lambda: corrupt(lambda r: r["plan"].update(stake=2)),
                lambda: corrupt(lambda r: r["summaries"][0].update(score=1234)),
                lambda: db.execute("DELETE FROM traces WHERE symbol='A'"),
                lambda: db.execute("UPDATE results SET digest='bad'"),
                lambda: db.execute("DELETE FROM results"),
            ]:
                with closing(sqlite3.connect(new / "board.db")) as db, db:
                    action()
                with self.assertRaises(ValueError):
                    run()
                (new / "board.db").write_bytes(backup)
