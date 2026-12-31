"""Authenticated, bounded pull worker for a remotely isolated Studio.

The frontend never imports user code. Workers have no inbound network listener.
A single dedicated worker polls over TLS; its token cannot authenticate users.
"""
import argparse
import hashlib
import hmac
import json
import secrets
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

MAX_BODY = 6 * 1024 * 1024
HEARTBEAT = 12
TIMEOUT = 48


class BrokerError(ValueError):
    pass


class WorkerRejected(BrokerError):
    """The isolated executor returned a strategy error rather than losing contact."""


def encode(obj):
    data = json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()
    if len(data) > MAX_BODY:
        raise BrokerError("Worker message exceeds size limit")
    return data


class Broker:
    def __init__(self, token_hash):
        if len(token_hash) != 64 or any(c not in "0123456789abcdef" for c in token_hash):
            raise ValueError("Invalid worker token hash")
        self.token_hash = token_hash
        self.condition = threading.Condition()
        self.last_seen = float("-inf")
        self.job = None
        self.authenticated_seen = float("-inf")

    def authenticated_available(self):
        with self.condition:
            return time.monotonic() - self.authenticated_seen < HEARTBEAT and self.available()

    def authenticate(self, headers):
        if len(headers) != 1 or not headers[0].startswith("Bearer "):
            return False
        credential = headers[0][7:]
        return len(credential) == 64 and hmac.compare_digest(
            hashlib.sha256(credential.encode()).hexdigest(), self.token_hash
        )

    def available(self):
        with self.condition:
            return time.monotonic() - self.last_seen < HEARTBEAT or (
                self.job is not None and self.job["claimed"]
            )

    def submit(self, payload):
        encode(payload)
        with self.condition:
            if time.monotonic() - self.last_seen >= HEARTBEAT and not (
                self.job and self.job["claimed"]
            ):
                raise BrokerError("Remote Studio worker is offline")
            if self.job is not None:
                raise BrokerError("Remote Studio worker is busy; retry shortly")
            job = dict(id=secrets.token_hex(24), payload=payload, claimed=False, result=None)
            self.job = job
            try:
                ready = self.condition.wait_for(lambda: job["result"] is not None, timeout=TIMEOUT)
                if not ready:
                    raise BrokerError("Remote Studio worker timed out")
                result = job["result"]
                if "error" in result:
                    raise WorkerRejected(str(result["error"])[:600])
                return result
            finally:
                self.job = None
                self.condition.notify_all()

    def poll(self):
        with self.condition:
            self.last_seen = time.monotonic()
            job = self.job
            if job is None or job["claimed"]:
                return {"job": None}
            message = {"job": job["id"], "payload": job["payload"]}
            encode(message)
            job["claimed"] = True
            return message

    def finish(self, message):
        if not isinstance(message, dict) or set(message) != {"job", "result"}:
            raise BrokerError("Invalid worker result")
        if not isinstance(message["result"], dict):
            raise BrokerError("Invalid worker result")
        encode(message)
        with self.condition:
            job = self.job
            if not job or not job["claimed"] or job["result"] is not None or (
                message["job"] != job["id"]
            ):
                raise BrokerError("Unknown or expired job")
            job["result"] = message["result"]
            self.last_seen = time.monotonic()
            self.condition.notify_all()
            return {"ok": True}

    def http(self, handler):
        """Handle exact worker routes before browser authentication, after host checks."""
        if not self.authenticate(handler.headers.get_all("Authorization", [])):
            return handler.respond({"error": "Worker authentication required"}, 401)
        lengths = handler.headers.get_all("Content-Length", [])
        if (handler.headers.get("Transfer-Encoding") or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit()
                or len(lengths[0]) > 8 or int(lengths[0]) > MAX_BODY
                or handler.headers.get_content_type() != "application/json"):
            return handler.respond({"error": "Invalid worker message"}, 400)
        try:
            handler.connection.settimeout(10)
            raw = handler.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                raise BrokerError("Incomplete message")
            message = json.loads(raw)
            # Publish the authenticated heartbeat before a waiting submitter can
            # consume the result and start the next case after a long execution.
            with self.condition:
                if handler.path == "/api/worker/poll" and message == {}:
                    result = self.poll()
                elif handler.path == "/api/worker/result":
                    result = self.finish(message)
                else:
                    raise BrokerError("Invalid worker request")
                self.authenticated_seen = time.monotonic()
            return handler.respond(result)
        except (ValueError, OSError, OverflowError, RecursionError):
            return handler.respond({"error": "Invalid or expired worker message"}, 400)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def worker(url, token_file):
    import studio

    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or (
        parsed.path not in ("", "/") or parsed.query or parsed.fragment
    ):
        raise ValueError("Worker requires an exact HTTPS origin")
    url = url.rstrip("/")
    credential = Path(token_file).read_text(encoding="ascii").strip()
    if len(credential) != 64 or any(c not in "0123456789abcdef" for c in credential):
        raise ValueError("Invalid worker token")
    opener = urllib.request.build_opener(NoRedirect())

    def call(path, obj):
        req = urllib.request.Request(
            url + "/api/worker/" + path, data=encode(obj), method="POST",
            headers={"Authorization": "Bearer " + credential, "Content-Type": "application/json",
                     "User-Agent": "StockLab-Isolated-Worker/1"},
        )
        with opener.open(req, timeout=10) as response:
            data = response.read(MAX_BODY + 1)
            if len(data) > MAX_BODY:
                raise BrokerError("Worker response exceeds size limit")
            return json.loads(data)

    # Real sandbox execution, not just presence of executable files.
    probe = studio.local_sandbox({"action": "inspect", "code": "import backtrader as bt\nclass Probe(bt.Strategy): pass"})
    if not any(row.get("name") == "Probe" for row in probe.get("classes", [])):
        raise RuntimeError("Sandbox self-test failed")
    print("Remote Studio sandbox self-test passed", flush=True)
    while True:
        try:
            message = call("poll", {})
            if message["job"] is not None:
                try:
                    payload = message["payload"]
                    if not isinstance(payload, dict) or payload.get("action") not in ("inspect", "run"):
                        raise BrokerError("Invalid action")
                    result = studio.local_sandbox(payload)
                    encode(result)
                except (ValueError, OSError, TypeError, KeyError, OverflowError, RecursionError) as exc:
                    result = {"error": str(exc)[:600]}
                call("result", {"job": message["job"], "result": result})
            else:
                time.sleep(1)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            # Never log token, request contents, or arbitrary strategy output.
            print("Worker transport error:", type(exc).__name__, flush=True)
            time.sleep(5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Remote isolated StockLab Studio worker")
    parser.add_argument("--url", required=True)
    parser.add_argument("--token-file", required=True)
    args = parser.parse_args()
    worker(args.url, args.token_file)
