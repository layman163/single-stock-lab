"""Offline repository discovery must not import vendor code."""

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from repository_intake.registry import changes, inspect, registry


class RegistryTests(unittest.TestCase):
    def test_registry_does_not_run_source(self):
        raw = (
            b"raise RuntimeError('must not import')\ndef pick(df,n=20):return df\nPORTS={'A':pick}"
        )
        a = list(registry(raw, "PORTS"))
        self.assertEqual(a[0]["signature"], "df, n=20")
        b = list(registry(raw.replace(b"20", b"10"), "PORTS"))
        for item in a + b:
            item["path"] = "defs.py"
        self.assertEqual(
            changes(a, b), [{"path": "defs.py", "function": "pick", "change": "changed"}]
        )
        self.assertEqual(changes(a, a), [])
        self.assertEqual(changes(a, [])[0]["change"], "removed")
        self.assertEqual(changes([], b)[0]["change"], "added")

    def test_unknown_and_alias_rejected(self):
        for expr in ("make()", "{'A':unknown}", "{'A':f,'B':f}", "{'A':f,'A':g}"):
            with self.assertRaises(ValueError):
                list(registry("def f(): pass\ndef g(): pass\nPORTS=" + expr, "PORTS"))

    def test_immutable_source_and_license(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def git(*args):
                return subprocess.check_output(["git", "-C", d, *args], text=True).strip()

            git("init", "-q")
            (root / "LICENSE").write_bytes(b"example")
            (root / "defs.py").write_bytes(b"def pick(df):return df\nPORTS={'A':pick}")
            git("add", "LICENSE", "defs.py")
            git(
                "-c",
                "user.name=test",
                "-c",
                "user.email=fixture",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-qm",
                "fixture",
            )
            sha = git("rev-parse", "HEAD")
            (root / "defs.py").write_bytes(b"not python!")
            args = (root, "sample/repo", sha, {"defs.py": "PORTS"})
            self.assertEqual(
                inspect(*args, hashlib.sha256(b"example").hexdigest())[0]["function"], "pick"
            )
            with self.assertRaisesRegex(ValueError, "license"):
                inspect(*args, "0" * 64)
