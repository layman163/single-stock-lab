"""Offline phone-pairing checks. Both test sockets stay on loopback."""

import argparse
from datetime import datetime, timezone
from http.client import HTTPConnection
from ipaddress import IPv4Interface
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lan
import server


class AddressTests(unittest.TestCase):
    def test_requires_specific_private_host_and_prefix(self):
        for value in ("10.1.2.3/24", "172.16.8.9/20", "192.168.1.5/24"):
            self.assertEqual(lan.private_interface(value), IPv4Interface(value))
        for value in (
            "0.0.0.0/0", "127.0.0.1/8", "192.0.2.2/24", "10.0.0.8/7",
            "192.168.1.0/24", "192.168.1.255/24", "10.1.2.3", "::1/64", "localhost",
        ):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                lan.private_interface(value)


class PhoneTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(server, "RUNS", folder / "reports"))
        self.enterContext(patch.object(server.marketdata, "load", side_effect=AssertionError))
        service = server.monitor_service.WatchService(
            folder / "test.sqlite3", now=lambda: datetime(2025, 1, 1, tzinfo=timezone.utc)
        )
        self.addCleanup(service.close)
        self.monitor = Mock(wraps=service)
        self.desktop = self.listener(lan.Desktop)
        self.mobile = self.listener(lan.Mobile)
        self.access = lan.Pairing(IPv4Interface("127.0.0.1/24"), self.mobile.server_port)
        for listener in (self.desktop, self.mobile):
            listener.pairing = self.access
            listener.monitor = self.monitor
            self.start(listener)

    def listener(self, handler):
        return self.enterContext(lan.Listener(("127.0.0.1", 0), handler))

    def start(self, listener):
        thread = Thread(target=listener.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(listener.shutdown)

    def request(self, path, *, listener=None, body=None, headers=None, cookie=None, method=None):
        port = (listener or self.mobile).server_port
        user_headers = dict(headers or {})
        if cookie:
            user_headers["Cookie"] = cookie
        if body is not None:
            user_headers.setdefault("Origin", f"http://127.0.0.1:{port}")
            if isinstance(body, dict):
                user_headers["Content-Type"] = "application/json"
                body = json.dumps(body)
        connection = HTTPConnection("127.0.0.1", port, timeout=12)
        try:
            connection.request(method or ("GET" if body is None else "POST"), path, body, user_headers)
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def pair(self, pin=None, **headers):
        return self.request(
            "/pair",
            body=pin if pin is not None else self.access.pin,
            headers={"X-StockLab-Pair": "1", "Content-Type": "text/plain", **headers},
        )

    def login(self):
        status, headers, _ = self.pair()
        self.assertEqual(status, 204)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", headers["Set-Cookie"])
        return headers["Set-Cookie"].partition(";")[0]

    def control(self, command):
        return self.request(
            "/phone/" + command,
            listener=self.desktop,
            body=b"",
            headers={"X-StockLab-Control": self.access.control},
        )[0]

    def test_feature_dashboard_assets_and_local_api(self):
        from feature_lab import Library

        root = self.enterContext(TemporaryDirectory())
        self.desktop.features = Library(root)
        status, _, page = self.request("/?view=features", listener=self.desktop)
        self.assertEqual(status, 200)
        scripts = ["/echarts.min.js", "/simple-statistics.min.js", "/chart.js", "/signals.js",
                   "/features.js", "/app.js"]
        for asset in ["/features.css", *scripts]:
            self.assertIn(asset.encode(), page)
            status, _, body = self.request(asset, listener=self.desktop)
            self.assertEqual(status, 200)
            self.assertTrue(body)
        positions = [page.index(asset.encode()) for asset in scripts]
        self.assertEqual(positions, sorted(positions))
        payload = {"action": "status", "symbol": "AAA"}
        headers = {"X-StockLab-Features": "1"}
        path = "/api/features"
        self.assertEqual(self.request(path, listener=self.desktop, body=payload)[0], 403)
        status, _, body = self.request(path, listener=self.desktop, body=payload, headers=headers)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["symbol"], "AAA")
        self.assertEqual(self.request(path, cookie=self.login(), body=payload, headers=headers)[0], 403)

    def test_default_dashboard_does_not_enable_phone_pairing(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as default:
            thread = Thread(target=default.serve_forever, args=(0.02,), daemon=True)
            thread.start()
            try:
                self.assertEqual(self.request("/phone", listener=default)[0], 404)
                self.assertEqual(self.request("/api/health", listener=default)[0], 200)
                self.assertEqual(self.request("/pair", listener=default, body=b"")[0], 404)
            finally:
                default.shutdown()
                thread.join()

    def test_pairing_page_and_subnet(self):
        status, headers, body = self.request("/phone", listener=self.desktop)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn(b"data:image/svg+xml;base64,", body)
        self.assertIn(self.access.url.encode(), body)
        self.assertIn(self.access.control.encode(), body)
        self.assertNotIn(b"#pair=", body)
        status, _, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b'id="pair"', body)
        self.assertNotIn(b"data:image/svg+xml", body)
        self.assertNotIn(self.access.control.encode(), body)
        for path in ("/pair.js", "/pair.css"):
            self.assertEqual(self.request(path)[0], 200)
        self.assertTrue(self.mobile.verify_request(None, ("127.0.0.2", 1)))
        self.assertFalse(self.mobile.verify_request(None, ("127.0.1.2", 1)))
        self.assertFalse(self.desktop.verify_request(None, ("127.0.0.2", 1)))

    def test_unpaired_requests_cannot_read_data_or_submit_jobs(self):
        for path in ("/api/health", "/api/monitor", "/app.js", "/phone", "/sample/DEMO.csv"):
            self.assertEqual(self.request(path)[0], 401)
            status, _, body = self.request(path, method="HEAD")
            self.assertEqual((status, body), (401, b""))
        for path in ("/api/run", "/api/validate", "/api/monitor", "/api/observations"):
            self.assertEqual(self.request(path, body={})[0], 401)
        self.monitor.action.assert_not_called()
        self.monitor.snapshot.assert_not_called()

    def test_request_origin_and_pin_validation(self):
        self.assertEqual(self.pair(Origin="http://localhost")[0], 403)
        self.assertEqual(self.pair(Host="localhost")[0], 403)
        self.assertEqual(self.pair(**{"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.pair("123")[0], 400)
        self.assertEqual(self.request("/pair", body=self.access.pin)[0], 400)
        self.assertEqual(self.request("/pair", body={"pin": self.access.pin})[0], 400)

    def test_attempt_limit_and_expiration(self):
        with patch.object(lan, "time") as fake_time:
            clock = fake_time.monotonic
            clock.return_value = 100
            for _ in range(5):
                self.assertEqual(self.access.pair("phone", b"0000000x")[0], 403)
            self.assertEqual(self.access.pair("phone", self.access.pin.encode())[0], 429)
            clock.return_value += 61
            status, session_id = self.access.pair("phone", self.access.pin.encode())
            self.assertEqual(status, 204)
            cookie = f"{self.access.cookie}={session_id}"
            self.assertTrue(self.access.verified("phone", cookie))
            self.assertFalse(self.access.verified("other", cookie))
            clock.return_value += lan.SESSION_SECONDS
            self.assertFalse(self.access.verified("phone", cookie))

    def test_desktop_only_controls_and_settings(self):
        cookie = self.login()
        for path in ("/phone", "/phone.js"):
            self.assertEqual(self.request(path, cookie=cookie)[0], 404)
        self.assertEqual(self.request("/api/alpaca", cookie=cookie)[0], 403)
        for path in ("/api/alpaca", "/api/alpaca?x", "/phone/stop", "/phone/rotate"):
            self.assertEqual(self.request(path, cookie=cookie, body={})[0], 403)
        status = self.request("/phone/stop", listener=self.desktop, body=b"")[0]
        self.assertEqual(status, 403)
        self.assertFalse(self.access.stop.is_set())
        self.assertEqual(self.control("stop"), 200)
        # Desktop sends the HTTP response before signalling the listener.
        self.assertTrue(self.access.stop.wait(timeout=1))

    def test_shared_monitor_still_requires_same_origin_and_monitor_header(self):
        cookie = self.login()
        headers = {"X-StockLab-Monitor": "1"}
        self.assertEqual(self.request("/api/monitor", cookie=cookie)[0], 403)
        desktop = self.request("/api/monitor", listener=self.desktop, headers=headers)
        mobile = self.request("/api/monitor", cookie=cookie, headers=headers)
        self.assertEqual(mobile[0], 200)
        self.assertEqual(mobile[2], desktop[2])
        self.assertEqual(json.loads(mobile[2])["items"], [])
        bad = dict(headers, Origin="http://localhost")
        self.assertEqual(self.request("/api/monitor", body={}, cookie=cookie, headers=bad)[0], 403)
        self.monitor.action.assert_not_called()
        action = {"action": "read", "through": 0}
        result = self.request("/api/monitor", body=action, cookie=cookie, headers=headers)
        self.assertEqual(result[0], 200)
        self.assertEqual(json.loads(result[2])["unread"], 0)
        self.monitor.action.assert_called_once_with(action)

    def test_backtest_report_and_revocation(self):
        cookie = self.login()
        status, _, data = self.request(
            "/api/run", cookie=cookie, body={"prices": None, "rules": ["hold"]}
        )
        self.assertEqual(status, 200)
        run = json.loads(data)
        self.assertIn("hold", run["meta"]["results"])
        request = {"id": run["id"], "dataset": "short"}
        self.assertEqual(self.request("/api/observations", body=request, cookie=cookie)[0], 400)
        self.assertEqual(self.request(
            "/api/observations", body=request, cookie=cookie, headers={"Origin": "http://localhost"}
        )[0], 403)
        market = f"/download/{run['id']}/market.csv"
        self.assertEqual(self.request(market)[0], 401)
        self.assertIn(b"trade_count,vwap", self.request(market, cookie=cookie)[2])
        path = f"/download/{run['id']}/report.zip"
        self.assertEqual(self.request(path)[0], 401)
        self.assertTrue(self.request(path, cookie=cookie)[2].startswith(b"PK"))
        old = self.access.pin
        self.assertEqual(self.control("rotate"), 200)
        self.assertEqual(self.request(path, cookie=cookie)[0], 401)
        self.assertEqual(self.pair(old)[0], 403)
        self.assertEqual(self.request(path, cookie=self.login())[0], 200)
