"""Run the selected public selection in a temporary HTTPS hub and isolated pull worker."""

import os
import subprocess
import sys
import time
from pathlib import Path

WEB = Path(__file__).resolve().parent / "web"
sys.path.insert(0, str(WEB / "tests"))
from test_hub_remote import CFG, RemoteTests, execution, studio


def check(site):
    credential = site.root / "worker"
    credential.write_text(site.token)
    worker = subprocess.Popen(
        [
            sys.executable,
            WEB / "remote_studio.py",
            "--url",
            site.origin,
            "--token-file",
            credential,
        ],
        env={**os.environ, "SSL_CERT_FILE": str(site.cert), "NO_PROXY": "127.0.0.1"},
    )
    site.addCleanup(worker.wait, 10)
    site.addCleanup(worker.terminate)
    site.wait(execution.ready)
    public = site.post({"action": "public"})
    site.assertFalse(public["remote"]["privateEnabled"])
    research = "--research" in sys.argv
    frameworks = ("ai_quant_trade", "py-trade-signal") if research else ("Gekko", "quantstrat")
    expected = 14 if research else 9
    if "--scale" in sys.argv:
        frameworks, expected = ("trading-utils", "Gekko-Strategies"), 4
    if "--users" in sys.argv:
        frameworks, expected = ("Fary Huo", "maverick-mcp", "AI-Strategies-StockMarket"), 14
    if "--systems" in sys.argv:
        frameworks, expected = ("quant-100", "minibt"), 22
    rows = [x for x in public["rows"] if x["origin"] == "oss" and x["tags"][0] in frameworks]
    site.assertEqual(len(rows), expected)
    selection = [{"uid": x["uid"], "hash": x["hash"]} for x in rows]
    job = site.post({**CFG, "action": "start", "selection": selection})
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        status = site.post({**job, "action": "status"})
        if status["state"] != "running":
            break
        if worker.poll() is not None:
            raise RuntimeError("Worker stopped")
        time.sleep(1)
    site.assertEqual(status["state"], "complete")
    for row in rows:
        detail = site.post({**job, "action": "detail", "uid": row["uid"]})
        site.assertEqual(detail["executor"], execution.TARGET)
        site.assertEqual(detail["plan"]["strategies"][0]["hash"], row["hash"])
        site.assertEqual(len(detail["rows"]), 6)
        site.assertTrue(all(x["status"] == "ok" for x in detail["rows"]))
        site.assertEqual(detail["rows"][0]["metrics"]["prefix_audit"], "consistent")
        site.assertIsNone(detail["methodology"]["slippage"])
        print(row["title"], detail["summaries"][0]["fills"], "fills", flush=True)


if __name__ == "__main__":
    if not studio.local_available():
        raise SystemExit("Isolated Studio is required")
    fixture = RemoteTests()
    try:
        fixture.setUp()
        check(fixture)
    finally:
        fixture.doCleanups()
