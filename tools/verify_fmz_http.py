"""Replay reviewed daily FMZ entries on an ephemeral loopback Studio server."""

import json
import sys
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parent / "web"))
import import_pine_archive as archive
import oss_catalog
import server
import studio
from import_fmz_signals import COMMIT, DAILY, FUNCTIONS, HISTORY, PENDING, PERSISTENT, REPO


def check(conn, host):
    conn.request("GET", "/opensource-strategies.json?v=oss-shards-1")
    response = conn.getresponse()
    catalog = json.loads(response.read())
    if response.status != 200 or catalog != oss_catalog.load():
        raise ValueError("Served catalog differs from verified shards")
    selected = {f"{REPO}/blob/{COMMIT}/{path}" for path in DAILY}
    if "--functions" in sys.argv:
        selected = {f"{REPO}/blob/{COMMIT}/{path}" for path in FUNCTIONS}
        selected.update(f"{archive.REPO}/blob/{archive.COMMIT}/{path}" for path in archive.REVIEWED)
    if "--persistent" in sys.argv:
        selected = {f"{REPO}/blob/{COMMIT}/{path}" for path in PERSISTENT}
        selected.update(
            f"{archive.REPO}/blob/{archive.COMMIT}/{path}" for path in archive.PERSISTENT
        )
    if "--history" in sys.argv:
        selected = {f"{REPO}/blob/{COMMIT}/{path}" for path in HISTORY}
    if "--pending" in sys.argv:
        selected = {f"{REPO}/blob/{COMMIT}/{path}" for path in PENDING}
    if "--daily10" in sys.argv:
        import import_gekko_signals as gekko
        import import_quantstrat_signals as quantstrat

        selected = {f"{gekko.REPO}/blob/{gekko.COMMIT}/strategies/{key}.js" for key in gekko.RULES}
        selected.add(f"{quantstrat.REPO}/blob/{quantstrat.COMMIT}/demo/macd.R")
    if "--research" in sys.argv:
        selected = {
            r["sourceUrl"]
            for r in catalog["entries"]
            if r["framework"] in ("ai_quant_trade", "py-trade-signal")
        }
        if len(selected) != 14:
            raise ValueError("Unexpected research source set")
    if "--scale" in sys.argv:
        selected = {
            r["sourceUrl"]
            for r in catalog["entries"]
            if r["framework"] in ("trading-utils", "Gekko-Strategies")
        }
        if len(selected) != 4:
            raise ValueError("Unexpected scaling source set")
    # Several independently reviewed signal functions may share one upstream file.
    field = "sourceUrl"
    if "--users" in sys.argv:
        field = "id"
        selected = {
            r[field]
            for r in catalog["entries"]
            if r["framework"] in ("Fary Huo", "maverick-mcp", "AI-Strategies-StockMarket")
        }
        if len(selected) != 14:
            raise ValueError("Unexpected user rule set")
    if "--systems" in sys.argv:
        field = "id"
        selected = {
            r[field] for r in catalog["entries"] if r["framework"] in ("quant-100", "minibt")
        }
        if len(selected) != 22:
            raise ValueError("Unexpected daily system set")
    if "--manifest" in sys.argv:
        from release_batch import selected as load_selection

        field = "id"
        selected = {x["id"] for x in load_selection(catalog)}
    remaining = selected.copy()
    for row in catalog["entries"]:
        path = row[field]
        if path not in selected:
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
        if "--manifest" in sys.argv:
            from release_batch import emit

            emit(row["id"], bars=measured[0], fills=measured[1], rejected=measured[2])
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
    print("Verified", len(selected))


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
