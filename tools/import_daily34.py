"""Remaining audited single-series daily research directions from Wenhao Xiao."""

import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily32 as base
import import_daily33 as prior
from import_daily32 import OWNER, rule
from import_daily33 import RET, SIGN

PROJECTS = {OWNER: (*base.PROJECTS[OWNER][:-1], "XiaoDaily")}
DISCLOSURES = {
    "BetaFactor": "两档演示各成交68笔，合成趋势、周期、冲击分别成交94、7、79笔。样本稀疏。这五组回放均无拒单或非正权益。",
    "DividendYield": "两档演示各成交23笔，合成趋势、周期、冲击分别成交16、38、23笔。这五组回放均无拒单或非正权益。",
    "CointegrationBasket": "两档演示各成交88笔，合成趋势、周期、冲击分别成交50、16、40笔。这五组回放均无拒单或非正权益。",
    "MeanReversionPortfolio": "两档演示各成交97笔，合成趋势、周期、冲击分别成交156、96、106笔。这五组回放均无拒单或非正权益。",
    "CrossSectionalMomentum": "两档演示各成交45笔，合成趋势、周期、冲击分别成交29、49、30笔。这五组回放均无拒单或非正权益。",
    "EarningsMomentum": "两档演示均无成交，合成趋势、周期、冲击分别成交88、88、89笔。样本稀疏。这五组回放均无拒单或非正权益。",
    "IdiosyncraticMomentum": "两档演示各成交58笔，合成趋势、周期、冲击分别成交33、31、32笔。这五组回放均无拒单或非正权益。",
    "RelativeStrength": "两档演示各成交35笔，合成趋势、周期、冲击分别成交35、37、37笔。这五组回放均无拒单或非正权益。",
    "CopulaArb": "两档演示各成交106笔，合成趋势、周期、冲击分别成交109、62、69笔。这五组回放均无拒单或非正权益。",
    "DispersionTrading": "两档演示均无成交，合成趋势、周期、冲击分别成交16、4、61笔。样本稀疏。这五组回放均无拒单或非正权益。",
    "FactorNeutralArb": "两档演示各成交105笔，合成趋势、周期、冲击分别成交47、27、64笔。这五组回放均无拒单或非正权益。",
    "LeadLag": "两档演示各成交152笔，合成趋势、周期、冲击分别成交360、275、367笔。换手频繁，成本敏感。这五组回放均无拒单或非正权益。",
    "MeanFieldArb": "两档演示均无成交，合成趋势、周期、冲击分别成交68、83、66笔。样本稀疏。这五组回放均无拒单或非正权益。",
    "RelativeValue": "两档演示各成交110笔，合成趋势、周期、冲击分别成交64、34、60笔。这五组回放均无拒单或非正权益。",
    "GARCHVol": "两档演示均无成交，合成趋势、周期、冲击分别成交32、16、78笔。样本稀疏。这五组回放均无拒单或非正权益。",
    "AccumulationDistribution": "两档演示各成交100笔，合成趋势、周期、冲击分别成交48、53、71笔。这五组回放均无拒单或非正权益。",
    "StochasticOscillator": "两档演示各成交176笔，合成趋势、周期、冲击分别成交237、258、190笔。换手频繁，成本敏感。这五组回放均无拒单或非正权益。",
    "Ichimoku": "两档演示各成交57笔，合成趋势、周期、冲击分别成交31、91、93笔。这五组回放均无拒单或非正权益。",
}


def regression(n):
    return (
        RET
        + f"""
if i<20:
    return 0
s.slow.append(np.mean(s.vols[-20:]))
if len(s.slow)<{n}:
    return 0
x=np.array(s.slow[-{n}:])
y=np.array(s.vols[-{n}:])
beta=np.sum((x-x.mean())*(y-y.mean()))/({n}-1)/(np.var(x,ddof=1)+1e-10)
"""
    )


def residual(n):
    return (
        regression(n)
        + f"""
if len(s.slow)=={n}:
    s.resids=[]
s.resids.append(y[-1]-beta*x[-1])
if len(s.resids)<60:
    return 0
score=sum(s.resids[-60:])
"""
    )


RULES = {
    "BetaFactor": rule(
        "factor/beta_factor",
        "收益对自身平滑值的敏感度",
        "仅用本股20日平均收益为代理，60日回归系数低于0.7多，高于1.3空。",
        regression(60)
        + """
return 1 if beta<.7 else -1 if beta>1.3 else 0
""",
    ),
    "DividendYield": rule(
        "factor/dividend_yield",
        "年化收益和波动双门槛",
        "60日年化均值超2%且波动低于20%多，均值低于负2%或波动超50%空。未使用股息数据。",
        RET
        + """
if i<60:
    return 0
a=s.vols[-60:]
r=np.mean(a)*252
vol=np.std(a,ddof=1)*np.sqrt(252)
return 1 if r>.02 and vol<.2 else -1 if r<-.02 or vol>.5 else 0
""",
    ),
    "CointegrationBasket": rule(
        "mean_reversion/cointegration_basket",
        "三均线合成价差反转",
        "本股10、20、50日均价等权合成，价差偏离自身60日均值两倍标准差时反向。无跨股协整检验。",
        """
if i<49:
    return 0
s.slow.append(c-sum(np.mean(C[-n:]) for n in (10,20,50))/3)
if len(s.slow)<60:
    return 0
a=s.slow[-60:]
z=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if z< -2 else -1 if z>2 else 0
""",
    ),
    "MeanReversionPortfolio": rule(
        "mean_reversion/mean_reversion_portfolio",
        "三周期标准分反向",
        "本股5、20、60日价格标准分的均值超过正负1.5时反向。",
        """
if i<59:
    return 0
z=sum((c-np.mean(C[-n:]))/(np.std(C[-n:],ddof=1)+1e-10) for n in (5,20,60))/3
return 1 if z< -1.5 else -1 if z>1.5 else 0
""",
    ),
    "CrossSectionalMomentum": rule(
        "momentum/cross_sectional_momentum",
        "收益历史分位动量",
        "原版只对本股60日涨幅做252期历史分位，高于70%多，低于30%空，无跨股排序。",
        """
if i<60:
    return 0
s.slow.append(c/C[-61]-1)
if len(s.slow)<252:
    return 0
a=s.slow[-252:]
rank=(sum(t<a[-1] for t in a)+(1+sum(t==a[-1] for t in a))/2)/252
return 1 if rank>.7 else -1 if rank<.3 else 0
""",
    ),
    "EarningsMomentum": rule(
        "momentum/earnings_momentum",
        "异常放量五日趋势",
        "成交量超过20日均量的1.5倍时跟随五日涨跌，未使用财报。",
        """
s.vols.append(v)
if i<19 or v/(sum(s.vols[-20:])/20+1e-10)<=1.5:
    return 0
score=c/C[-6]-1
"""
        + SIGN,
    ),
    "IdiosyncraticMomentum": rule(
        "momentum/idiosyncratic_momentum",
        "平滑收益残差趋势",
        "日收益对自身20日均值做120日滚动回归，按60日累计残差方向交易。",
        residual(120) + SIGN,
    ),
    "RelativeStrength": rule(
        "momentum/relative_strength",
        "长均线相对强度变化",
        "股价高于200日均线且价格均线比过去50日上升做多，两者相反做空。",
        """
if i<199:
    return 0
ma=np.mean(C[-200:])
s.slow.append(c/(ma+1e-10))
if len(s.slow)<51:
    return 0
r=s.slow[-1]/s.slow[-51]-1
return 1 if c>ma and r>0 else -1 if c<ma and r<0 else 0
""",
    ),
    "CopulaArb": rule(
        "stat_arb/copula_arb",
        "收益与均线比联合尾部",
        "日收益和5日与20日均线比同时处于各自经验分布的极端一成时，逆日收益分位交易。",
        """
s.slow.append(np.mean(C[-5:])/np.mean(C[-20:])-1)
"""
        + RET
        + """
if i<60:
    return 0
a,b=s.vols[-61:],s.slow[-61:]
u=sum(t<=a[-1] for t in a)/len(a)
w=sum(t<=b[-1] for t in b)/len(b)
if .1<=w<=.9:
    return 0
return 1 if u<.1 else -1 if u>.9 else 0
""",
    ),
    "DispersionTrading": rule(
        "stat_arb/dispersion_trading",
        "已实现波动相对均值反向",
        "20日年化波动低于自身60期均值的三分之二多，超过1.5倍空。仅用本股。",
        RET
        + """
if i<20:
    return 0
s.slow.append(np.std(s.vols[-20:],ddof=1)*np.sqrt(252))
if len(s.slow)<60:
    return 0
r=s.slow[-1]/(np.mean(s.slow[-60:])+1e-10)
return 1 if r<1/1.5 else -1 if r>1.5 else 0
""",
    ),
    "FactorNeutralArb": rule(
        "stat_arb/factor_neutral_arb",
        "累计残差极值反向",
        "日收益对自身20日均值做60日回归，累计60日残差除以自身60期标准差，超过正负1.5时反向。",
        residual(60)
        + """
if len(s.resids)==60:
    s.totals=[]
s.totals.append(score)
if len(s.totals)<60:
    return 0
z=score/(np.std(s.totals[-60:],ddof=1)+1e-10)
return 1 if z< -1.5 else -1 if z>1.5 else 0
""",
    ),
    "LeadLag": rule(
        "stat_arb/lead_lag",
        "收益自相关方向",
        "用20日滞后一阶相关系数乘昨日收益，正多负空。",
        RET
        + """
if i<21:
    return 0
a,b=np.array(s.vols[-20:]),np.array(s.vols[-21:-1])
if a.max()==a.min() or b.max()==b.min():
    return 0
score=s.vols[-2]*np.sum((a-a.mean())*(b-b.mean()))
"""
        + SIGN,
    ),
    "MeanFieldArb": rule(
        "stat_arb/mean_field_arb",
        "单日收益异常反转",
        "单日收益偏离30日均值超过两倍样本标准差时逆向。",
        RET
        + """
if i<30:
    return 0
a=s.vols[-30:]
z=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if z< -2 else -1 if z>2 else 0
""",
    ),
    "RelativeValue": rule(
        "stat_arb/relative_value",
        "指数均线比值极端回归",
        "价格与50日指数均线的比值偏离自身30日均值超过两倍标准差时反向。",
        """
s.prev=c if not i else s.prev*49/51+c*2/51
s.slow.append(c/(s.prev+1e-10))
if i<29:
    return 0
a=s.slow[-30:]
z=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if z< -2 else -1 if z>2 else 0
""",
    ),
    "GARCHVol": rule(
        "volatility/garch_vol",
        "递推条件波动偏离",
        "前60根不交易，首20根收益方差初始化。条件波动低于60期均值三分之二多、超过1.5倍空。",
        """
s.vols.append(c/C[-2]-1 if i else 0.)
if i<60:
    return 0
if i==60:
    s.flow=np.var(s.vols[:20])
for r in (s.vols[:-1] if i==60 else s.vols[-2:-1]):
    s.flow=.000001+.1*r**2+.85*s.flow
    s.slow.append(np.sqrt(s.flow))
ratio=s.slow[-1]/np.mean(s.slow[-60:])
return 1 if ratio<1/1.5 else -1 if ratio>1.5 else 0
""",
    ),
    "AccumulationDistribution": rule(
        "technical/accumulation_distribution",
        "累积量价线与自身均线",
        "日内收盘位置加权成交量累加，与20日均值比较，高多低空。",
        """
s.flow+=((c-l)-(h-c))/(h-l+1e-10)*v
s.slow.append(s.flow)
if i<19:
    return 0
score=s.flow-np.mean(s.slow[-20:])
"""
        + SIGN,
    ),
    "StochasticOscillator": rule(
        "technical/stochastic_oscillator",
        "随机极值区快慢线确认",
        "14日随机值在20下且高于三日均值做多，在80上且低于三日均值做空。其余空仓。",
        """
if i<13:
    return 0
lo=min(L[-14:])
k=100*(c-lo)/(max(H[-14:])-lo+1e-10)
s.slow.append(k)
if i<15:
    return 0
d=sum(s.slow[-3:])/3
return 1 if k>d and k<20 else -1 if k<d and k>80 else 0
""",
    ),
    "Ichimoku": rule(
        "trend_following/ichimoku",
        "当日云带与双线方向",
        "9日线高于26日线且收盘在当日云上做多，反向做空。52日线尚缺时仅用第一条云线。",
        """
if i<25:
    return 0
a,b=[(max(H[-n:])+min(L[-n:]))/2 for n in (9,26)]
x=(a+b)/2
y=(max(H[-52:])+min(L[-52:]))/2 if i>=51 else x
return 1 if a>b and c>max(x,y) else -1 if a<b and c<min(x,y) else 0
""",
    ),
}


def records(owner, root):
    return base.records(
        owner,
        root,
        projects=PROJECTS,
        rules=RULES,
        disclosures=DISCLOSURES,
        numpy_rules={k for k, r in RULES.items() if "np." in r[-1]},
    )


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {
            "entries": prior.importer(owner).collect(root)["entries"]
            + [row for _, row, _ in records(owner, root) if row]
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
