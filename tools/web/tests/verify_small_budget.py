"""Supplement the default 100k release checks for rows disclosing 10k demo counts."""

import json
import re
import sys
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily_hub as hub
from release_batch import selected
from verify_fmz_http import oss_catalog, server


class SmallSite(hub.RemoteTests):
    def post(self, obj, *args, **kwargs):
        if obj and obj.get("action") == "start":
            obj = {**obj, "capital": 10000}
        result = super().post(obj, *args, **kwargs)
        if obj and obj.get("action") == "detail":
            self.assertEqual(result["plan"]["capital"], 10000)
        return result


def check_http():
    catalog = oss_catalog.load()
    rows = {r["id"]: r for r in catalog["entries"]}
    items = selected(catalog)
    with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as site:
        host = f"127.0.0.1:{site.server_port}"
        thread = Thread(target=site.serve_forever, daemon=True)
        thread.start()
        conn = HTTPConnection(host, timeout=60)
        try:
            for item in items:
                row = rows[item["id"]]
                req = {
                    **catalog["verification"],
                    "cash": 10000,
                    "action": "run",
                    **{k: row[k] for k in ("code", "entry", "params")},
                }
                conn.request(
                    "POST",
                    "/api/studio",
                    json.dumps(req),
                    {
                        "Origin": "http://" + host,
                        "Content-Type": "application/json",
                        "X-StockLab-Studio": "1",
                    },
                )
                response = conn.getresponse()
                data = json.loads(response.read())
                pair = re.search(r"成交/拒单分别为(\d+)/(\d+)", row["note"])
                if (
                    response.status != 200
                    or not pair
                    or len(data["rows"]) != row["bars"]
                    or (len(data["fills"]), data["rejected"]) != tuple(map(int, pair.groups()))
                ):
                    raise ValueError(row["entry"])
                print("HTTP", item["id"], *pair.groups(), flush=True)
        finally:
            conn.close()
            site.shutdown()
            thread.join()


if __name__ == "__main__":
    if not hub.studio.local_available() or not selected():
        raise SystemExit("Requires isolated Studio and a nonempty --manifest")
    check_http()
    fixture = SmallSite()
    try:
        fixture.setUp()
        hub.check(fixture)
    finally:
        fixture.doCleanups()
