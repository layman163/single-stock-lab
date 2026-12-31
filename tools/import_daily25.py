"""Pin and port daily pandas position functions without executing upstream Python."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

PROJECTS = {
    "Softpandaa": (
        "technical-analysis-backtest",
        "304191d9902ab6d7ced8fe2028cd4d661dc8531d",
        "9ed4dadf286ed6b88532c5f1657675b66c327d7a39a6c377d0efe08ad522d47c",
        "Samson Lam",
        "MIT",
        "DailyTA",
    ),
    "constverum": (
        "Quantdom",
        "e05304006d3805f941d5f1033135730287b447e6",
        "3fb3c3e3d77cd106ef717db26d8d6831f25d60c236cbb5fae3148083d09c9fac",
        "Constverum",
        "Apache-2.0",
        "Quantdom",
    ),
}
FILES = {
    "DailyTA": (
        "src/strategy.py",
        "src/indicators.py",
        "src/config.py",
        "src/backtest.py",
        "backtest.ipynb",
        "LICENSE",
    ),
    "Quantdom": (
        "examples/simple_strategies.py",
        "quantdom/lib/portfolio.py",
        "quantdom/lib/strategy.py",
        "quantdom/__init__.py",
        "LICENSE",
    ),
}

MACD = """
if not i:
    s.fast=s.long=c
    s.avg=s.hist=0
old=s.hist
s.fast+=(c-s.fast)*2/13
s.long+=(c-s.long)*2/27
line=s.fast-s.long
s.avg+=(line-s.avg)/5
s.hist=line-s.avg
"""
CARRY = """
s.up=(s.up or buy) and not exit_long
s.down=(s.down or short) and not exit_short
return int(s.up)-int(s.down)
"""
RULES = {
    "macd_rule": (
        "变宽跟踪线",
        "MACD柱严格跨零换向，按截至当日的收益均值绝对值加样本标准差调整跟踪线，只用收盘判定退出。",
        MACD
        + """
if i:
    r=(c/C[-2]-1)*100
    diff=r-s.flow
    s.flow+=diff/i
    s.decay+=diff*(r-s.flow)
if i>=2:
    width=(abs(s.flow)+(max(0,s.decay)/(i-1))**0.5)/100
    lower=c*(1-width)
    upper=c*(1+width)
    if old<0 and s.hist>0:
        s.side=1
        s.level=lower
    elif old>0 and s.hist<0:
        s.side=-1
        s.level=upper
    elif s.side>0:
        s.level=max(s.level,lower)
        if c<s.level:
            s.side=0
    elif s.side<0:
        s.level=min(s.level,upper)
        if c>s.level:
            s.side=0
return s.side
""",
    ),
    "bollinger_rule": (
        "双层布林再入",
        "突破外侧两倍标准差后等待回穿内侧一倍线，中轨交叉离场，两侧各自记忆，同日退出优先。",
        """
if i<19:
    return 0
avg=sum(C[-20:])/20
std=(sum((x-avg)**2 for x in C[-20:])/20)**0.5
s.active=s.active or c<avg-2*std
s.valid=s.valid or c>avg+2*std
buy=s.active and c>avg-std and C[-2]<=s.bottom
short=s.valid and c<avg+std and C[-2]>=s.top
s.active=s.active and not buy
s.valid=s.valid and not short
exit_long=c>avg and C[-2]<=s.prev
exit_short=c<avg and C[-2]>=s.prev
s.bottom,s.top,s.prev=avg-std,avg+std,avg
"""
        + CARRY,
    ),
    "confirmation_rule": (
        "量价与强度确认",
        "Cutler RSI6、累计成交量加权收盘、滚动方向强度一致且日涨跌与MACD柱变化同向时入场，后两项转向退出。",
        MACD
        + """
nan=float('nan')
s.flow+=c*v
s.decay+=v
if not i:
    s.plus,s.minus,s.dx,s.rs=[],[],[],[]
    s.strength=nan
    s.weight=1
a=h-H[-2] if i else 0
b=L[-2]-l if i else 0
s.plus.append(a if a>b and a>0 else 0)
s.minus.append(b if b>a and b>0 else 0)
p=sum(s.plus[-6:])
m=sum(s.minus[-6:])
if i>=5 and p+m:
    dx=100*abs(p-m)/(p+m)
    s.strength=dx if s.strength!=s.strength else (s.strength*s.weight*5+dx)/(s.weight*5+1)
    s.weight=1
else:
    s.weight*=5/6
s.dx.append(s.strength)
rs=nan
if i>=6:
    changes=[C[j]-C[j-1] for j in range(i-5,i+1)]
    total=sum(abs(x) for x in changes)
    if total:
        rs=100*sum(max(0,x) for x in changes)/total
s.rs.append(rs)
if i<18:
    return 0
mean=sum(s.dx[-14:])/14
cut=mean-(sum((x-mean)**2 for x in s.dx[-14:])/13)**0.5
vw=s.flow/s.decay
base=sum(s.rs[-14:])/14
buy=s.hist>old and c>C[-2] and rs>base and c>vw and s.strength>cut
short=s.hist<old and c<C[-2] and rs<base and c<vw and s.strength<cut
exit_long=c<vw or s.strength<cut
exit_short=c>vw or s.strength>cut
"""
        + CARRY,
    ),
    "ThreeBarStrategy": (
        "三根同向换仓",
        "连续三根收高于开盘则做多，否则连续三根收低或平开收平则做空。每次触发后重新计数。",
        """
s.up=s.up+1 if c>o else 0
s.down=s.down+1 if c<=o else 0
if s.up==3 or s.down==3:
    s.side=100 if s.up==3 else -100
    s.up=s.down=0
return s.side
""",
    ),
}


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != license_hash
    ):
        raise ValueError("Wrong source revision or license")
    path = FILES[framework][0]
    raw = blob(path)
    files = {p: digest(blob(p)) for p in FILES[framework]}
    for name, (title, note, step) in RULES.items():
        if (name == "ThreeBarStrategy") != (framework == "Quantdom"):
            continue
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            note
            + (
                " 原版每侧100股，反手分平开两笔，次开成交。不执行原汇总表末日结算，按平台费率计费。"
                if framework == "Quantdom"
                else " 仅移植原版日线持仓方向，以平台收盘替代复权收盘，目标为多一股、空一股或空仓，次日开盘按平台费率成交。不复制原版收盘成交、全仓复利和末日结算。"
            ),
            framework,
        )
        logic = signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        adjust = "delta=w-self.position.size"
        if framework == "Quantdom":
            notice = "# Copyright © 2017-2019 Constverum. All rights reserved.\n# https://www.apache.org/licenses/LICENSE-2.0"
            adjust = """if self.position.size==w:
            return
        if self.position:
            self.close()
        delta=w"""
        row.update(
            author=author,
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}
# Modified for StockLab: {name}, daily streaming, next-open integer orders
{notice}

{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(None,self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        {adjust}
        if delta>0:
            self.buy(size=delta)
        elif delta<0:
            self.sell(size=-delta)
""",
        )
        yield (
            {
                "owner": owner,
                "revision": commit,
                "name": name,
                "path": path,
                "sha256": digest(raw),
                "reason": "reviewed",
                "id": row["id"],
            },
            row,
            logic,
        )


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {"entries": [row for _, row, _ in records(owner, root) if row]},
    )


def collect(roots):
    items = [x for owner in PROJECTS for x in records(owner, roots[owner])]
    rows = [row for _, row, _ in items if row]
    if {r["name"] for r, row, _ in items if row} != set(RULES) or len(rows) != len(RULES):
        raise ValueError("Missing or duplicate rule")
    recs = [x[0] for x in items]
    return {"entries": rows}, {"records": recs, "counts": Counter(r["reason"] for r in recs)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        parser.add_argument(owner, type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args()
    data, queue = collect(vars(args))
    args.output.write_text(json.dumps(data, ensure_ascii=False))
    args.inventory.write_text(json.dumps(queue, indent=2))
