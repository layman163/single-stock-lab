"""Production-style session boundary and the actual HTTPS pull protocol on loopback."""

import hashlib
import hmac
import json
import os
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPSConnection
from pathlib import Path
from unittest.mock import patch

WEB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEB))
import hub_execution as execution
import remote_studio
import server
import strategy_hub as hub
import studio

CFG = {
    "source": "demo",
    "start": "2021-01-04",
    "split": "2023-01-01",
    "end": "2024-12-31",
    "rolling": False,
}
OSS = "oss:1b3e121a4eadf220"
CODE = """import backtrader as bt
class Buy(bt.Strategy):
    def next(self):
        if not self.position:
            self.buy()
"""
SAVE = {
    "action": "save",
    "legacy": "private-label",
    "confirmed": True,
    "entry": "Buy",
    "title": "private-title",
    "code": CODE,
}


class PrivateHandler(server.Handler):
    def log_message(self, *args):
        pass

    def authorized(self):
        values = self.headers.get_all("Cookie", [])
        if len(values) != 1 or not values[0].startswith("__Host-stocklab_session="):
            return False
        stamp = values[0].removeprefix("__Host-stocklab_session=")
        expiry, _, _ = stamp.partition(".")
        return (
            expiry.isdigit()
            and int(expiry) > time.time()
            and hmac.compare_digest(stamp, self.server.sign(expiry))
        )

    def translate(self):
        host = f"127.0.0.1:{self.server.server_port}"
        self.headers.replace_header("Host", host)
        if "Origin" in self.headers:
            self.headers.replace_header("Origin", "http://" + host)

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.host] or not self.authorized():
            return self.respond({}, 401)
        self.translate()
        super().do_GET()

    def do_POST(self):
        if self.headers.get_all("Host") != [self.server.host]:
            return self.respond({}, 403)
        if self.path in ("/api/worker/poll", "/api/worker/result"):
            return self.server.broker.http(self)
        if not self.authorized():
            return self.respond({}, 401)
        if (
            self.headers.get_all("Origin") != ["https://" + self.server.host]
            or self.headers.get("Sec-Fetch-Site") == "cross-site"
        ):
            return self.respond({}, 403)
        self.translate()
        super().do_POST()


@unittest.skipUnless(shutil.which("openssl") and sys.platform == "linux", "Linux TLS integration")
class RemoteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name)
        cert = self.cert = root / "cert.pem"
        key = root / "key.pem"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=127.0.0.1",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
                "-out",
                cert,
                "-keyout",
                key,
            ],
            check=True,
            stderr=subprocess.PIPE,
        )
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        self.client = ssl.create_default_context(cafile=str(cert))
        http = self.http = server.ThreadingHTTPServer(("127.0.0.1", 0), PrivateHandler)
        http.socket = ctx.wrap_socket(http.socket, server_side=True)
        http.features = http.monitor = None
        http.host = f"127.0.0.1:{http.server_port}"
        self.origin = "https://" + http.host
        secret = secrets.token_bytes(32)
        http.sign = lambda x: x + "." + hmac.new(secret, x.encode(), hashlib.sha256).hexdigest()
        self.cookie = "__Host-stocklab_session=" + http.sign(str(int(time.time()) + 600))
        http.hub_root = root
        http.hub_auth = lambda _: "site-owner"
        self.token = secrets.token_hex(32)
        self.worker = {"Authorization": "Bearer " + self.token, "Cookie": ""}
        self.broker = http.broker = remote_studio.Broker(hub.digest(self.token))
        self.addCleanup(studio.configure_remote, studio._remote)
        studio.configure_remote(self.broker)
        execution.configure(self.broker)
        self.addCleanup(execution.configure, None)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        # Frontend lacks a local worker, even on the Linux CI runner.
        for name in ("sandbox", "local_sandbox"):
            p = patch.object(studio, name, side_effect=AssertionError("frontend fallback"))
            self.addCleanup(p.stop)
            self.addCleanup(p.start().assert_not_called)
        p = patch.object(studio, "local_available", return_value=False)
        p.start()
        self.addCleanup(p.stop)

    def post(self, obj, path="/api/hub", status=200, headers=None):
        c = HTTPSConnection("127.0.0.1", self.http.server_port, context=self.client, timeout=65)
        try:
            c.request(
                "POST" if obj is not None else "GET",
                path,
                json.dumps(obj) if obj is not None else None,
                {
                    "Content-Type": "application/json",
                    "X-StockLab-Hub": "2",
                    "Origin": self.origin,
                    "Cookie": self.cookie,
                    **(headers or {}),
                },
            )
            r = c.getresponse()
            data = r.read()
            self.assertEqual(r.status, status, data[:180])
            return json.loads(data) if obj is not None else data
        finally:
            c.close()

    def test_boundary(self):
        self.post(None, "/strategies", 401, self.worker)
        self.post(None, "/strategies")
        req = {"action": "library", "subject": "site-owner"}
        for cookie in ("", "__Host-stocklab_session=" + self.http.sign("1"), self.cookie + "bad"):
            self.post(req, status=401, headers={"Cookie": cookie})
        self.post(req, status=401, headers=self.worker)
        for key, value in (
            ("Origin", "https://other.invalid"),
            ("Host", "other.invalid"),
            ("Sec-Fetch-Site", "cross-site"),
        ):
            self.post(req, status=403, headers={key: value})
        self.post({}, "/api/worker/poll", 401)
        self.broker.poll()
        self.assertFalse(execution.ready())
        self.post({}, "/api/worker/poll", headers=self.worker)
        self.assertTrue(execution.ready())
        original = self.post({"action": "get", "uid": OSS})["row"]
        fork = self.post(
            dict(action="save", **{"from": OSS}, base=original["hash"], title="private-title")
        )
        self.post(SAVE)
        public = self.post({"action": "public"})
        self.assertFalse(public["localLogin"])
        with hub.open_db(self.root, "site-owner") as db:
            batch = hub.prepare(db, {**CFG, "selection": public["rows"]})
            self.assertEqual(
                db.execute("SELECT count(*) FROM tasks WHERE job=?", (batch,)).fetchone()[0],
                len(public["rows"]),
            )
        db.close()
        self.assertNotIn("private-title", str(public))
        self.assertNotIn("private-label", str(public))
        self.assertEqual(len(self.post(req)["rows"]), 2)
        with patch.object(self.broker, "submit", side_effect=AssertionError) as submit:
            for action, more in (
                ("studio", fork),
                ("replay", fork),
                ("imports", {"code": CODE}),
                ("start", dict(**CFG, selection=[fork])),
            ):
                self.post(
                    dict(
                        action=action,
                        **more,
                        remoteConsent={"action": action, "target": execution.TARGET},
                    ),
                    status=400,
                )
            execution.configure(self.broker, allow_private=True)
            self.post(dict(action="studio", **fork), status=400)
            self.post(
                {
                    "action": "imports",
                    "code": CODE,
                    "remoteConsent": {"action": "imports", "target": "https://other.invalid"},
                },
                status=400,
            )
            self.broker.authenticated_seen -= 60
            self.post({"action": "studio", "uid": OSS, "hash": original["hash"]}, status=400)
            submit.assert_not_called()

    def wait(self, fn):
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            result = fn()
            if result:
                return result
            time.sleep(0.08)
        self.fail("timed out")

    def stopped(self, job):
        def check():
            result = self.post({"action": "status", "id": job})
            return result if result["state"] != "running" else None

        return self.wait(check)

    @unittest.skipUnless(studio.local_available(), "isolated worker required")
    def test_real_worker(self):
        rows = self.post({"action": "public"})["rows"]
        native = next(r for r in rows if r["origin"] == "native")
        oss = next(r for r in rows if r["uid"] == OSS)
        self.post({}, "/api/worker/poll", headers=self.worker)
        with patch.object(remote_studio, "TIMEOUT", 1):
            job = self.post(dict(action="start", selection=[native, {**oss, "code": CODE}], **CFG))[
                "id"
            ]
            lost = self.wait(
                lambda: self.post({}, "/api/worker/poll", headers=self.worker).get("payload")
            )
            self.assertEqual(lost["entry"], "Pine_FMZ_DirectionalStop")
            first = self.stopped(job)
            self.assertEqual(first["state"], "offline")
            self.assertEqual(len(first["summaries"]), 1)
        self.broker.authenticated_seen = float("-inf")
        credential_file = self.root / "credential"
        credential_file.write_text(self.token)
        proc = subprocess.Popen(
            [
                sys.executable,
                WEB / "remote_studio.py",
                "--url",
                self.origin,
                "--token-file",
                credential_file,
            ],
            env={**os.environ, "SSL_CERT_FILE": str(self.cert), "NO_PROXY": "127.0.0.1"},
        )
        self.addCleanup(proc.wait, 10)
        self.addCleanup(proc.terminate)
        self.wait(execution.ready)
        self.post({"action": "resume", "id": job})
        done = self.stopped(job)
        self.assertEqual(done["state"], "complete")
        self.assertEqual(next(s for s in done["summaries"] if s["uid"] == native["uid"]), first["summaries"][0])
        detail = self.post({"action": "detail", "id": job, "uid": OSS})
        self.assertEqual(detail["executor"], execution.TARGET)
        self.assertEqual(detail["plan"]["strategies"][0]["hash"], oss["hash"])
        self.assertTrue(all(x["status"] == "ok" for x in detail["rows"]), str(detail["rows"])[:300])
        self.assertEqual(detail["rows"][0]["metrics"]["prefix_audit"], "consistent")
        self.assertGreater(self.post(dict(action="studio", **oss))["fills"], 0)
        execution.configure(self.broker, allow_private=True)

        def consent(action):
            return {"target": execution.TARGET, "action": action}

        code = "from stocklab.custom import Positive\n" + CODE.replace(
            "if not self.position:", "if not self.position and Positive(self.data.close[0]):"
        )
        lib = "def Positive(price):\n    return price>0"
        old = self.post(
            {
                **SAVE,
                "code": code,
                "modules": {"Positive": lib},
                "moduleVersions": {"Positive": 7},
                "remoteConsent": consent("save"),
            }
        )
        request = dict(action="start", selection=[old], **CFG)
        self.post(request, status=400)
        job = self.post({**request, "remoteConsent": consent("start")})["id"]
        self.post({"action": "cancel", "id": job})
        self.assertEqual(self.stopped(job)["state"], "paused")
        self.post(
            {
                "action": "save",
                "from": old["uid"],
                "base": old["hash"],
                "title": "updated",
                "modules": {"Positive": lib.replace(">", "<")},
                "moduleVersions": {"Positive": 8},
                "remoteConsent": consent("save"),
            }
        )
        self.post({"action": "resume", "id": job}, status=400)
        self.post({"action": "resume", "id": job, "remoteConsent": consent("resume")})
        result = self.stopped(job)["summaries"][0]
        self.assertEqual(result["hash"], old["hash"])
        self.assertGreater(result["fills"], 0)
        detail = self.post({"action": "detail", "id": job, "uid": old["uid"]})
        self.assertEqual(detail["plan"]["strategies"][0]["dependencies"], old["dependencies"])
        # The second close passes the cash check. The next open covers
        # the short, but leaves insufficient cash to open the long leg.
        flip = self.post(
            {
                **SAVE,
                "legacy": "gap-reversal",
                "title": "gap reversal",
                "code": """import backtrader as bt
class Buy(bt.Strategy):
    def next(self):
        if len(self)==1: self.sell(size=1000)
        if len(self)==2: self.buy(size=2920)
""",
                "remoteConsent": consent("save"),
            }
        )
        key = self.post(
            dict(action="start", selection=[flip], remoteConsent=consent("start"), **CFG)
        )["id"]
        state = self.stopped(key)
        self.assertEqual(state["state"], "complete")
        detail = self.post({"action": "detail", "id": key, "uid": flip["uid"]})
        self.assertEqual(detail["executor"], execution.TARGET)
        base = next(
            r["metrics"]
            for r in detail["rows"]
            if r["window"] == "full" and r["scenario"] == "base"
        )
        self.assertEqual((base["fills"], base["rejected"], base["short_bars"]), (2, 1, 1))
        self.assertEqual(base["prefix_audit"], "consistent")
        self.assertEqual(state["summaries"][0]["fills"], 2)
        if os.environ.get("STOCKLAB_TEST_REMOTE_UI") == "1":
            subprocess.run(
                ["node", WEB.parent / "verify_hub_remote.cjs"],
                input=json.dumps(
                    {"origin": self.origin, "cookie": self.cookie, "oss": OSS, "uid": old["uid"]}
                ),
                text=True,
                check=True,
                timeout=100,
            )
