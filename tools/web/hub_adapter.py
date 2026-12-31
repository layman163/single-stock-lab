"""Optional loopback upstream for a same-origin authenticated HTTPS deployment."""

import argparse
import re
from http.server import ThreadingHTTPServer

import server
import strategy_hub


class HubOnly(server.Handler):
    def local(self):
        path = self.path.partition("?")[0]
        if self.command == "POST":
            if path != "/api/hub":
                return False
        elif path not in ("/strategies", "/dependencies.js", "/hub.js", "/hub.css"):
            return False
        return (
            self.headers.get_all("Host") == [self.server.hub_origin[8:]]
            and self.headers.get("Sec-Fetch-Site") != "cross-site"
        )


def upstream(root, origin, auth=strategy_hub.identity, port=0):
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?", origin):
        raise ValueError("HTTPS origin required")
    http = ThreadingHTTPServer(("127.0.0.1", port), HubOnly)
    http.hub_root = root
    http.hub_origin = origin
    http.hub_auth = auth
    return http


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--port", type=int, default=8838)
    args = parser.parse_args()
    with upstream(args.data, args.origin, port=args.port) as http:
        http.serve_forever()
