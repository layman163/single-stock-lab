"""Reproduce MingCe signals and its cost-dependent share sizing before next-open replay."""

import argparse
import ast
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily37 as prior

OWNER = "ClayDong"
PROJECTS = {
    OWNER: (
        "MingCe",
        "72663b33c477655b760a6c71446e9dc5856c9fcc",
        "fa64cf2a20f542992e0729ee415f387298efd3fdc460d8b6ef7309f34287ea75",
        "ClayDong",
        "MIT",
        "MingCe",
    )
}
BASE = "engine/qlib_vnpy_platform/core/"
FILES = {OWNER: ("LICENSE", BASE + "backtest.py")}
COSTS = {
    OWNER: "独立复算原版收盘账户。初资同回放，空仓买入按现金30%向下取100股整手，卖出清仓。原滑点0.1%、佣金0.03%、卖税0.05%只影响原账户，不在平台重复扣。低资金不足一手可无成交。"
}
BOOK = {
    OWNER: """
    def order(s,initial,day,o,h,l,c,v):
        if not s.C:
            s.cash=initial
            s.shares=0
        s.event=s.step(day,o,h,l,c,v)
        if s.event==1 and not s.shares:
            price=c*(1+0.001)
            quantity=int((s.cash*0.3)/(price*100))*100
            cost=quantity*price
            debit=cost+cost*0.0003
            if quantity>0 and debit<=s.cash:
                s.cash-=debit
                s.shares=quantity
                return quantity
        elif s.event==-1 and s.shares:
            amount=c*(1-0.001)*s.shares
            s.cash+=amount-amount*0.0003-amount*0.0005
            quantity=s.shares
            s.shares=0
            return -quantity
        return 0
"""
}
DISCLOSURES = {
    "MMeanReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、33/0、26/0、38/0、44/0。两档演示最低权益约10000、94407，三组10万探针最低约56078。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MMAAlignment": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、12/0、9/0、25/0、17/0。两档演示最低权益约10000、97377，三组10万探针最低约61266。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MVolumeBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、6/0、14/0、2/0。两档演示最低权益约10000、100000，三组10万探针最低约80273。1万演示未成交，资金规模与整手限制可能阻止执行。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "MTrendFollowing": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、15/0、39/0、39/0。两档演示最低权益约10000、100000，三组10万探针最低约87141。1万演示未成交，资金规模与整手限制可能阻止执行。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "MThreeSoldiers": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、150/0、11/0、41/0、24/0。两档演示最低权益约10000、93504，三组10万探针最低约83913。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。",
    "MSupportResistance": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、12/0、9/0、37/0、23/0。两档演示最低权益约10000、97960，三组10万探针最低约67990。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MSectorRotation": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、64/0、23/0、43/0、57/0。两档演示最低权益约10000、97152，三组10万探针最低约91187。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。",
    "MProsperityInvestment": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、66/0、68/0、70/0。两档演示最低权益约10000、100000，三组10万探针最低约94206。1万演示未成交，资金规模与整手限制可能阻止执行。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "MBandOperation": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、39/0、22/0、40/0、38/0。两档演示最低权益约10000、75001，三组10万探针最低约64693。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MMACDMultiTimeframe": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、80/0、38/0、39/0、39/0。两档演示最低权益约10000、75424，三组10万探针最低约91856。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。",
    "MVolumeWeightedAveragePrice": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、54/0、23/0、39/0、65/0。两档演示最低权益约10000、98606，三组10万探针最低约93863。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。",
    "MKDJ": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、10/0、8/0、24/0、3/0。两档演示最低权益约10000、88084，三组10万探针最低约77194。1万演示未成交，资金规模与整手限制可能阻止执行。部分样本成交稀疏。",
}
RULES = {}


def rule(name, title, note, step):
    RULES["M" + name] = (OWNER, BASE + "strategies.py", title, note, step)


rule(
    "MeanReversion",
    "标准分两侧回归状态",
    "20日收盘标准分越±2切换内部方向，回到内侧±0.5撤销方向。原空头回补信号可开多，账户本身不做空。",
    """if i<20:return 0
a=C[-20:]
d=np.std(a,ddof=1)
z=(c-np.mean(a))/d if d else 0
if s.side<=0 and z< -2:
    s.side=1
    return 1
if s.side>=0 and z>2:
    s.side=-1
    return -1
if s.side==1 and z> -0.5 or s.side==-1 and z<0.5:
    prev=s.side
    s.side=0
    return -prev
return 0""",
)
rule(
    "MAAlignment",
    "三线首次严格排列",
    "5、20、60日均线从非多头进入严格多头排列买，首次进入严格空头排列卖，交错时保留持仓。",
    """if i<59:return 0
a,b,d=[np.mean(C[-n:]) for n in (5,20,60)]
p=s.side
s.side=1 if a>b>d else -1 if a<b<d else 0
return s.side if p!=s.side else 0""",
)
rule(
    "VolumeBreakout",
    "双向量门通道",
    "越前20日最高价且量比前20日均量大于1.5买。下破前低仍需量比大于1.5×0.8才卖。",
    """s.vols.append(v)
if i<21:return 0
x=v/(np.mean(s.vols[-21:-1]) or 1)
return 1 if c>max(H[-21:-1]) and x>1.5 else -1 if c<min(L[-21:-1]) and x>1.5*0.8 else 0""",
)
rule(
    "TrendFollowing",
    "方向线交叉日强度过滤",
    "14日互斥方向移动均值交叉且当日14日平均方向强度大于25才行动，错过交叉不追。",
    """a=h-H[-2] if i else 0
b=L[-2]-l if i else 0
s.vols.append(a if a>b and a>0 else 0)
s.slow.append(b if b>a and b>0 else 0)
if i==0:s.dx=[]
if i<13:return 0
x=sum(s.vols[-14:])
y=sum(s.slow[-14:])
s.dx.append(100*abs(x-y)/(x+y) if x+y else 0)
p=s.prev
s.prev=x-y
if i<28 or np.mean(s.dx[-14:])<=25:return 0
return 1 if x>y and p<=0 else -1 if x<y and p>=0 else 0""",
)
rule(
    "ThreeSoldiers",
    "连续实体与收盘阶梯",
    "三根阳线各实体涨幅大于0.5%且收盘严格递增买，三根阴线反向递减卖。从第四根开始。",
    """if i<3:return 0
r=[(C[j]-O[j])/O[j] for j in range(-3,0)]
return 1 if min(r)>0.005 and c>C[-2]>C[-3] else -1 if max(r)< -0.005 and c<C[-2]<C[-3] else 0""",
)
rule(
    "SupportResistance",
    "重复触及后破位",
    "前20日最高价附近2%内至少两次高点且收盘上破才买，低点同样要求多次触及并下破才卖。",
    """if i<20:return 0
a=H[-21:-1]
b=L[-21:-1]
x=max(a)
y=min(b)
if c>x and C[-2]<=x and sum(abs(t-x)/(x+1e-8)<0.02 for t in a)>=2:return 1
if c<y and C[-2]>=y and sum(abs(t-y)/(y+1e-8)<0.02 for t in b)>=2:return -1
return 0""",
)
rule(
    "SectorRotation",
    "动量相对扩展均值择时",
    "原单股缺估值列时取固定PE15、PB1.5，按20日动量与历史均值合成分上升越门槛买，相对入场分下降超0.2或上升超0.3卖。没有真实板块轮动或估值数据。",
    """if i<20:return 0
x=c/C[-21]-1
s.vols.append(x)
a=np.mean(s.vols)
p=s.prev
s.prev=((1-5/30)+(1-1/3))/2*0.3+min(1,max(0,((x-a)/(abs(a)+1e-8)+1)/2))*0.7
if i<60:return 0
if not s.active and s.prev>0.3 and s.prev>p:
    s.active=True
    s.flow=s.prev
    return 1
if s.active and (s.prev<s.flow-0.2 or s.prev>s.flow+0.3):
    s.active=False
    return -1
return 0""",
)
rule(
    "ProsperityInvestment",
    "价量增长加速与衰减",
    "30日涨幅与量比加权分上穿0.15且相对前20日放量超1.5倍买。跌破−0.05或当日及五日均分同步走弱卖，无财报。",
    """s.vols.append(v)
if i<30:return 0
a=np.mean(s.vols[-30:])
x=min(1,max(-1,(c/C[-31]-1)*0.7+(v/a-1)*0.3)) if a else float('nan')
s.slow.append(x)
if i<60:return 0
p=s.slow[-2]
b=np.mean(s.vols[-21:-1])
if not s.active and x>0.15 and p<=0.15 and (v/b>1.5 if b else v>0):
    s.active=True
    return 1
if s.active and (x< -0.05 or p>x and np.mean(s.slow[-5:])<np.mean(s.slow[-10:-5])):
    s.active=False
    return -1
return 0""",
)
rule(
    "BandOperation",
    "分位带与持仓期限",
    "收盘不高于20日三成分位买。最短持有5根后触七成分位卖，满10根涨超5%或满60根亦卖。",
    """if i<20:return 0
a,b=np.quantile(C[-20:],[0.3,0.7])
if not s.active and c<=a:
    s.active=True
    s.until=i
    s.prev=c
    return 1
age=i-s.until
if s.active and age>=5 and (c>=b or age>=60 or age>=10 and c>s.prev*1.05):
    s.active=False
    return -1
return 0""",
)
rule(
    "MACDMultiTimeframe",
    "两组指数差同步确认",
    "12/26/9柱翻正时需8/17/9柱为正，前者翻负清仓。两组都读日线，没有周线重采样。",
    """if not i:s.vols=[c,c,0,c,c,0]
hist=[]
for j,f,t in ((0,12,26),(3,8,17)):
    for k,n in ((j,f),(j+1,t)):
        s.vols[k]=s.vols[k]*(1-2/(n+1))+c*(2/(n+1))
    x=s.vols[j]-s.vols[j+1]
    s.vols[j+2]=0.8*s.vols[j+2]+0.2*x
    hist.append(x-s.vols[j+2])
p=s.prev
s.prev=hist[0]
if i<26:return 0
if not s.active and p<=0 and s.prev>0 and hist[1]>0:
    s.active=True
    return 1
if s.active and p>=0 and s.prev<0:
    s.active=False
    return -1
return 0""",
)
rule(
    "VolumeWeightedAveragePrice",
    "穿越日量权中枢顺势",
    "收盘上穿20日量权典型价买，下穿或低于中枢超0.5%退出，不是偏离波带逆向。日线代理，不用盘口。",
    """s.vols.append(v)
s.slow.append((h+l+c)/3*v)
if i<19:return 0
a=sum(s.vols[-20:])
p=s.prev
s.prev=sum(s.slow[-20:])/a if a else float('nan')
if not s.active and C[-2]<=p and c>s.prev:
    s.active=True
    return 1
if s.active and ((c-s.prev)/s.prev< -0.005 or C[-2]>=p and c<s.prev):
    s.active=False
    return -1
return 0""",
)
rule(
    "KDJ",
    "极端J值限定双线交叉",
    "九日随机值经两层递推，K上穿D且J小于20买，K下穿D且J大于80卖。",
    """if i<8:return 0
a=min(L[-9:])
b=max(H[-9:])
def smooth(x,pos):
    if x==x:
        s.vols[pos]=x if s.slow[pos]==0 else (s.vols[pos]*s.weights[pos]*(1-1/3)+x*(1/3))/(s.weights[pos]*(1-1/3)+1/3)
        s.slow[pos]+=1
        s.weights[pos]=1
    else:s.weights[pos]*=1-1/3
    return s.vols[pos] if s.slow[pos]>=3 else float('nan')
if i==8:
    s.vols=[0,0]
    s.slow=[0,0]
    s.weights=[1,1]
k=smooth((c-a)/(b-a)*100 if b>a else float('nan'),0)
d=smooth(k,1)
p=s.prev
s.prev=k-d
j=3*k-2*d
return 1 if p<=0 and k>d and j<20 else -1 if p>=0 and k<d and j>80 else 0""",
)


def records(owner, root):
    return prior.records(
        owner,
        root,
        projects=PROJECTS,
        files_by_owner=FILES,
        rules=RULES,
        disclosures=DISCLOSURES,
        costs=COSTS,
        books=BOOK,
    )


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {"entries": [row for _, row, _ in records(owner, root) if row]},
    )


EXCLUDED = {
    **dict.fromkeys(
        (
            "MACross",
            "RSI",
            "MACD",
            "Bollinger",
            "Momentum",
            "DualThrust",
            "Turtle",
            "ParabolicSAR",
            "MoneyFlowIndex",
        ),
        "common family, distinctness not established",
    ),
    "VolatilityBreakout": "expanded Bollinger threshold",
    "OBV": "requires price and signed volume moving in opposite directions",
    "SentimentNews": "external sentiment",
    "SentimentContrarian": "external sentiment",
    "ValueInvestment": "missing fundamentals",
    "DragonHead": "limit-up market assumptions",
    "Gap": "no fills on any probe",
    "SentimentCycle": "only one probe fill",
}


def collect(roots):
    items = [x for owner in PROJECTS for x in records(owner, roots[owner])]
    rows = [row for _, row, _ in items if row]
    if {r["name"] for r, row, _ in items if row} != set(RULES) or len(rows) != len(RULES):
        raise ValueError("Missing or duplicate rule")
    recs = [x[0] for x in items]
    raw = prior.read(roots[OWNER], PROJECTS[OWNER][1], BASE + "strategies.py")
    classes = {
        n.name.removesuffix("Strategy"): n
        for n in ast.parse(raw).body
        if isinstance(n, ast.ClassDef)
        and any(isinstance(b, ast.Name) and b.id == "BaseStrategy" for b in n.bases)
    }
    accepted = {k[1:] for k in RULES}
    if accepted & EXCLUDED.keys() or classes.keys() != accepted | EXCLUDED.keys():
        raise ValueError("Unclassified or repeated source class")
    for k, reason in EXCLUDED.items():
        recs.append({**recs[0], "name": "M" + k, "reason": reason, "id": None})
    for rec in recs:
        cls = classes[rec["name"][1:]]
        rec["lines"] = [cls.lineno, cls.end_lineno]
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
