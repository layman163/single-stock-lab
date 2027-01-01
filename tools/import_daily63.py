"""Pinned close targets and stateful buy/sell events, standardized integer replay."""

import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily62 as prior
from daily_signal_adapter import SignalSpec
from import_daily62 import BUILDERS, L, Q

PROJECTS = {
    k: (*BUILDERS[k].PROJECTS[k][:-1], name)
    for k, name in [(L, "LiangTargets"), (Q, "LudoonSignals")]
}
DISCLOSURES = {
    "Lmomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为298/11、508/198、399/71、440/66、405/35。两档演示最低权益约9113、93975，三组10万探针最低约47872。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Qsma_trend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为16/4、18/114、17/19、45/44、39/48。两档演示最低权益约9898、96317，三组10万探针最低约46103。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qdual_ma": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为14/8、15/27、13/14、28/23、20/33。两档演示最低权益约10000、100000，三组10万探针最低约33585。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qdonchian": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为14/2、15/128、7/91、20/27、14/24。两档演示最低权益约10000、96317，三组10万探针最低约49357。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qts_momentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为17/5、20/12、12/15、37/65、22/43。两档演示最低权益约8309、85626，三组10万探针最低约49706。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qrsi_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为15/3、16/83、15/2、18/195、12/172。两档演示最低权益约2814、38068，三组10万探针最低约20434。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qbollinger_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/3、15/85、17/3、39/145、12/231。两档演示最低权益约2548、31215，三组10万探针最低约15103。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qbollinger_breakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/15、15/231、12/177、50/83、17/169。两档演示最低权益约9722、99842，三组10万探针最低约65689。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qema_cross": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为23/16、17/221、7/187、54/29、35/51。两档演示最低权益约10000、99415，三组10万探针最低约18408。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qmacd": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为102/25、100/219、45/229、29/229、38/214。两档演示最低权益约5277、51246，三组10万探针最低约82921。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qtriple_ma": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为13/2、15/12、10/5、2/41、0/30。两档演示最低权益约9748、96506，三组10万探针最低约78919。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "Qkeltner_breakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为34/18、15/267、6/166、43/67、15/133。两档演示最低权益约9722、99842，三组10万探针最低约71174。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "Qsupertrend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为48/24、24/273、6/178、56/76、27/60。两档演示最低权益约8293、97286，三组10万探针最低约46764。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qadx_trend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为40/15、25/159、15/169、47/90、39/64。两档演示最低权益约9759、96461，三组10万探针最低约71120。部分场景拒单多于成交，结果受执行限制影响大。",
    "Qrsi2_dip": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为81/14、40/133、12/23、13/25、0/12。两档演示最低权益约3772、86745，三组10万探针最低约54591。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qstochastic_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为42/12、47/54、31/12、57/58、52/79。两档演示最低权益约3124、32411，三组10万探针最低约14391。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qcci_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为33/8、36/106、24/9、36/199、12/265。两档演示最低权益约2993、34899，三组10万探针最低约13034。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {}
SPECS = {}


def add(name, title, note, formula, kind="target", file="more"):
    owner = L if name == "momentum" else Q
    key = ("L" if owner == L else "Q") + name
    path = "src/strategies.py" if owner == L else "strategies/" + file + ".py"
    spec = SignalSpec(kind, formula)
    SPECS[key] = spec
    RULES[key] = (owner, path, title, note, spec.step())


add(
    "momentum",
    "五十日价格强度配置",
    "收盘与50日均线之比超过1时满仓，否则含预热期持有20%。",
    "weight=1 if i>=49 and c>np.mean(C[-50:]) else .2",
)
add(
    "sma_trend",
    "百日趋势",
    "收盘高于100日均线持有，否则空仓。",
    "weight=int(i>=99 and c>np.mean(C[-100:]))",
    file="library",
)
add(
    "dual_ma",
    "双均线方向",
    "20日均线高于100日均线时持有。",
    "weight=int(i>=99 and np.mean(C[-20:])>np.mean(C[-100:]))",
    file="library",
)
add(
    "donchian",
    "收盘越过前高低",
    "收盘越过前55根最高价入，跌破前20根最低价出，不含当日。",
    """buy=i>=55 and c>max(H[-56:-1])
sell=i>=20 and c<min(L[-21:-1])""",
    "events",
    "library",
)
add(
    "ts_momentum",
    "九十日正动量",
    "收盘高于90根前收盘持有。",
    "weight=int(i>=90 and c>C[-91])",
    file="library",
)
RSI = """if i:
    d=c-C[-2]
    s.up=max(0,d) if i==1 else (1-a)*s.up+a*max(0,d)
    s.down=max(0,-d) if i==1 else (1-a)*s.down+a*max(0,-d)
r=100-100/(1+s.up/s.down) if s.down else float('nan')
"""
add(
    "rsi_reversion",
    "强弱回归",
    "指数平滑14期强弱低于30入，高于50出，平均跌幅为零时输出零。",
    "a=1/14\n"
    + RSI
    + """if not s.down:return 0
buy=r<30
sell=r>50""",
    "events",
    "library",
)
BAND = """m=np.mean(C[-20:]) if i>=19 else float('nan')
d=2*np.std(C[-20:])
"""
add(
    "bollinger_reversion",
    "下轨回归中线",
    "20日总体标准差两倍下轨外买入，收复中线退出。",
    BAND + "buy=c<m-d\nsell=c>=m",
    "events",
    "library",
)
add(
    "bollinger_breakout",
    "上轨趋势",
    "收盘突破20日两倍总体标准差上轨买入，跌破中线退出。",
    BAND + "buy=c>m+d\nsell=c<m",
    "events",
)
EMA = """s.fast=c if not i else (1-2/13)*s.fast+2/13*c
s.slowema=c if not i else (1-2/27)*s.slowema+2/27*c
"""
add(
    "ema_cross",
    "双指数均线方向",
    "12日指数均线高于26日时持有。",
    EMA + "weight=int(s.fast>s.slowema)",
)
add(
    "macd",
    "指数差与信号线",
    "12和26日指数线差高于其9日指数均线时持有。",
    EMA
    + """line=s.fast-s.slowema
s.sig=.8*s.sig+.2*line if i else line
weight=int(line>s.sig)""",
)
add(
    "triple_ma",
    "三层趋势",
    "10、50及200日均线严格多头排列时持有。",
    "weight=int(i>=199 and np.mean(C[-10:])>np.mean(C[-50:])>np.mean(C[-200:]))",
)
TR = """s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
"""
add(
    "keltner_breakout",
    "真实波幅上沿",
    "收盘越过20日指数线加两倍20日简单真实波幅入，跌破指数线退。",
    TR
    + """s.prev=c if not i else (1-2/21)*s.prev+2/21*c
buy=i>=19 and c>s.prev+2*np.mean(s.vols[-20:])
sell=c<s.prev""",
    "events",
)
add(
    "supertrend",
    "递推波幅趋势",
    "10日真实波幅三倍，前收盘穿越才重置对应轨道，收盘突破递推轨道切换。",
    TR
    + """if i<9:return 0
m=(h+l)/2
d=3*np.mean(s.vols[-10:])
if i==9:
    s.hi,s.lo=m+d,m-d
    s.active=c>m
else:
    if m+d<s.hi or C[-2]>s.hi:s.hi=m+d
    if m-d>s.lo or C[-2]<s.lo:s.lo=m-d
    if s.active:
        if c<s.lo:s.active=False
    elif c>s.hi:s.active=True
weight=int(s.active)""",
)
add(
    "adx_trend",
    "方向强度趋势",
    "前28根空仓，14期平滑方向强度超过25且正方向占优时持有。",
    TR
    + """a=1/14
u=h-H[-2] if i else 0
d=L[-2]-l if i else 0
s.up=(1-a)*s.up+a*(u if u>d and u>0 else 0)
s.down=(1-a)*s.down+a*(d if d>u and d>0 else 0)
s.atr=s.vols[-1] if not i else (1-a)*s.atr+a*s.vols[-1]
if not s.atr or not s.up+s.down:return 0
p=100*s.up/s.atr
q=100*s.down/s.atr
dx=100*abs(p-q)/(p+q)
s.prev=dx if np.isnan(s.prev) else (1-a)*s.prev+a*dx
weight=int(i>=28 and s.prev>25 and p>q)""",
)
add(
    "rsi2_dip",
    "长趋势内短跌",
    "高于200日均线且两日强弱低于10时入，高于5日均线出。",
    "a=.5\n"
    + RSI
    + """buy=i>=199 and r<10 and c>np.mean(C[-200:])
sell=i>=4 and c>np.mean(C[-5:])""",
    "events",
)
add(
    "stochastic_reversion",
    "区间收盘反转",
    "14日收盘位置低于20入，高于50退，区间为零不触发。",
    """lo=min(L[-14:])
hi=max(H[-14:])
k=100*(c-lo)/(hi-lo) if i>=13 and hi>lo else float('nan')
buy=k<20
sell=k>50""",
    "events",
)
add(
    "cci_reversion",
    "典型价回归",
    "20日典型价相对平均绝对偏差指标低于负100入，高于零出。",
    """s.slow.append((h+l+c)/3)
if i<19:return 0
x=np.array(s.slow[-20:])
d=np.mean(np.abs(x-x.mean()))
cci=(x[-1]-x.mean())/(.015*d) if d else float('nan')
buy=cci<-100
sell=cci>0""",
    "events",
)


def records(owner, root):
    for r, row, logic in BUILDERS[owner].records(
        owner, root, projects=PROJECTS, rules=RULES, disclosures=DISCLOSURES
    ):
        row["sourceFunction"] = r["name"][1:] + ("_strategy" if owner == L else "")
        row["note"] += "按上游实际入口计数，可能与其他策略相似。"
        yield r, row, logic


def importer(owner):
    old = prior.importer(owner)
    return SimpleNamespace(
        REPO=old.REPO,
        COMMIT=old.COMMIT,
        collect=lambda root: {
            "entries": old.collect(root)["entries"] + [row for _, row, _ in records(owner, root)]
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
