"""Run optional LumiBot in a fresh interpreter, leaving the caller untouched."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def digest(book):
    return hashlib.sha256(
        json.dumps([book.path, book.fills], separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def check(symbol, rows, states, rule, bp, capital, rate, expected):
    payload = dict(sym=symbol, rows=rows, sg=states, rule=rule, bp=bp, capital=capital, rate=rate)
    worker = Path(__file__).with_name("_native.py")
    env = os.environ.copy()
    if env.get("STOCKLAB_LUMIBOT_CORE"):
        env["STOCKLAB_LUMIBOT_CORE"] = str(Path(env["STOCKLAB_LUMIBOT_CORE"]).resolve(strict=True))
    with tempfile.TemporaryDirectory(prefix="stocklab-") as work:
        p = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(worker)],
            input=json.dumps(payload, allow_nan=False),
            text=True,
            capture_output=True,
            encoding="utf8",
            cwd=work,
            env=env,
            timeout=240,
        )
    if p.returncode != 0:
        message = (p.stderr or p.stdout).strip()[-1500:]
        raise RuntimeError(f"LumiBot check failed for {rule}, see docs/lumibot.md\n{message}")
    if "STOCKLAB_OK=" + digest(expected) not in p.stdout.splitlines():
        raise RuntimeError(f"LumiBot ledger or fills differ for {rule}")
