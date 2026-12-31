"""Replay reviewed daily FMZ entries on an ephemeral loopback Studio server."""

import json
import sys
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parent / "web"))
import oss_catalog
import server
import studio
from import_fmz_signals import COMMIT, DAILY, REPO


def check(conn, host):
    conn.request("GET", "/opensource-strategies.json?v=oss-shards-1")
    response = conn.getresponse()
    catalog = json.loads(response.read())
    if response.status != 200 or catalog != oss_catalog.load():
        raise ValueError("Served catalog differs from verified shards")
    remaining = set(DAILY)
    for row in catalog["entries"]:
        path = row["path"]
        if path not in DAILY or row["sourceUrl"] != f"{REPO}/blob/{COMMIT}/{path}":
            continue
        remaining.remove(path)
        request = {
            **catalog["verification"],
            "action": "run",
            "code": row["code"],
            "entry": row["entry"],
            "params": row["params"],
        }
        conn.request(
            "POST",
            "/api/studio",
            json.dumps(request),
            {
                "Content-Type": "application/json",
                "Origin": "http://" + host,
                "X-StockLab-Studio": "1",
            },
        )
        response = conn.getresponse()
        result = json.loads(response.read())
        if response.status != 200:
            raise ValueError(f"{row['entry']} failed HTTP {response.status}")
        measured = (len(result["rows"]), len(result["fills"]), result["rejected"])
        if measured != (row["bars"], row["fills"], row["rejected"]):
            raise ValueError("Unexpected run for " + row["entry"])
        print(
            row["entry"],
            response.status,
            *measured,
            result["cancelled"],
            sorted({x[4] for x in result["fills"]}),
            flush=True,
        )
    if remaining:
        raise ValueError("Missing reviewed sources")
    print("Verified", len(DAILY))


if __name__ == "__main__":
    if not studio.local_available():
        raise SystemExit("Requires isolated local Studio")
    with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
        thread = Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        address = f"127.0.0.1:{httpd.server_port}"
        client = HTTPConnection(address, timeout=40)
        try:
            check(client, address)
        finally:
            client.close()
            httpd.shutdown()
            thread.join()
