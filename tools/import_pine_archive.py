"""Read only individually licensed scripts with matching bylines in the Pine archive."""

import hashlib
import re
import subprocess

from import_community_catalog import entry, sha
from pine_subset import render, require

REPO = "https://github.com/trading-developer/tradingview-pine-scripts"
COMMIT = "bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800"
REVIEWED = {
    "Donchian Channels System [racer8].pine": (
        "DonchianMiddle",
        "收盘突破前20根高低点开仓，越过当期区间中点平仓",
    ),
    "Triple RSI strategy.pine": ("ThreeRsi", "RSI7、14、21同步上穿30或下穿70时反手"),
    "T3 crossover strategy.pine": ("T3Lag", "三次广义双指数平滑后，T3与两根前的自身交叉时反手"),
    "ChBrkOutStrategySMA.pine": (
        "BreakSma",
        "七日高低点突破配合实体方向与SMA9、21排列，均线反向交叉平仓",
    ),
    "FMC.pine": ("RsiPulse", "RSI2低于10开多，高于70平仓，绘图均线未参与下单"),
}


def extract(text):
    # The archive doubles spaces throughout the copied page, including indentation.
    page = text.replace("  ", " ")
    match = re.search(
        r"^//[^\n]*Mozilla Public License 2.0.*?\nExpand \(\d+ lines\)\s*\Z",
        page,
        re.DOTALL | re.MULTILINE,
    )
    require(
        match
        and page.count("\nExpand (") == 1
        and len(re.findall(r"^Author: ", page, re.MULTILINE)) == 1,
        "Incomplete or ambiguous archive",
    )
    source = match[0].split("\nExpand (")[0]
    author = re.search(r"^Author: (.*)$", page, re.MULTILINE)
    by = re.search(r"^//\s*©\s*(.*)$", source, re.MULTILINE)
    require(
        author and by and author[1].strip() and author[1].strip().lower() == by[1].strip().lower(),
        "Archive attribution",
    )
    require(
        source.count("//@version") == 1
        and source.count("©") == 1
        and source.count("Mozilla Public License 2.0") == 1
        and "strategy.entry(" in source,
        "Ambiguous body",
    )
    return source


PERSISTENT = {
    "Profitable Contrarian scalping.pine": (
        "ContrarianVwma",
        "对SMA5做成交量加权，快线5穿越200反向入场，穿越20退出相应持仓",
    )
}


def collect(root):
    require(sha(root) == COMMIT, "Unexpected archive revision")
    rows = []
    for path, (name, note) in (REVIEWED | PERSISTENT).items():
        raw = subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", COMMIT + ":" + path]
        )
        source = extract(raw.decode())
        row = entry(
            REPO,
            COMMIT,
            path,
            "Pine_Archive_" + name,
            note,
            "MPL-2.0",
            note + "。仅移植署名一致的MPL脚本。",
            "Pine",
        )
        row["sourceSha256"] = hashlib.sha256(raw).hexdigest()
        rows.append(
            render(source, row, stateful="persistent" if path in PERSISTENT else "functions")
        )
    require(len({row["entry"].casefold() for row in rows}) == len(rows), "Duplicate adapter name")
    return {"entries": rows}
