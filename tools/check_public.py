"""Check the Git index without printing matched values. Review the diff too."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {
    "LICENSE",
    "pyproject.toml",
    "examples/research.toml",
    "examples/validation.toml",
    ".gitignore",
    ".gitattributes",
    "README.md",
    "README.en.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "tools/requirements-lumibot.txt",
    "启动网页版.command",
    "启动单股回测.command",
    "tools/prepare_local.zsh",
    "tools/web/static/index.html",
    "tools/web/static/studio.html",
    "tools/verify_strategy_hub.cjs",
    "tools/web/tests/verify_capacity.cjs",
    "tools/verify_hub_remote.cjs",
    "tools/verify_daily_ui.cjs",
    "tools/web/tests/daily_tapes.txt",
    "tools/web/tests/daily_bt_orders.txt",
    "tools/web/tests/cohort_orders.txt",
    "tools/web/tests/selection_orders.txt",
    "tools/web/tests/batch20_orders.txt",
    "tools/web/tests/batch21_orders.txt",
    "tools/web/tests/batch24_orders.txt",
    "tools/web/tests/batch25_orders.txt",
    "tools/web/tests/batch26_orders.txt",
    "tools/web/tests/batch27_orders.txt",
    "tools/web/tests/batch28_orders.txt",
    "tools/web/tests/batch29_orders.txt",
    "tools/web/tests/batch30_orders.txt",
    "tools/web/tests/batch31_orders.txt",
    "tools/web/tests/batch32_orders.txt",
    "tools/web/tests/batch33_orders.txt",
    "tools/web/tests/batch34_orders.txt",
    "tools/web/tests/batch35_orders.txt",
    "tools/web/tests/batch36_orders.txt",
    "tools/web/tests/batch37_orders.txt",
    "tools/web/tests/batch38_orders.txt",
    "tools/web/tests/batch39_orders.txt",
    "tools/web/tests/batch40_orders.txt",
    "tools/web/tests/batch41_orders.txt",
    "tools/web/tests/batch42_orders.txt",
    "tools/web/tests/batch43_orders.txt",
    "tools/web/tests/batch44_orders.txt",
    "tools/web/tests/batch45_orders.txt",
    "tools/web/tests/batch46_orders.txt",
    "tools/web/tests/batch47_orders.txt",
    "tools/web/tests/batch48_orders.txt",
    "tools/web/tests/batch49_orders.txt",
    "tools/web/tests/batch50_orders.txt",
    "tools/web/tests/batch51_orders.txt",
    "tools/web/tests/batch52_orders.txt",
    "tools/web/tests/batch53_orders.txt",
    "tools/web/tests/batch54_orders.txt",
    "tools/web/tests/batch55_orders.txt",
    "tools/web/tests/batch56_orders.txt",
    "tools/web/tests/batch57_orders.txt",
    "tools/web/tests/batch58_orders.txt",
    "tools/web/tests/batch59_orders.txt",
    "tools/web/tests/batch60_orders.txt",
    "tools/web/tests/batch61_orders.txt",
    "tools/web/tests/batch62_orders.txt",
    "tools/web/tests/batch63_orders.txt",
    "tools/web/tests/batch64_orders.txt",
    "tools/web/tests/batch65_orders.txt",
    "tools/web/tests/batch66_orders.txt",
    "tools/web/tests/batch67_orders.txt",
    "tools/near_duplicates.json",
    "docs/replay-v3-14.json",
    "tools/web/tests/fixtures/td-232b137.txt",
    "tools/web/tests/ampyfin_orders.txt",
    "tools/web/tests/ampyfin_followup.txt",
    "tools/web/tests/ampyfin_candles.txt",
    "tools/web/static/dependencies.js",
    "tools/web/static/hub.html",
    "tools/web/static/hub.css",
    "tools/web/static/hub.js",
    "tools/web/static/evaluation.html",
    "tools/web/static/evaluation.js",
    "tools/web/static/evaluation.css",
    "tools/web/static/studio.css",
    "tools/web/static/studio.js",
    "tools/web/static/opensource-strategies.json",
    "tools/web/static/representative-stocks.json",
    "tools/web/static/representative-stocks.js",
    "tools/web/static/representative-stocks.css",
    "docs/licenses/Apache-2.0.txt",
    "docs/licenses/MPL-2.0.txt",
    "docs/licenses/Jesse-MIT.txt",
    "docs/licenses/Jason-Gin-MIT.txt",
    "docs/licenses/PyAlgoTrade-Notice.txt",
    "tools/web/static/pair.html",
    "tools/web/static/pair.css",
    "tools/web/static/pair.js",
    "tools/web/static/phone.html",
    "tools/web/static/phone.js",
    "tools/web/static/style.css",
    "tools/web/static/app.js",
    "tools/web/static/chart.js",
    "tools/web/static/signals.js",
    "tools/web/static/features.js",
    "tools/web/static/features.css",
    "tools/web/static/vendor/echarts/LICENSE",
    "tools/web/static/vendor/echarts/NOTICE",
    "tools/web/static/vendor/echarts/licenses/LICENSE-d3",
    "tools/web/static/vendor/simple-statistics/LICENSE",
    "tools/web/static/parameters.js",
    "tools/web/static/combinations.css",
    "tools/web/static/combinations.js",
    "tools/web/static/watch.css",
    "tools/web/static/watch.js",
}
# Exact upstream distributions only. Do not relax the size limit for other assets.
VENDOR_SHA256 = {
    "tools/web/static/vendor/codemirror/LICENSE":
        "168a4becc968f5001e2ee2e0291b6e4daabafc1894a11ade1e11d56e96096e07",
    "tools/web/static/vendor/codemirror/codemirror.css":
        "eb494ea972d2661ef86f7f6ac656dd6786d721e49c9c1b46e1eb967e4b6f9bf3",
    "tools/web/static/vendor/codemirror/codemirror.js":
        "8e8b5e3cc4be7530a9b6b624bce95ff966cd667283005a103739fe37d3bdd97c",
    "tools/web/static/vendor/codemirror/python.js":
        "19a59ca387addb04e95002c9adbe2b8c231427ce49369ac537107e3088a6947c",
    "tools/web/static/vendor/codemirror/show-hint.css":
        "9058c1c14fcdae199b490bb6214f36a216b9ce84d7df2084830ebb6a60337651",
    "tools/web/static/vendor/codemirror/show-hint.js":
        "6d940e45a07c13abd1e872802ba20f91f809d4b583afcd58a8058e25c7f0cfce",
    "tools/web/static/vendor/echarts/echarts.min.js":
        "b66b25aeb4df84e33199dc21694014d336d222cbd9deb0e5a7c14bd6aa0d0fd0",
    "tools/web/static/vendor/simple-statistics/simple-statistics.min.js":
        "def2ecb8f7ab1e137d630ceb97ca1ecb6ce0543843e15a951965d8d166a69b24",
}
SOURCE_DIRS = {"stocklab", "examples", "tools", "tests"}
PATTERNS = {
    "absolute local path": r"(?i)(?:[a-z]:[\\/]+(?:users|documents and settings|program files|work|dev|projects)[\\/]|/(?:home|users|mnt|private/var|root)/[^/\s]+/)",
    "credential block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "access token": r"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{28,})",
    "inline credentials": r"https?://[^/\s:@]+:[^/\s@]+@",
    "secret assignment": r"""(?im)^\s*(?:api[_-]?key|password|token|access_token|client_secret)\s*[:=]\s*["']?[^\s"']{8,}""",
    "email": r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}",
}


def catalog_file(name):
    return name == "tools/web/static/opensource-strategies.json" or bool(
        re.fullmatch(r"tools/web/static/opensource-strategies-[0-9]{3}\.json", name)
    )


def allowed(name):
    p = PurePosixPath(name)
    if name in ROOT_FILES or name in VENDOR_SHA256 or catalog_file(name):
        return True
    if any(x.startswith(".") for x in p.parts[1:]) or p.name.startswith(".env"):
        return False
    if p.parts[0] in SOURCE_DIRS:
        return p.suffix == ".py" and not p.name.endswith((".local.py", ".private.py"))
    if p.parts[0] == "docs":
        return p.suffix == ".md"
    return p.parts[0] == ".github" and p.suffix in (".md", ".yml", ".yaml")


def findings(name, data):
    if not allowed(name):
        return ["unexpected file type or location"]
    if name in VENDOR_SHA256:
        if hashlib.sha256(data).hexdigest() != VENDOR_SHA256[name]:
            return ["unexpected third-party distribution"]
        # These exact upstream bytes contain a copyright email or the
        # syntax highlighter's "token: function(...)" callback.
        if name in ("tools/web/static/vendor/codemirror/LICENSE",
                    "tools/web/static/vendor/codemirror/python.js"):
            return []
    # This one source catalog contains independently licensed strategy bodies.
    # Keep all existing content/secret checks and bound its size separately.
    elif len(data) > (1_000_000 if catalog_file(name) else 250_000) or b"\x00" in data:
        return ["binary or oversized file"]
    try:
        content = data.decode("utf-8")
    except UnicodeError:
        return ["non-UTF-8 file"]
    if catalog_file(name):
        # Inspect decoded Python too; JSON escapes newlines and backslashes.
        try:
            catalog = json.loads(content)
            if catalog["schema"] != 1 or not isinstance(catalog["entries"], list):
                raise ValueError
            sources = [r.get("code", "") for r in catalog["entries"]]
            if any(not isinstance(code, str) for code in sources):
                raise ValueError
            content += "\n" + "\n".join(sources)
        except (ValueError, KeyError, TypeError, AttributeError):
            return ["invalid public strategy catalog"]
    return [label for label, pattern in PATTERNS.items() if re.search(pattern, content)]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    issues = 0
    records = git("ls-files", "--stage", "-z").split(b"\0")
    for record in filter(None, records):
        meta, path = record.split(b"\t", 1)
        mode, oid, stage = meta.split()
        name = path.decode("utf8")
        if mode not in (b"100644", b"100755") or stage != b"0":
            problems = ["unmerged or non-regular entry"]
        else:
            problems = findings(name, git("cat-file", "blob", oid.decode("ascii")))
        if problems:
            issues += 1
            print(
                f"Check entry {issues}: {', '.join(problems)}. Inspect the staged diff locally.",
                file=sys.stderr,
            )
    if not issues:
        print(f"Checked {len(records) - 1} staged files. Manual review is still required.")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
