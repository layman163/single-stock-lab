"""Build reviewed daily SysStrat position ports from immutable source objects."""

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
    "SoulDancer27": (
        "sysstrat",
        "4ee60b96dde5f6c100d57903980f69c5dbf6182e",
        "094302d17d0201604f4d5b6c927ca9fe4f841224a2a03cbe5020d402a027cba3",
        "SoulDancer27",
        "MIT",
        "SysStrat",
    )
}
MODULES = (
    "core.asset",
    "core.capital",
    "core.models",
    "core.sizers",
    "strategies.base",
    "strategies.transforms",
    "engine.vectorized",
)


def path_of(module):
    return "sysstrat/" + module.replace(".", "/") + ".py"


FILES = ("LICENSE", *(path_of(m) for m in MODULES))
# Unbiased exponentially weighted variance with the first observation as seed.
VAR = """
if not i:
    return 0
r=c/C[-2]-1
if i==1:
    s.avg,s.var,s.sq=r,0,1
else:
    s.var=(1-alpha)*(s.var+alpha*(r-s.avg)**2)
    s.avg+=alpha*(r-s.avg)
    s.sq=(1-alpha)**2*s.sq+alpha**2
vol=(s.var/(1-s.sq))**.5 if i>1 else 0
"""
TREND = (
    """
if not i:
    s.fast=s.slowline=s.eq=c
s.fast+=(c-s.fast)*2/17
s.slowline+=(c-s.slowline)*2/65
s.eq+=(c-s.eq)/3
alpha=1/13
"""
    + VAR
    + """
ann=max(.05,vol*252**.5)
risk=c*ann/252**.5+1e-9
trend=(s.fast-s.slowline)/risk
"""
)
RULES = {
    "ewmac": (
        "EWMACStrategy",
        "波动调整指数价差",
        "16/64指数价差按25期波动调整，年化波动下限5%。",
        TREND
        + """
return trend/2.467 if i>=64 else 0
""",
    ),
    "acceleration": (
        "AccelerationStrategy",
        "趋势加速度",
        "波动调整后的16/64指数价差相对16日前的变化，预热80日。",
        TREND
        + """
s.vols.append(trend)
return (trend-s.vols[-17])/1.4379 if i>=80 else 0
""",
    ),
    "mean_reversion": (
        "MeanReversionStrategy",
        "顺势回归与波动分位",
        "5期均衡偏离需与趋势同向，结合相对波动的扩展分位调节。",
        TREND
        + """
if i==1:
    s.ranks=[1,1]
    s.mult=.5
else:
    s.vols.append(ann)
    window=s.vols[-2560:]
    ratio=ann/(sum(window)/len(window))
    s.ranks.append(ratio)
    q=sum(1 for x in s.ranks if x<=ratio)/len(s.ranks)
    s.mult+=(2-1.5*q-s.mult)*2/11
adj=(s.eq-c)/risk
return adj*s.mult/.6425 if i>=64 and adj*trend>0 else 0
""",
    ),
    "time_series_momentum": (
        "TimeSeriesMomentumStrategy",
        "跳月风险调整动量",
        "21日前相对252日前价格涨幅按63期指数波动与231日跨度调整。",
        "alpha=1/32\n"
        + VAR
        + """
return (C[-22]/C[-253]-1)/(vol*231**.5+1e-9) if i>=252 else 0
""",
    ),
    "bollinger": (
        "BollingerMeanReversionStrategy",
        "连续逆向带宽仓位",
        "40日偏离均值的样本标准分取负再除以二，连续调整。",
        """
if i<40:
    return 0
a=sum(C[-40:])/40
sd=(sum((x-a)**2 for x in C[-40:])/39)**.5
return (a-c)/sd/2 if sd else 0
""",
    ),
    "breakout": (
        "BreakoutStrategy",
        "平滑区间突破强度",
        "40日通道相对位置经10期指数平滑，按11.665折算。",
        """
hi=max(C[-40:])
lo=min(C[-40:])
if not i:
    s.w=0
if hi>lo:
    x=40*(c-(hi+lo)/2)/(hi-lo)
    s.flow=(s.w*s.flow+2*x/11)/(s.w+2/11) if s.valid else x
    s.valid=True
    s.w=1
s.w*=9/11
return s.flow/11.665 if i>=40 else 0
""",
    ),
    "donchian": (
        "DonchianStrategy",
        "双向通道与退场线",
        "突破前55日收盘区间直接反手，前20日反向突破退场。自第二根起使用可见历史。",
        """
if i:
    if s.side<=0 and c>max(C[-56:-1]):
        s.side=1
    elif s.side>=0 and c<min(C[-56:-1]):
        s.side=-1
    elif (s.side>0 and c<min(C[-21:-1])) or (s.side<0 and c>max(C[-21:-1])):
        s.side=0
return s.side
""",
    ),
    "normalised_trend": (
        "NormalisedTrendStrategy",
        "标准化价差累积趋势",
        "价差按25日样本标准差归一化后累积，再求16/64指数价差。",
        """
if i:
    s.vols.append(c-C[-2])
    z=s.vols[-25:]
    if i>=2:
        a=sum(z)/len(z)
        sd=(sum((x-a)**2 for x in z)/(len(z)-1))**.5
        if sd:
            s.flow+=z[-1]/sd*100
s.up+=(s.flow-s.up)*2/17
s.down+=(s.flow-s.down)*2/65
return (s.up-s.down)/293.779 if i>=64 else 0
""",
    ),
    "rsi": (
        "RSIMeanReversionStrategy",
        "短期强弱连续反向",
        "两日指数强弱值相对50反向定仓，偏离40对应一倍。",
        """
if not i:
    return 0
d=c-C[-2]
s.up=max(d,0) if i==1 else (s.up+max(d,0))/2
s.down=max(-d,0) if i==1 else (s.down+max(-d,0))/2
rs=s.up/(s.down+1e-9)
return (100/(1+rs)-50)/40
""",
    ),
    "macd": (
        "MACDStrategy",
        "百分比柱差风险归一",
        "12/26指数差除收盘价，减9期信号线，再除100期样本标准差。",
        """
if not i:
    s.up=s.down=c
s.up+=(c-s.up)*2/13
s.down+=(c-s.down)*2/27
pct=(s.up-s.down)/c
s.flow+=(pct-s.flow)/5
raw=pct-s.flow
s.vols.append(raw)
z=s.vols[-100:]
if i<26:
    return 0
a=sum(z)/len(z)
sd=(sum((x-a)**2 for x in z)/(len(z)-1))**.5
return raw/sd if sd else (2 if raw>0 else -2 if raw<0 else 0)
""",
    ),
    "skew": (
        "SkewStrategy",
        "负偏度平滑配置",
        "60日收益样本偏度取负，经15期指数平滑。",
        """
if i:
    s.vols.append(c/C[-2]-1)
if i<60:
    return 0
z=s.vols[-60:]
a=sum(z)/60
sd=(sum((x-a)**2 for x in z)/59)**.5
raw=-60/(59*58)*sum(((x-a)/sd)**3 for x in z) if sd else 0
s.flow=raw if i==60 else s.flow+(raw-s.flow)/8
return s.flow/.4095
""",
    ),
}


# Fixed 100,000 demo and three 768-bar fixtures from the round 28 audit.
NEGATIVE_EQUITY = {
    "ewmac": ("周期", "冲击"),
    "acceleration": ("周期",),
    "mean_reversion": ("演示", "周期"),
    "bollinger": ("演示", "趋势"),
    "breakout": ("周期",),
    "normalised_trend": ("周期",),
    "rsi": ("演示", "趋势", "周期"),
    "macd": ("演示",),
    "skew": ("周期",),
}


def risk_note(name):
    scenarios = NEGATIVE_EQUITY.get(name)
    warning = "仅供研究回放，不模拟借券或强制平仓（强平），实际仓位可能持续偏离目标。"
    if scenarios:
        warning += "初始资金10万时，" + "、".join(scenarios) + "合成行情曾出现负权益。"
    return warning + "回放结果不能当作可投资业绩。"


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
    for name, (class_name, title, note, step) in RULES.items():
        path = path_of("strategies." + name)
        raw = blob(path)
        files = {file: digest(blob(file)) for file in (*FILES, path)}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            risk_note(name)
            + note
            + " 原版默认按初始资金和信号乘积除以收盘价取最近整股，允许正负两倍敞口。原版收盘计价，默认无成本。标准回放次开成交、每边0.05%，可能拒单，不复现原收益。",
            framework,
        )
        logic = signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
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
        self.base=self.broker.getvalue()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(None,self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        target=round(self.base*max(-2,min(2,w))/c)
        self.order_target_size(target=target)
""",
        )
        yield (
            {
                "owner": owner,
                "revision": commit,
                "name": name,
                "path": path,
                "sha256": digest(raw),
                "class": class_name,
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
