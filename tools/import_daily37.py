"""Build reviewed daily direction position ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

R, H = "RohithDevarshetty", "harshith8gowda"
PROJECTS = {
    R: (
        "devtools",
        "d5aea9cd74c3b777dbda83efce51a42655eceb41",
        "3cbb377c370d6e5734bd4bad7493a01d19e58715485944a539688efbc40ef6c7",
        "Rohith",
        "MIT",
        "Rohith",
    ),
    H: (
        "algorithmic-trading-system",
        "c90a419dedc7f0a159709b5398e4568e8f6e663e",
        "0f55e6c4ee8e790c584aa9f60e71c32e1bd2af4552eafa92c516a998f7e8a600",
        "Harshith Gowda",
        "MIT",
        "Gowda",
    ),
}
FILES = {
    R: ("LICENSE", "backtesting_engine.py"),
    H: (
        "LICENSE",
        "src/backtesting/backtesting_engine.py",
        "src/indicators/__init__.py",
        "src/indicators/TechnicalIndicators.py",
        "src/strategies/base_strategy.py",
    ),
}
RISK = "标准化研究回放。平台按原版逐日委托股数次开执行，单边0.05%，不另模拟滑点。原成本及收益不可直接比较。跳空或低资金可拒单，不追补，仅卖实际可用股数，持仓可能持续偏离原版，不代表可投资业绩。"
COSTS = {
    R: "源账本按同一初资、收盘成交、单边3基点独立计算股数与退出条件，含止盈止损的规则仅比较日收盘，不挂盘中保护单。源强弱指标无下跌时取零。",
    H: "独立保留源收盘账本算股。按剩余现金10%取整，可加仓，滑点5基点、佣金10基点，卖出受持仓限制但原佣金仍按请求股数扣。",
}
DISCLOSURES = {
    "RMomentumExplosion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/0、12/0、11/0、39/0、27/0。两档演示最低权益约10000、100000，三组10万探针最低约87875。",
    "RMeanReversionMadness": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、8/0、2/0、14/0。两档演示最低权益约10000、100000，三组10万探针最低约86792。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "RVolatilityBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为18/0、18/0、9/0、37/0、25/0。两档演示最低权益约9928、99246，三组10万探针最低约89643。部分样本成交稀疏。",
    "RSuperTrendFollower": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为36/0、36/0、15/0、26/0、30/0。两档演示最低权益约9829、98202，三组10万探针最低约96548。",
    "RTripleMomentumRocket": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为56/0、56/0、25/0、39/0、33/0。两档演示最低权益约9209、92005，三组10万探针最低约97273。",
    "RReversalHunter": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、6/0、18/0、6/0。两档演示最低权益约10000、100000，三组10万探针最低约91389。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "RVolumeExplosion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、2/0、6/0、0/0。两档演示最低权益约10000、100000，三组10万探针最低约100000。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "RMovingAverageRainbow": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为40/0、40/0、20/0、16/0、8/0。两档演示最低权益约10000、100000，三组10万探针最低约98210。部分样本成交稀疏。",
    "RTrendSurfingExtreme": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为46/0、46/0、39/0、34/0、49/0。两档演示最低权益约9962、99614，三组10万探针最低约95299。",
    "RSwingScalper": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为62/0、62/0、38/0、8/0、46/0。两档演示最低权益约10000、100000，三组10万探针最低约99090。部分样本成交稀疏。",
    "hBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、1/0、6/0、0/0。两档演示最低权益约10000、100000，三组10万探针最低约93118。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "hMeanReversionBollinger": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为34/0、34/0、77/0、126/0、57/0。两档演示最低权益约9772、97639，三组10万探针最低约51471。有场景权益不足初始资金七成，回撤风险高。",
    "hTrendFollowing": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为5/0、6/0、2/0、10/0、11/0。两档演示最低权益约9894、98922，三组10万探针最低约96096。部分样本成交稀疏。",
    "hMomentumReversal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、1/0、0/0、4/0。两档演示最低权益约10000、100000，三组10万探针最低约96395。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "hVolumeWeighted": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、77/0、89/0、84/0。两档演示最低权益约10000、100000，三组10万探针最低约60553。10万演示无成交，仅探针有成交。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "hMACDMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为92/0、92/0、43/0、37/0、43/0。两档演示最低权益约9311、92598，三组10万探针最低约93209。",
    "hRSIMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、0/0、0/0、11/0。两档演示最低权益约10000、100000，三组10万探针最低约99503。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "hBollingerBandsMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/0、21/0、13/0、8/0、44/0。两档演示最低权益约8845、88076，三组10万探针最低约79126。部分样本成交稀疏。",
    "hStochasticMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为92/0、92/0、131/0、139/0、118/0。两档演示最低权益约8955、89279，三组10万探针最低约50328。有场景权益不足初始资金七成，回撤风险高。",
    "hWilliamsRMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为79/0、79/0、56/0、58/0、91/0。两档演示最低权益约9045、90196，三组10万探针最低约65908。有场景权益不足初始资金七成，回撤风险高。",
}
BOOK = {
    R: """
    def order(s,initial,day,o,h,l,c,v):
        if not s.valid:
            s.cash=initial
            s.qty=0
            s.entryprice=0
            s.valid=1
        s.action=s.step(day,o,h,l,c,v)
        if s.action==1:
            n=int(s.cash*s.weight/c)
            if not n: return 0
            s.entryprice=c
            s.qty=n
            s.cash-=n*c+n*c*0.0003
            return n
        if s.action==-1:
            n=s.qty
            s.cash+=n*c-n*c*0.0003
            s.qty=0
            return -n
        return 0
""",
    H: """
    def order(s,initial,day,o,h,l,c,v):
        if not s.valid:
            s.cash=initial
            s.qty=0
            s.valid=1
        s.action=s.step(day,o,h,l,c,v)
        n=int(s.cash*0.1/c)
        if not n or not s.action: return 0
        price=c*(1+0.0005*s.action)
        fee=n*price*0.001
        if s.action>0 and s.cash>=n*price+fee:
            s.cash-=n*price+fee
            s.qty+=n
            return n
        if s.action<0 and s.qty>0:
            q=min(s.qty,n)
            s.cash+=q*price-fee
            s.qty-=q
            return -q
        return 0
""",
}
RULES = {}


def rule(owner, name, title, body, momentum=False):
    path = "src/strategies/" + ("momentum" if momentum else "advanced") + "_strategies.py"
    RULES[owner[0] + name] = (owner, path, title, title + "。", "s.vols.append(v)\n" + body)


RSI = """
d=np.diff(C[-15:])
a=sum(d[d>0])
b=-sum(d[d<0])
r=100*a/(a+b) if a+b else float('nan')
"""
BB = """
m=np.mean(C[-20:])
w=2*np.std(C[-20:],ddof=1)
"""
K = """
hi,lo=max(H[-14:]),min(L[-14:])
k=100*(c-lo)/(hi-lo) if hi>lo else float('nan')
"""
EMA = """
def adjusted(x,n):
    a=1-2/(n+1)
    return np.average(x,weights=a**np.arange(len(x)-1,-1,-1))
fast,slow=adjusted(C,12),adjusted(C,26)
"""
rule(
    H,
    "Breakout",
    "两倍前期均量且越过前20日极值2%分批交易",
    """
if i<24 or v<=2*np.mean(s.vols[-21:-1]): return 0
return 1 if h>1.02*max(H[-21:-1]) else -1 if l<0.98*min(L[-21:-1]) else 0""",
)
rule(
    H,
    "MeanReversionBollinger",
    "贴近外轨且强弱与资金流同处极值分批反转",
    "if i<29: return 0\n"
    + BB
    + RSI
    + """
p=(np.array(H[-15:])+L[-15:]+C[-15:])/3
d=np.diff(p)
f=p[1:]*s.vols[-14:]
pos,neg=sum(f[d>0]),sum(f[d<0])
if pos+neg==0: return 0
z=100*pos/(pos+neg)
return 1 if c<=(m-w)*1.01 and r<35 and z<30 else -1 if c>=(m+w)*0.99 and r>65 and z>70 else 0""",
)
rule(
    H,
    "TrendFollowing",
    "10与30日交叉配50日排列，短中收敛时减仓",
    """
if i<59: return 0
a,b,d=np.mean(C[-10:]),np.mean(C[-30:]),np.mean(C[-50:])
x=np.mean(C[-11:-1])-np.mean(C[-31:-1])
if c>a>b>d and x<=0: return 1
if c<a<b<d and x>=0: return -1
return -1 if s.qty and abs(a-b)/b<0.005 else 0""",
)
rule(
    H,
    "MomentumReversal",
    "强弱和随机值同步回穿并由十日动量确认",
    RSI
    + K
    + """
a,b=s.prev,s.top
s.prev,s.top=r,k
if i<24: return 0
return 1 if a<=25<r and b<=20<k and c>C[-11] else -1 if a>=75>r and b>=80>k and c<C[-11] else 0""",
)
rule(
    H,
    "VolumeWeighted",
    "放量且偏离20日成交量加权典型价1.5%逆向交易",
    """
if i<24 or v<=1.5*np.mean(s.vols[-10:]): return 0
p=(np.array(H[-20:])+L[-20:]+C[-20:])/3
z=np.average(p,weights=s.vols[-20:])
return 1 if c<0.985*z else -1 if c>1.015*z else 0""",
)
rule(
    H,
    "MACDMomentum",
    "50根后按调整权重的双指数差交叉分批交易",
    EMA
    + """
s.slow.append(fast-slow)
x=s.slow[-1]-adjusted(s.slow,9)
y=s.prev
s.prev=x
if i<49: return 0
return 1 if x>0>=y else -1 if x<0<=y else 0""",
    True,
)
rule(
    H,
    "RSIMomentum",
    "强弱单日从30以下越过50买，跌回70以下卖",
    RSI
    + """
p=s.prev
s.prev=r
if i<29: return 0
return 1 if p<=30 and r>50 else -1 if p>=70 and r<70 else 0""",
    True,
)
rule(
    H,
    "BollingerBandsMomentum",
    "下轨且强弱高于30分批买，上轨且强弱高于70卖",
    "if i<29: return 0\n"
    + BB
    + RSI
    + """
return 1 if c<=m-w and r>30 else -1 if c>=m+w and r>70 else 0""",
    True,
)
rule(
    H,
    "StochasticMomentum",
    "随机快慢线交叉且快线仍处极端区间分批交易",
    K
    + """
s.slow.append(k)
a,b=s.prev,s.top
d=np.mean(s.slow[-3:])
s.prev,s.top=k,d
if i<19: return 0
return 1 if a<=b and k>d and k<30 else -1 if a>=b and k<d and k>70 else 0""",
    True,
)
rule(
    H,
    "WilliamsRMomentum",
    "威廉值回穿负80或负20分批交易",
    K
    + """
p=s.prev
s.prev=k
if i<19: return 0
return 1 if p<=20<k else -1 if p>=80>k else 0""",
    True,
)


def roh(name, weight, title, n, body):
    step = (
        f"""s.vols.append(v)
s.weight={weight}
if i<{n}: return 0
"""
        + body
        + """
return -1 if s.qty and sell else 1 if not s.qty and buy else 0"""
    )
    RULES["R" + name] = (
        R,
        "trading_strategies.py",
        title,
        f"源现金{weight * 100:.0f}%。{title}。",
        step,
    )


# Rohith deliberately returns zero when there is no downside.
STRENGTH = RSI + "if not b: r=0\n"
PAIR = """
if not i:
    s.fast=s.slowema=c
else:
    s.fast+=2/(fast+1)*(c-s.fast)
    s.slowema+=2/(slow+1)*(c-s.slowema)
"""
DIFF = (
    "fast,slow=12,26\n"
    + PAIR
    + """
x=s.fast-s.slowema
s.flow+=0.2*(x-s.flow)
"""
)
roh(
    "MomentumExplosion",
    0.15,
    "10与50日指数线向上且强弱破60买，反转或弱于40卖",
    0,
    "fast,slow=10,50\n"
    + PAIR
    + "if i<50: return 0\n"
    + STRENGTH
    + """
buy=s.fast>s.slowema and r>60
sell=s.fast<s.slowema or r<40""",
)
roh(
    "MeanReversionMadness",
    0.12,
    "跌至2.5倍下轨且强弱低于25买，上轨或强于75卖",
    20,
    STRENGTH
    + BB
    + """
buy=c<=m-1.25*w and r<25
sell=c>=m+1.25*w or r>75""",
)
roh(
    "VolatilityBreakout",
    0.10,
    "收盘突破前20日高买，跌破前低或原入价减两倍当日真幅均值卖",
    20,
    """
a=np.mean([max(H[j]-L[j],abs(H[j]-C[j-1]),abs(L[j]-C[j-1])) for j in range(-14,0)])
buy=c>max(H[-21:-1])
sell=c<min(L[-21:-1]) or c<s.entryprice-2*a""",
)
roh(
    "SuperTrendFollower",
    0.20,
    "均线多头、强弱居中且指数差强于信号线买，任一转弱卖",
    0,
    DIFF
    + "if i<50: return 0\n"
    + STRENGTH
    + """
m,n=np.mean(C[-20:]),np.mean(C[-50:])
buy=c>m>n and 50<r<70 and x>s.flow
sell=m<n or c<m or r<40 or x<s.flow""",
)
roh(
    "TripleMomentumRocket",
    0.18,
    "强弱60至80、十日涨超5%且指数差走强买，任一转弱卖",
    0,
    DIFF
    + "if i<26: return 0\n"
    + STRENGTH
    + """
roc=(c-C[-11])/C[-11]*100
buy=60<r<80 and roc>5 and x>s.flow
sell=r<45 or roc< -3 or x<s.flow""",
)
roh(
    "ReversalHunter",
    0.14,
    "极端超卖叠加锤形或看涨吞没买，盈利超10%或强于70卖",
    20,
    STRENGTH
    + """
body=abs(c-o)
hammer=min(c,o)-l>2*body and h-max(c,o)<body
engulf=C[-2]<O[-2] and c>o and c>O[-2] and o<C[-2]
buy=r<20 and (hammer or engulf)
sell=r>70 or (s.qty and (c-s.entryprice)/s.entryprice*100>10)""",
)
roh(
    "VolumeExplosion",
    0.16,
    "前20日均量2.5倍且阳线超2%买，缩量或收盘亏超3%卖",
    21,
    """
a=np.mean(s.vols[-21:-1])
if not a: return 0
buy=v/a>2.5 and (c-o)/o>0.02
sell=v/a<0.7 or c<s.entryprice*0.97""",
)
roh(
    "MovingAverageRainbow",
    0.20,
    "五线严格多头且站上快线买，排列破坏或跌破快线卖",
    100,
    """
z=[np.mean(C[-n:]) for n in (5,10,20,50,100)]
aligned=all(z[j]>z[j+1] for j in range(4))
buy=aligned and c>z[0]
sell=not aligned or c<z[0]""",
)
roh(
    "TrendSurfingExtreme",
    0.17,
    "均线顺势且强弱55至75买，收盘低于持仓最高价97%卖",
    50,
    STRENGTH
    + """
s.top=max(s.top,h) if s.qty else h
buy=c>np.mean(C[-20:])>np.mean(C[-50:]) and 55<r<75
sell=c<s.top*0.97""",
)
roh(
    "SwingScalper",
    0.11,
    "快线在上且强弱居中、涨幅超1%买，收盘达盈亏阈值或线序逆转卖",
    0,
    "fast,slow=5,10\n"
    + PAIR
    + "if i<10: return 0\n"
    + STRENGTH.replace("-15:", "-8:")
    + """
buy=s.fast>s.slowema and 50<r<70 and (c-C[-2])/C[-2]>0.01
profit=(c-s.entryprice)/s.entryprice*100 if s.qty else 0
sell=profit>=3 or profit<=-1.5 or s.fast<s.slowema""",
)


def records(
    owner,
    root,
    *,
    projects=PROJECTS,
    files_by_owner=FILES,
    rules=RULES,
    disclosures=DISCLOSURES,
    costs=COSTS,
    books=BOOK,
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
            if isinstance(n, ast.ClassDef) and n.name == name[1:] + "Strategy"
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
        logic = "import numpy as np\n" + signal(name, step) + books[owner]
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        strategy = f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()
        self.initial=self.broker.getcash()

    def next(self):
        c=self.data.close[0]
        q=self.rule.order(self.initial,self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        if q>0: self.buy(size=q)
        if q<0 and self.position: self.sell(size=min(-q,self.position.size))
"""
        row.update(
            author=author,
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
