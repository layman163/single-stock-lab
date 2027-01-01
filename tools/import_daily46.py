"""Build reviewed daily single-stock exposure ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

import import_daily39 as prior
import import_daily45 as lab
from import_daily35 import Q
from import_daily45 import BASE, OWNER
from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

PROJECTS = {
    Q: (
        "quant-backtest-strategies",
        "2b04fe4ebe33e971b1a8c79c54c0083927b2ff80",
        "69cac9c2ef642afe94fbe2e10c32fe205faa02b818d39f4734f2d09ef1689d8a",
        "ludoonchart",
        "MIT",
        "Ludoon",
    ),
    OWNER: (*lab.PROJECTS[OWNER][:-1], "LabGuards"),
}
FILES = {
    Q: ("LICENSE", "backtest/engine.py"),
    OWNER: lab.FILES[OWNER],
}
RISK = prior.RISK
COSTS = {
    Q: "复现原日线连续目标。原版按前日目标乘收盘收益，按换手扣费0.1%及滑点0.05%，不计算整股。平台逐日按目标调仓，即使目标不变也可能再次委托。",
    OWNER: lab.COSTS[OWNER],
}
DISCLOSURES = {
    "Qma_slope": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/2、14/18、15/6、32/22、3/125。两档演示最低权益约5632、52339，三组10万探针最低约17759。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qhigh_proximity": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为31/9、17/136、20/32、9/42、8/33。两档演示最低权益约10000、100000，三组10万探针最低约78968。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "Qvol_expansion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为19/10、21/42、13/48、6/47、8/98。两档演示最低权益约9053、88666，三组10万探针最低约91978。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "Qtrend_low_vol": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为86/26、42/186、20/31、22/22、15/46。两档演示最低权益约9981、98393，三组10万探针最低约68328。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qtrend_with_stop": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为54/29、30/304、33/42、50/64、40/57。两档演示最低权益约9898、96317，三组10万探针最低约43165。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qsell_in_may": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为11/3、15/15、12/9、12/25、11/27。两档演示最低权益约6058、60755，三组10万探针最低约46704。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "BWeekdayEffect": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为264/71、52/177、76/115、58/124、46/130。两档演示最低权益约7646、87271，三组10万探针最低约86326。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。",
    "BTurtle": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为47/1、48/5、39/2、92/4、149/3。两档演示最低权益约8987、90625，三组10万探针最低约72382。",
}
RULES = {}


def daily(name, title, note, step, file="more"):
    RULES["Q" + name] = (Q, "strategies/" + file + ".py", title, note, step)


def guard(name, title, note, step, file="stops"):
    RULES["B" + name] = (OWNER, BASE + file + ".py", title, note, step)


daily(
    "ma_slope",
    "长均线十日斜率",
    "100日均价高于十日前的读数即持有，不比较当日价格和均线。",
    "return int(i>=109 and sum(C[-100:])>sum(C[-110:-10]))",
)
daily(
    "high_proximity",
    "百日高位区间",
    "收盘仍处于含当日的100日最高收盘下方5%以内即持有，离开区间清仓。",
    "return int(i>=99 and c>=max(C[-100:])*.95)",
)
daily(
    "vol_expansion",
    "单日扩张与指数线离场",
    "上涨额超过当日14日平均真实波幅的1.5倍入场，跌破10日EMA退出，入场当日不检查离场。",
    """s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
s.prev=c if not i else (1-2/11)*s.prev+2/11*c
if not s.active:s.active=i>=13 and c-C[-2]>1.5*sum(s.vols[-14:])/14
elif c<s.prev:s.active=False
return int(s.active)""",
)
daily(
    "trend_low_vol",
    "趋势与低波双重门槛",
    "高于百日均价且20日收益总体波动不高于近250期中位数才持有，波动至少60个样本。",
    """if i<20:return 0
s.vols.append(np.std(np.array(C[-20:])/C[-21:-1]-1))
return int(i>=99 and c>sum(C[-100:])/100 and s.vols[-1]<=np.median(s.vols[-250:]))""",
)
daily(
    "trend_with_stop",
    "趋势内收盘追踪与再入",
    "站上百日均线入场，跌破均线或持有期最高收盘减三倍14日简单真实波幅时退出，次日允许再入。只看收盘，无盘中保护单。",
    """s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
if i<99:return 0
m=sum(C[-100:])/100
if s.active:
    s.top=max(s.top,c)
    if c<m or c<s.top-3*sum(s.vols[-14:])/14:s.active=False
elif c>m:
    s.active=True
    s.top=c
return int(s.active)""",
    "library",
)
daily(
    "sell_in_may",
    "冬季持有",
    "按信号日月份，11月至翌年4月持有，5月至10月空仓。",
    "return int(day.month in (11,12,1,2,3,4))",
)
guard(
    "WeekdayEffect",
    "周五目标",
    "仅周五收盘生成持有目标，下一个交易日收盘撤回，不采用周末收益替代。",
    "return int(day.weekday()==4)",
    "seasonal",
)

ATR = """if not i:return 0
s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])))
if i==N:s.atr=np.mean(s.vols)
if i>N:s.atr=(1-1/N)*s.atr+1/N*s.vols[-1]
"""
guard(
    "Turtle",
    "锁定首笔波幅的分层突破",
    "第220根起收盘突破前20日高点时锁定20日Wilder波幅，每再涨半个锁定波幅加一层，最多四层。每层目标随当日收盘变化，总权重封顶100%。收盘跌破前10日低点或最近加仓参考收盘减两倍锁定波幅退出，无盘中保护单。",
    ATR.replace("N", "20")
    + """if i<219:return 0
if not s.side:
    if c>max(H[-21:-1]) and s.atr>0:
        s.side=1
        s.prev=c
        s.unit=s.atr
elif c<min(L[-11:-1]) or c<s.prev-2*s.unit:s.side=0
elif s.side<4 and c>=s.prev+.5*s.unit:
    s.side+=1
    s.prev=c
return min(s.side*(.01*c/s.unit),1) if s.side else 0""",
    "turtle",
)


def records(
    owner,
    root,
    *,
    projects=PROJECTS,
    rules=RULES,
    disclosures=DISCLOSURES,
    files_by_owner=FILES,
    costs=COSTS,
):
    repo, commit, license_hash, author, license_id, framework = projects[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != license_hash
    ):
        raise ValueError("Wrong source revision or license")
    for name, (source_owner, path, title, note, step) in rules.items():
        if source_owner != owner:
            continue
        raw = blob(path)
        cls = next(
            n
            for n in ast.parse(raw).body
            if isinstance(n, ast.ClassDef if owner == OWNER else ast.FunctionDef)
            and n.name == name[1:]
        )
        lines = f"源文件第{cls.lineno}–{cls.end_lineno}行。"
        files = {file: digest(blob(file)) for file in (*files_by_owner[owner], path)}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            RISK + costs[owner] + lines + note + disclosures.get(name, ""),
            framework,
        )
        logic = "import numpy as np\n" + signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        init = "" if owner == Q else "        self.last_weight=0\n"
        guard_change = (
            ""
            if owner == Q
            else "        if w==self.last_weight:return\n        self.last_weight=w\n"
        )
        strategy = f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()
{init}
    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
{guard_change}        self.order_target_size(target=int(self.broker.getvalue()*w/c))
"""
        row.update(
            author=author,
            **({"sourceClass": cls.name} if owner == OWNER else {"sourceFunction": cls.name}),
            sourceLines=[cls.lineno, cls.end_lineno],
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}#L{cls.lineno}-L{cls.end_lineno}
# Author: {author}
# Modified for StockLab: {name}, daily streaming, next-open integer orders
{notice}

{logic}
{strategy}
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
        collect=lambda root: {
            "entries": [row for _, row, _ in records(owner, root) if row]
            + (lab.importer(owner).collect(root)["entries"] if owner == OWNER else [])
        },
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
