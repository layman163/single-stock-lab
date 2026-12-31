"""Remote Studio transport and fail-closed execution checks."""
import hashlib
import sys
import time
import unittest
from pathlib import Path
from threading import Thread
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import remote_studio
import studio


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.token = "a" * 64
        self.broker = remote_studio.Broker(hashlib.sha256(self.token.encode()).hexdigest())
        self.addCleanup(studio.configure_remote, None)

    def test_authenticated_token_only(self):
        self.assertTrue(self.broker.authenticate(["Bearer " + self.token]))
        for headers in ([], ["Bearer wrong"], ["Bearer " + self.token] * 2):
            self.assertFalse(self.broker.authenticate(headers))

    def test_offline_fails_closed_even_if_local_available(self):
        studio.configure_remote(self.broker)
        with patch.object(studio, "local_available", return_value=True), patch.object(studio, "local_sandbox") as local:
            self.assertFalse(studio.available())
            with self.assertRaises(studio.StudioError):
                studio.sandbox({"action": "inspect", "code": "pass"})
            local.assert_not_called()

    def test_job_claim_and_completion(self):
        broker = self.broker
        self.assertEqual(broker.poll(), {"job": None})
        studio.configure_remote(broker)
        result = []
        thread = Thread(target=lambda: result.append(studio.sandbox({"action": "inspect", "code": "pass"})), daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 3
            while (message := broker.poll())["job"] is None and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertIsNotNone(message["job"])
            self.assertEqual(message["payload"]["action"], "inspect")
            self.assertEqual(broker.poll(), {"job": None})
            with self.assertRaises(remote_studio.BrokerError):
                broker.submit({"action": "inspect"})
            with self.assertRaises(remote_studio.BrokerError):
                broker.finish({"job": "other", "result": {}})
            broker.finish({"job": message["job"], "result": {"classes": []}})
            thread.join(3)
            self.assertEqual(result, [{"classes": []}])
            with self.assertRaises(remote_studio.BrokerError):
                broker.finish({"job": message["job"], "result": {}})
        finally:
            if thread.is_alive():
                with broker.condition:
                    broker.job["result"] = {"classes": []}
                    broker.condition.notify_all()
                thread.join(3)

    def test_timeout_expires_claim(self):
        broker = self.broker
        broker.poll()
        with patch.object(remote_studio, "TIMEOUT", .01):
            with self.assertRaisesRegex(remote_studio.BrokerError, "timed out"):
                broker.submit({"action": "inspect"})
        self.assertEqual(broker.poll(), {"job": None})

    def test_bounded_json(self):
        with patch.object(remote_studio, "MAX_BODY", 10):
            with self.assertRaises(remote_studio.BrokerError):
                remote_studio.encode({"data": "a" * 200})
        with self.assertRaises(ValueError):
            remote_studio.encode({"data": float("nan")})
