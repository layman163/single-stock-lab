"""Exercise the explicit backup/restore flow in an isolated, disposable folder."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alpaca_feed
import alpaca_local
import keystore
import paper_backup as backup


class PaperBackupTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {
            "OneDrive": str(self.root), "OneDriveConsumer": str(self.root),
        }))
        self.sample = ("PK-mock-paper-id", "mock-paper-secret")
        for name, initial in {
            "_initialized": True, "_credentials": None, "_source": "none", "_feed": None,
            "_message": "", "_retry_at": 0.0, "_state": "missing",
        }.items():
            self.enterContext(patch.object(alpaca_local, name, initial))
        self.validate = self.enterContext(patch.object(alpaca_feed, "validate", return_value="sip"))

    def test_no_implicit_restore_or_credential_disclosure(self):
        with patch.object(backup, "load", return_value=self.sample) as load:
            self.assertFalse(alpaca_local.status()["configured"])
            load.assert_not_called()
            result = alpaca_local.configure({"action": "restore"})
            self.validate.assert_called_once_with(self.sample)
            self.assertEqual((result["source"], result["state"]), ("session", "verified"))
            self.assertTrue(all(s not in json.dumps(result) for s in self.sample))
            with self.assertRaises(alpaca_local.SettingsError):
                alpaca_local.configure({"action": "restore"})
            load.assert_called_once()
            alpaca_local.configure({"action": "disconnect"})
            self.assertIsNone(alpaca_local._read_profile()[0])

    def test_reject_live_or_unavailable_destination(self):
        with self.assertRaises(keystore.KeyStoreError):
            backup.save("live-test-key", self.sample[1])
        with patch.dict(os.environ, {"OneDrive": "", "OneDriveConsumer": ""}):
            self.assertIsNone(backup.availability())
            with self.assertRaises(keystore.KeyStoreError):
                backup.save(*self.sample)
        self.assertEqual(list(self.root.iterdir()), [])

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows DPAPI")
    def test_onedrive_only_receives_ciphertext_and_existing_file_is_untouched(self):
        self.assertEqual(backup.availability(), "available")
        result = alpaca_local.configure({
            "action": "backup", "key_id": self.sample[0], "secret": self.sample[1],
            "path": "ignored-path",
        })
        self.validate.assert_not_called()
        self.assertEqual(result["paper_backup"], "saved")
        self.assertFalse(result["configured"])
        path = self.root / "key" / "Alpaca-Paper.dpapi"
        self.assertEqual(list(self.root.iterdir()), [path.parent])
        self.assertEqual(list(path.parent.iterdir()), [path])
        encrypted = path.read_bytes()
        self.assertTrue(all(s.encode() not in encrypted for s in self.sample))
        self.assertEqual(backup.load(), self.sample)
        with self.assertRaisesRegex(keystore.KeyStoreError, "已有备份"):
            backup.save(*self.sample)
        self.assertEqual(path.read_bytes(), encrypted)
        alpaca_local.configure({"action": "restore"})
        self.validate.assert_called_once_with(self.sample)
        alpaca_local.configure({"action": "disconnect"})
        self.assertEqual(path.read_bytes(), encrypted)
        path.write_bytes(encrypted[:20])
        with self.assertRaises(keystore.KeyStoreError) as caught:
            alpaca_local.configure({"action": "restore"})
        self.assertTrue(all(s not in str(caught.exception) for s in self.sample))
        self.assertFalse(alpaca_local.status()["configured"])


if __name__ == "__main__":
    unittest.main()
