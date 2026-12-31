"""Rebuild the reviewed daily quantstrat MACD rule from a pinned Git tree."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from import_community_catalog import entry, sha

REPO = "https://github.com/braverock/quantstrat"
COMMIT = "1114e4a1a8a3b68d2fb7a62b52d743cbc5e4b39f"
SOURCE = "258ccffddf4c37e7868950c870852909396c182369675d4abf37f024c386e968"
AUTHOR = "Peter Carl, Dirk Eddelbuettel, Brian G. Peterson, Jeffrey Ryan, and Joshua Ulrich"
BODY = """
import backtrader as bt

class Quantstrat_SignalZero(bt.Strategy):
    def __init__(self):
        self.fast=self.slow=self.signal=None
        self.percent=[]

    def next(self):
        d=self.data.close
        if len(self)<12:
            return
        self.fast=sum(d.get(size=12))/12 if self.fast is None else 2/13*d[0]+11/13*self.fast
        if len(self)<26:
            return
        self.slow=sum(d.get(size=26))/26 if self.slow is None else 2/27*d[0]+25/27*self.slow
        pct=100*(self.fast/self.slow-1)
        if self.signal is None:
            self.percent.append(pct)
            if len(self.percent)==9:
                self.signal=sum(self.percent)/9
            return
        previous=self.signal
        self.signal=.2*pct+.8*previous
        if previous<=0 and self.signal>0:
            self.buy(size=100)
        elif previous>=0 and self.signal<0 and self.position:
            self.close()
"""


def collect(root):
    def read(path):
        return subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", COMMIT + ":" + path]
        )

    path = "demo/macd.R"
    if (
        sha(root) != COMMIT
        or hashlib.sha256(read(path)).hexdigest() != SOURCE
        or b"License: GPL-3\n" not in read("DESCRIPTION")
    ):
        raise ValueError("Unexpected quantstrat source or license")
    row = entry(
        REPO,
        COMMIT,
        path,
        "Quantstrat_SignalZero",
        "quantstrat · 百分比 MACD 信号线过零",
        "GPL-3.0-only",
        "日线收盘价 12、26 根 EMA 的百分比差再做 9 根 EMA。信号线由非正转正买 100 股，由非负转负清仓。按 TTR 用首段均值初始化。工作台下一开盘撮合和费率，未复制 R 的默认成交价格、初始资金及数据调整。",
        "quantstrat",
    )
    code = (
        f"""# SPDX-License-Identifier: GPL-3.0-only
# Source: {row["sourceUrl"]}
# Copyright (c) 2009-2012 {AUTHOR}
# Modified for daily StockLab execution. GPL v3 in repository LICENSE. No warranty.
"""
        + BODY
    )
    row.update(
        code=code,
        author=AUTHOR,
        sourceSha256=SOURCE,
        sourceFiles={
            p: hashlib.sha256(read(p)).hexdigest()
            for p in ["DESCRIPTION", "R/signals.R", "R/ruleOrderProc.R"]
        },
        fingerprint=hashlib.sha256(BODY.encode()).hexdigest(),
    )
    return {"entries": [row]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(collect(args.source), ensure_ascii=False), encoding="utf8")
