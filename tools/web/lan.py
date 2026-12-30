"""Opt-in phone access to the dashboard on one explicitly selected private IPv4 subnet."""

import argparse
import base64
from collections import defaultdict, deque
from contextlib import ExitStack
import hmac
from http.cookies import CookieError, SimpleCookie
from http.server import ThreadingHTTPServer
import io
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from pathlib import Path
import secrets
import socket
from string import Template
import sys
from threading import BoundedSemaphore, Event, Lock, Thread
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server

PRIVATE_RANGES = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
SESSION_SECONDS = 30 * 86400
PAIR_PAGE = (server.STATIC / "pair.html").read_bytes()
CONTROL_PAGE = Template((server.STATIC / "phone.html").read_text(encoding="utf-8"))
PAIR_CSS = (server.STATIC / "pair.css").read_bytes()
PAIR_JS = (server.STATIC / "pair.js").read_bytes()
CONTROL_JS = (server.STATIC / "phone.js").read_bytes()


def private_interface(value):
    try:
        interface = IPv4Interface(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("请提供电脑的 IPv4 地址和子网前缀长度。") from exc
    network = interface.network
    if (
        not any(network.subnet_of(block) for block in PRIVATE_RANGES)
        or interface.ip in (network.network_address, network.broadcast_address)
    ):
        raise argparse.ArgumentTypeError("请指定专用局域网中的主机地址和子网前缀长度。")
    return interface


def qr_data(url):
    # Keep QR generation local. The fragment is removed before the dashboard loads.
    import qrcode
    from qrcode.image.svg import SvgPathFillImage

    image = qrcode.make(url, image_factory=SvgPathFillImage)
    svg = io.BytesIO()
    image.save(svg)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.getvalue()).decode("ascii")


class Pairing:
    """In-memory access shared by the loopback and phone listeners."""

    def __init__(self, interface, port):
        self.network = interface.network
        self.host = f"{interface.ip}:{port}"
        self.url = f"http://{self.host}/"
        self.cookie = f"stocklab_pair_{port}"
        self.control = secrets.token_urlsafe(32)
        self.stop = Event()
        self.lock = Lock()
        self.pin = None
        self.rotate()

    def rotate(self):
        with self.lock:
            pin = self.pin
            while pin == self.pin:
                pin = f"{secrets.randbelow(10**8):08d}"
            self.page = CONTROL_PAGE.substitute(
                url=self.url,
                pin=f"{pin[:4]} {pin[4:]}",
                qr=qr_data(self.url + "#pair=" + pin),
                control=self.control,
            ).encode("utf-8")
            self.pin = pin
            self.sessions = {}
            self.failed = defaultdict(deque)

    def pair(self, ip, pin):
        now = time.monotonic()
        with self.lock:
            recent = self.failed[ip]
            while recent and now - recent[0] >= 60:
                recent.popleft()
            if len(recent) >= 5:
                return 429, None
            if not hmac.compare_digest(self.pin.encode("ascii"), pin):
                recent.append(now)
                return 403, None
            recent.clear()
            self.sessions = {k: v for k, v in self.sessions.items() if v[1] > now}
            if len(self.sessions) >= 100:
                self.sessions.pop(next(iter(self.sessions)))
            session_id = secrets.token_urlsafe(32)
            self.sessions[session_id] = (ip, now + SESSION_SECONDS)
            return 204, session_id

    def verified(self, ip, cookies):
        try:
            item = SimpleCookie(cookies).get(self.cookie)
        except CookieError:
            return False
        with self.lock:
            record = self.sessions.get(item.value) if item else None
            return bool(record and record[0] == ip and record[1] > time.monotonic())


class Desktop(server.Handler):
    """Only the loopback socket serves the PIN and the controls."""

    def do_GET(self):
        port = self.server.server_port
        navigation = (
            self.path == "/phone"
            and self.headers.get("Sec-Fetch-Mode") == "navigate"
            and self.headers.get_all("Host") in ([f"127.0.0.1:{port}"], [f"localhost:{port}"])
        )
        if not navigation and not self.local():
            return self.respond({"error": "仅限本机访问。"}, 403)
        if self.path == "/phone":
            return self.send_bytes(self.server.pairing.page, "text/html; charset=utf-8")
        if self.path == "/phone.js":
            return self.send_bytes(CONTROL_JS, "application/javascript; charset=utf-8")
        if self.path == "/pair.css":
            return self.send_bytes(PAIR_CSS, "text/css; charset=utf-8")
        super().do_GET()

    do_HEAD = do_GET

    def do_POST(self):
        if self.path not in ("/phone/rotate", "/phone/stop"):
            return super().do_POST()
        pairing = self.server.pairing
        if (
            not self.local()
            or self.headers.get_all("Origin") != ["http://" + self.headers["Host"]]
            or self.headers.get_all("X-StockLab-Control") != [pairing.control]
            or "Transfer-Encoding" in self.headers
            or self.headers.get_all("Content-Length", ["0"]) != ["0"]
        ):
            return self.respond({"error": "请从电脑上的配对页操作。"}, 403)
        if self.path == "/phone/rotate":
            pairing.rotate()
            return self.respond({"ok": True})
        self.respond({"ok": True})
        pairing.stop.set()


class Mobile(server.Handler):
    """Authenticate before dispatching any dashboard, API or download request."""

    def local(self):
        host = self.server.pairing.host
        if self.headers.get_all("Host") != [host]:
            return False
        if self.command in ("GET", "HEAD") and self.path.partition("?")[0] in ("/", "/index.html"):
            return True
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            return False
        origins = self.headers.get_all("Origin", [])
        return origins == ["http://" + host] or (self.command != "POST" and not origins)

    def authorized(self):
        return self.server.pairing.verified(self.client_address[0], self.headers.get("Cookie", ""))

    def do_GET(self):
        if not self.local():
            return self.respond({"error": "请使用电脑显示的局域网地址。"}, 403)
        path = self.path.partition("?")[0]
        if path == "/pair.js":
            return self.send_bytes(PAIR_JS, "application/javascript; charset=utf-8")
        if path == "/pair.css":
            return self.send_bytes(PAIR_CSS, "text/css; charset=utf-8")
        if path == "/favicon.ico":
            return self.send_bytes(b"", "image/x-icon", 204)
        if not self.authorized():
            if path in ("/", "/index.html"):
                return self.send_bytes(PAIR_PAGE, "text/html; charset=utf-8")
            return self.respond({"error": "请刷新页面并重新配对。"}, 401)
        if path.startswith("/api/") and path not in ("/api/health", "/api/monitor"):
            return self.respond({"error": "请在电脑的本机工作台管理行情设置。"}, 403)
        super().do_GET()

    do_HEAD = do_GET

    def accept_pairing(self):
        if (
            self.headers.get_all("Content-Length") != ["8"]
            or "Transfer-Encoding" in self.headers
            or self.headers.get_content_type() != "text/plain"
            or self.headers.get_all("X-StockLab-Pair") != ["1"]
        ):
            return self.respond({"error": "请输入 8 位配对码。"}, 400)
        pairing = self.server.pairing
        status, session_id = pairing.pair(self.client_address[0], self.rfile.read(8))
        if status == 429:
            return self.respond({"error": "尝试次数过多，请等一分钟后重试。"}, status)
        if not session_id:
            return self.respond({"error": "配对码不正确，请查看电脑上的最新配对码。"}, status)
        self.send_response(204)
        self.send_header(
            "Set-Cookie",
            f"{pairing.cookie}={session_id}; HttpOnly; SameSite=Strict; Path=/; "
            f"Max-Age={SESSION_SECONDS}",
        )
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_POST(self):
        if not self.local():
            return self.respond({"error": "请从局域网工作台操作。"}, 403)
        if self.path == "/pair":
            return self.accept_pairing()
        if not self.authorized():
            return self.respond({"error": "请刷新页面并重新配对。"}, 401)
        if self.path.partition("?")[0] not in (
            "/api/run", "/api/validate", "/api/monitor", "/api/observations"
        ):
            return self.respond({"error": "此操作仅限电脑端。"}, 403)
        super().do_POST()


class Listener(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        self.slots = BoundedSemaphore(24)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def verify_request(self, request, addr):
        if self.RequestHandlerClass is Desktop:
            return addr[0] == "127.0.0.1"
        return IPv4Address(addr[0]) in self.pairing.network

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def serve(interface, port):
    with ExitStack() as stack:
        desktop = stack.enter_context(Listener(("127.0.0.1", port), Desktop))
        mobile = stack.enter_context(Listener((str(interface.ip), port), Mobile))
        pairing = Pairing(interface, port)
        desktop.features = server.start_features()
        if desktop.features:
            stack.callback(desktop.features.close)
        monitor = server.monitor_service.WatchService()
        stack.callback(monitor.close)
        monitor.start()
        for listener in (desktop, mobile):
            listener.pairing = pairing
            listener.monitor = monitor
            Thread(target=listener.serve_forever, daemon=True).start()
            stack.callback(listener.shutdown)
        print(f"Single Stock Lab · http://127.0.0.1:{port}/phone  查看配对码", flush=True)
        try:
            pairing.stop.wait()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description="Single Stock Lab · 专用局域网手机配对")
    parser.add_argument("address", type=private_interface, help="电脑的专用 IPv4 地址/子网前缀长度")
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()
    if not 1024 <= options.port <= 65535:
        parser.error("请选择 1024 至 65535 之间的端口。")
    try:
        serve(options.address, options.port)
    except ModuleNotFoundError as exc:
        if exc.name != "qrcode":
            raise
        parser.error('请在项目根目录执行 python -m pip install -e ".[web]" 更新网页依赖。')
    except OSError as exc:
        parser.error(f"无法启动，请检查地址、端口和本机权限。{exc}")


if __name__ == "__main__":
    main()
