"""Pinned QuantSim weights and StocksX scorer directions."""

import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily39 as prior
import import_daily41 as previous
from import_daily39 import X

Q = "HarleyHu01"
PROJECTS = {
    Q: (
        "QuantSim",
        "392bf4cd5f989095053366f5a6677041333f3494",
        "3f1ecec24070f6c3239065183b6bdb321753a7acec97b4646021a2d4f5ba7c1d",
        "HarleyHu01",
        "MIT",
        "QuantSim",
    ),
    X: (*prior.PROJECTS[X][:-1], "StocksXSignal"),
}
FILES = {
    X: prior.FILES[X],
    Q: (
        "LICENSE",
        "quant/strategies/base.py",
        "quant/strategies/registry.py",
        "quant/core/indicators.py",
        "quant/core/models.py",
    ),
}
COSTS = {
    X: prior.COSTS[X],
    Q: "复现独立 generate_signals 目标权重，不接原组合、账户风控和撮合。原交易设置默认佣金0.025%最低5元、卖税0.05%、过户费0.001%、滑点1bp，均不参与信号。",
}
DISCLOSURES = {
    "QGridStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为245/0、250/3、137/0、160/0、89/9。两档演示最低权益约9076、91015，三组10万探针最低约38283。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "QMomentumStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为120/33、52/329、63/124、81/62、63/99。两档演示最低权益约8617、96317，三组10万探针最低约29861。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "QTurtleStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为537/3、568/32、685/0、592/0、562/0。两档演示最低权益约9209、91679，三组10万探针最低约73312。换手频繁，成本敏感。",
    "XKAMA": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为195/40、138/69、70/27、68/31、95/46。两档演示最低权益约10000、100000，三组10万探针最低约93378。",
    "XT3Average": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为24/5、20/7、14/4、62/20、33/15。两档演示最低权益约10000、100000，三组10万探针最低约95597。",
    "XTurtleTrading": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为229/58、165/138、200/71、235/76、154/35。两档演示最低权益约9974、100000，三组10万探针最低约75795。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XDualThrust": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为92/22、40/68、52/33、18/33、50/40。两档演示最低权益约10000、100000，三组10万探针最低约95340。部分场景拒单多于成交，结果受执行限制影响大。",
    "XSupertrend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、0/0、0/0、20/8。两档演示最低权益约10000、100000，三组10万探针最低约99838。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "XVWAPReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为140/2、123/23、157/33、80/36、94/78。两档演示最低权益约4973、54376，三组10万探针最低约46622。部分场景拒单频繁，现金约束显著影响回放。有场景权益不足初始资金七成，回撤风险高。",
    "XElderRay": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为184/50、36/163、58/69、32/101、116/110。两档演示最低权益约10000、100000，三组10万探针最低约56326。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "XNR7": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为52/24、6/48、18/16、2/33、6/27。两档演示最低权益约10000、100000，三组10万探针最低约94381。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "XWaveletAnalysis": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、46/7、53/23、67/18。两档演示最低权益约10000、100000，三组10万探针最低约97026。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "XStatisticalArbitrage": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为36/1、24/9、47/12、33/9、22/7。两档演示最低权益约6696、77133，三组10万探针最低约76973。有场景权益不足初始资金七成，回撤风险高。",
    "XTailRiskHedge": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为141/35、74/141、57/38、66/48、24/36。两档演示最低权益约10000、94075，三组10万探针最低约78302。部分场景拒单多于成交，结果受执行限制影响大。",
    "XWedgePattern": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为33/3、32/11、0/0、0/0、9/0。两档演示最低权益约10000、100000，三组10万探针最低约100000。部分样本成交稀疏。",
    "XSniperStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、16/7、20/8、8/3。两档演示最低权益约10000、100000，三组10万探针最低约93938。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
}
RULES = {}


def quant(name, path, title, note, step):
    RULES["Q" + name + "Strategy"] = (
        Q,
        "alpha/factors/strategies/" + path + ".py",
        title,
        note,
        step,
    )


quant(
    "Grid",
    "grid",
    "首日锚定连续仓位",
    "首收盘锚定50%，相对跌涨每2%增减10个百分点，连续裁至0–100%，无挂单。起点敏感。",
    """return min(1.,max(0.,0.5+(C[0]-c)/C[0]/0.02*0.1))""",
)
quant(
    "Momentum",
    "momentum",
    "正动量定时退出",
    "60日动量为正全仓，转负或满10根清仓，到期当日不重入。",
    """if i<60:return 0
if s.until:
    s.until-=1
    if c<C[-61]:s.until=0
elif c>C[-61]:s.until=10
return int(s.until>0)""",
)
quant(
    "Turtle",
    "turtle",
    "收盘通道与动态风险单位",
    "前20日收盘通道突破，入场锁定14日ATR，收盘反向2ATR或破10日反向通道退出，无盘中保护单。顺向每半ATR重算单位，最多4份，日权重按当日波动调整。",
    """a=1/14
s.atr=h-l if not i else (1-a)*s.atr+a*max(h-l,abs(h-C[-2]),abs(l-C[-2]))
if i<20:return 0
n=s.atr/c
if not s.side:
    s.side=1 if c>max(C[-21:-1]) else -1 if c<min(C[-21:-1]) else 0
    s.prev=c
    s.flow=n*c
else:
    d=1 if s.side>0 else -1
    if (d>0 and (c<=s.prev-2*s.flow or c<min(C[-11:-1]))) or (d<0 and (c>=s.prev+2*s.flow or c>max(C[-11:-1]))):
        s.side=0
    elif s.flow>0 and (c-s.prev)*d>0:
        s.side=d*min(4,1+int((c-s.prev)*d/(0.5*s.flow)))
return min(1.,max(-1.,s.side*(0.01/(2*n)))) if n else 0.""",
)


def stock(name, path, title, note, step):
    RULES["X" + name] = (X, "src/strategies/" + path + ".py", title, note, step)


T = "trend/trend_complete"
A = "trend/advanced_trend_strategies"
stock(
    "KAMA",
    A,
    "效率自适应均线穿越",
    "10日净变化与路径长度之比决定平滑系数，收盘严格穿越才发单日信号。",
    """if i<9:return 0
if i==9:
    s.flow=c
    return 0
distance=sum(abs(C[j]-C[j-1]) for j in range(-10,0))
ratio=abs(c-C[-11])/distance if distance else 0
last=s.flow
s.flow+= (ratio*(2/3-2/31)+2/31)**2*(c-last)
return 1 if c>s.flow and C[-2]<last else -1 if c<s.flow and C[-2]>last else 0""",
)
stock(
    "T3Average",
    A,
    "六级平滑价格穿越",
    "原简化实现仅用六次14日EMA，严格穿越时触发，不用T3系数组合。",
    """if not i:
    s.vols=[c]*6
    return 0
p=s.vols[-1]
x=c
for j in range(6):
    x=s.vols[j]=(1-2/15)*s.vols[j]+2/15*x
return 1 if c>x and C[-2]<p else -1 if c<x and C[-2]>p else 0""",
)
stock(
    "TurtleTrading",
    A,
    "高低非对称单日突破",
    "收盘高于前20日最高价做多，低于前10日最低价做空，否则清仓。原评分未用ATR调仓。",
    """return 1 if i>=20 and c>max(H[-21:-1]) else -1 if i>=10 and c<min(L[-11:-1]) else 0""",
)
stock(
    "DualThrust",
    T,
    "开盘与滚动收盘极值差",
    "取前四日最高收盘到含当日四日高低点的较大距离，收盘越过开盘上下0.7倍距离才触发。",
    """if i<4:return 0
x=max(C[-5:-1])
r=0.7*max(max(H[-4:])-x,x-min(L[-4:]))
return 1 if c>o+r else -1 if c<o-r else 0""",
)
stock(
    "Supertrend",
    T,
    "递推中点波幅翻转",
    "以昨日所选轨判今日方向，中点上下三倍指数平滑真波幅选新轨，仅翻转日触发。",
    """s.atr=h-l if not i else (1-2/11)*s.atr+2/11*max(h-l,abs(h-C[-2]),abs(l-C[-2]))
p=s.side
s.side=1 if not i or c>s.prev else -1
s.prev=(h+l)/2-3*s.atr*s.side
return s.side if i and p!=s.side else 0""",
)
stock(
    "VWAPReversion",
    T,
    "量加权中枢偏离回归",
    "20日典型价量加权均值上下两倍未加权典型价样本标准差，收盘越界逆向。仅日线代理。",
    """s.vols.append(v)
s.slow.append((h+l+c)/3)
if i<19 or not sum(s.vols[-20:]):return 0
x=s.slow[-20:]
m=np.average(x,weights=s.vols[-20:])
d=2*np.std(x,ddof=1)
return 1 if c<m-d else -1 if c>m+d else 0""",
)
stock(
    "ElderRay",
    "oscillator/complete_oscillators",
    "日内区间跨指数均线",
    "低价低于且高价高于13日EMA时多。原空头条件要求高价低于低价，正常行情无法触发。",
    """s.prev=c if not i else (1-1/7)*s.prev+c*(1/7)
return 1 if h>s.prev and l<s.prev else -1 if h<s.prev and l>s.prev else 0""",
)
stock(
    "NR7",
    "breakout/breakout_strategies_complete",
    "昨日最窄后上破",
    "昨日振幅为七日最低且今日收盘破昨高才做多，否则空仓。",
    """s.vols.append(h-l)
return int(i>=7 and s.vols[-2]==min(s.vols[-8:-1]) and c>H[-2])""",
)
stock(
    "WaveletAnalysis",
    "statistical/stat_complete",
    "三尺度斜率均值",
    "10、20、40日均线日增量各除以当期均线，三者均值超过正负1%顺向。无小波变换。",
    """if i<40:return 0
x=sum((c-C[-n-1])/sum(C[-n:]) for n in (10,20,40))/3
return 1 if x>0.01 else -1 if x< -0.01 else 0""",
)
stock(
    "StatisticalArbitrage",
    "execution/execution_complete",
    "日收益残差逆向",
    "日收益减60日均值，除残差自身60日样本标准差，越两倍逆向。单股无配对套利。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<60:return 0
s.slow.append(s.vols[-1]-np.mean(s.vols[-60:]))
if i<119:return 0
z=s.slow[-1]/(np.std(s.slow[-60:],ddof=1)+1e-10)
return 1 if z< -2 else -1 if z>2 else 0""",
)
stock(
    "TailRiskHedge",
    "risk_management/risk_strategies",
    "年波动中段与尾部",
    "252日收益波动在近252个波动值的百分位居中30%至70%做多，超95%做空。无期权对冲。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<252:return 0
s.slow.append(np.std(s.vols[-252:],ddof=1))
if i<503:return 0
a=s.slow[-252:]
p=(sum(x<a[-1] for x in a)+(1+a.count(a[-1]))/2)/252
return 1 if 0.3<p<0.7 else -1 if p>0.95 else 0""",
)
stock(
    "WedgePattern",
    "pattern/pattern_strategies",
    "滞后收窄后的突破",
    "30日前结束的30日高低幅度不足10%，收盘突破此前30日高低才顺向。",
    """if i<59 or (max(H[-60:-30])-min(L[-60:-30]))/min(L[-60:-30])>=0.1:return 0
return 1 if c>max(H[-31:-1]) else -1 if c<min(L[-31:-1]) else 0""",
)
stock(
    "SniperStrategy",
    "execution/execution_final",
    "极端放量与五日动量",
    "20日量偏离超过三倍样本标准差且五日涨跌超过2%顺向。仅日线量价。",
    """s.vols.append(v)
if i<19:return 0
a=s.vols[-20:]
if v-np.mean(a)<=3*np.std(a,ddof=1):return 0
r=c/C[-6]-1
return 1 if r>0.02 else -1 if r< -0.02 else 0""",
)


def records(owner, root):
    return prior.records(
        owner,
        root,
        projects=PROJECTS,
        rules=RULES,
        disclosures=DISCLOSURES,
        files_by_owner=FILES,
        costs=COSTS,
    )


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {
            "entries": (previous.importer(owner).collect(root)["entries"] if owner == X else [])
            + [row for _, row, _ in records(owner, root)]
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
