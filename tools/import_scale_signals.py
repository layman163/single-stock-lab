"""Pinned user strategy ports. Upstream Python and JavaScript remain inert Git blobs."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_community_catalog import entry, sha

PROJECTS = {
    "namuan": (
        "trading-utils",
        "595361fb2444660b19715144860f093686038e77",
        "b405d276c04b4e75994050cc1fec2167c44498a5fa5716653af3c8a78fc2b615",
    ),
    "crypto49er": (
        "Gekko-Strategies",
        "653ec5df3a57b751716856a5f9c2c19e6cfa53c3",
        "02ec4f4c113d62f05280f4eaa4424fd1b7946c8f02bd8679ca7c65f3bc845951",
    ),
}
NOTES = {
    "Namuan_MovingScale": (
        "均线顺序与剩余现金分批买入",
        "收盘高于百日线且百日线高于两百日线时，每日用剩余现金一半按收盘价向下取整买入，收盘跌破百日线清仓。",
    ),
    "Namuan_StrengthScale": (
        "四段现金比例与强弱极值",
        "保留原非优化入口 RSI10 的 20/90 严格阈值。按剩余现金的 5%、15%、30%、50% 买入，卖出累计申报量。原规则按申报推进，拒单或持仓发生公司行动后申报量可能与实际持仓不符。",
    ),
    "Namuan_Ladder": (
        "十档均线独立锁存",
        "第 201 根起按 20 至 200 每隔 20 根逐档判断，每档独立记忆最近一次有效买卖。共用零至十股信号仓位，允许同日多笔。仅移植订单序列，原收盘记账改为下一开盘执行，未成交不修改信号账本。",
    ),
    "Crypto49er_EmaStack": (
        "三线排列与中长线退出",
        "按同名 TOML 的 8、21、55 期 EMA，以简单均值初始化。快线高于中线且中线高于慢线时发多头建议，中线低于慢线发退出建议。仅移植 Gekko 信号，工作台映射为一股做多及清仓。",
    ),
}
RULES = [
    (
        "namuan",
        "bt_sma_scale_in_strategy.py",
        "Namuan_MovingScale",
        """
def __init__(self):
    self.a=bt.indicators.MovingAverageSimple(self.data,period=100)
    self.b=bt.indicators.MovingAverageSimple(self.data,period=200)

def next(self):
    c=self.data.close[0]
    if self.b[0]<self.a[0]<c:
        qty=int(self.broker.getcash()*0.5/c)
        if qty>0:
            self.buy(size=qty)
    if self.position and c<self.a[0]:
        self.sell(size=self.position.size)
""",
    ),
    (
        "namuan",
        "bt_rsi_scale_in_strategy.py",
        "Namuan_StrengthScale",
        """
def __init__(self):
    self.r=bt.indicators.RSI(self.data,period=10,upperband=90,lowerband=20)
    self.step=0
    self.total=0

def next(self):
    if self.step<4 and self.r[0]<20:
        qty=int(self.broker.getcash()*[0.05,0.15,0.3,0.5][self.step]/self.data.close[0])
        self.buy(size=qty)
        self.step+=1
        self.total+=qty
    if self.step and self.r[0]>90:
        self.sell(size=self.total)
        self.total=0
        self.step=0
""",
    ),
    (
        "crypto49er",
        "Fibonacci Trendlines.js",
        "Crypto49er_EmaStack",
        """
def __init__(self):
    self.fast=bt.indicators.EMA(self.data,period=8)
    self.mid=bt.indicators.EMA(self.data,period=21)
    self.slow=bt.indicators.EMA(self.data,period=55)
    self.advised=False

def next(self):
    if self.fast[0]>self.mid[0]>self.slow[0] and not self.advised:
        self.advised=True
        self.buy(size=1)
    if self.advised and self.mid[0]<self.slow[0]:
        self.advised=False
        self.close()
""",
    ),
    (
        "namuan",
        "backtest-scale-in-out.py",
        "Namuan_Ladder",
        """
def __init__(self):
    self.side={}
    self.units=0

def next(self):
    if len(self)<=200:
        return
    c=self.data.close[0]
    for width in range(20,201,20):
        avg=sum(self.data.close.get(size=width))/width
        if c>avg and self.side.get(width)!=1 and self.units<10:
            self.buy(size=1)
            self.units+=1
            self.side[width]=1
        elif c<avg and self.side.get(width)!=-1 and self.units>0:
            self.sell(size=1)
            self.units-=1
            self.side[width]=-1
""",
    ),
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def collect(root, owner):
    repo, rev, license_hash = PROJECTS[owner]

    def raw(path):
        return subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", rev + ":" + path]
        )

    if sha(root) != rev or digest(raw("LICENSE")) != license_hash:
        raise ValueError("Unexpected source or license")
    notice = indent(raw("LICENSE").decode().strip(), "# ")
    rows = []
    for who, file, name, body in RULES:
        if who != owner:
            continue
        title, note = NOTES[name]
        if file.startswith("bt_"):
            note += " 保留 Backtrader 下单规则。使用工作台行情和费率，不沿用原 Yahoo 复权源与单边 0.1% 设置。"
        note += " 日线收盘决策，次日开盘市价执行。未复现上游收益或滑点。"
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            rev,
            file,
            name,
            repo + " · " + title,
            "MIT",
            note,
            repo,
        )
        files = {"LICENSE": license_hash}
        if owner == "crypto49er":
            config = "Fibonacci Trendlines.toml"
            files[config] = digest(raw(config))
        row.update(
            author=owner,
            sourceFiles=files,
            sourceSha256=digest(raw(file)),
            fingerprint=digest(body.encode()),
            code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Daily adaptation for Single Stock Lab.
{notice}
import backtrader as bt

class {name}(bt.Strategy):
{indent(body.strip(), "    ")}
""",
        )
        rows.append(row)
    return {"entries": rows}


def importer(owner):
    repo, commit, _ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: collect(root, owner),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in PROJECTS:
        parser.add_argument(k, type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    rows = [r for k in PROJECTS for r in collect(getattr(a, k), k)["entries"]]
    a.output.write_text(json.dumps({"entries": rows}, ensure_ascii=False), encoding="utf8")
