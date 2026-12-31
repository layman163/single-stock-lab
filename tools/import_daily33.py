"""Remaining audited single-series daily research directions from Wenhao Xiao."""

import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily32 as base
from import_daily32 import OWNER, rule

PROJECTS = {OWNER: (*base.PROJECTS[OWNER][:-1], "XiaoResearch")}
DISCLOSURES = {
    "KalmanFilterMR": "两档演示各成交129笔，合成趋势、周期、冲击分别成交76、107、131笔。",
    "EntropyReversion": "两档演示均无成交，合成趋势、周期、冲击分别成交0、0、32笔。样本稀疏。",
    "HalfLifeMR": "两档演示各成交6笔，合成趋势、周期、冲击分别成交6、46、28笔。样本稀疏。",
    "VarianceRatio": "两档演示均无成交，合成趋势、周期、冲击分别成交94、0、47笔。样本稀疏。",
    "ADFBased": "两档演示各成交30笔，合成趋势、周期、冲击分别成交28、14、32笔。",
    "StraddleStrategy": "两档演示各成交6笔，合成趋势、周期、冲击分别成交6、28、121笔。样本稀疏。",
    "VolTargeting": "两档演示均无成交，合成趋势、周期、冲击分别成交4、0、2笔。样本稀疏。",
    "ImpliedRealizedSpread": "两档演示各成交251笔，合成趋势、周期、冲击分别成交100、120、138笔。换手频繁，成本敏感。",
    "ParabolicSAR": "两档演示各成交126笔，合成趋势、周期、冲击分别成交69、54、60笔。",
    "Supertrend": "两档演示各成交1笔，合成趋势、周期、冲击分别成交1、1、19笔。样本稀疏。",
    "AccrualsFactor": "两档演示各成交46笔，合成趋势、周期、冲击分别成交44、46、42笔。",
    "FundamentalFactor": "两档演示各成交97笔，合成趋势、周期、冲击分别成交94、110、101笔。",
    "GrowthFactor": "两档演示各成交71笔，合成趋势、周期、冲击分别成交49、71、72笔。",
    "InvestmentFactor": "两档演示各成交20笔，合成趋势、周期、冲击分别成交2、0、0笔。样本稀疏。",
    "LiquidityFactor": "两档演示各成交110笔，合成趋势、周期、冲击分别成交68、71、67笔。",
    "MultiFactor": "两档演示各成交44笔，合成趋势、周期、冲击分别成交13、34、36笔。",
    "SizeFactor": "两档演示各成交55笔，合成趋势、周期、冲击分别成交71、83、92笔。",
    "TechnicalFactor": "两档演示各成交22笔，合成趋势、周期、冲击分别成交21、57、59笔。",
    "LowVolatility": "两档演示各成交167笔，合成趋势、周期、冲击分别成交52、69、34笔。换手频繁，成本敏感。",
    "CompositeAlpha": "两档演示各成交69笔，合成趋势、周期、冲击分别成交32、74、100笔。",
    "SmartBeta": "两档演示均无成交，合成趋势、周期、冲击分别成交4、4、43笔。样本稀疏。",
    "MicrostructureArb": "两档演示各成交95笔，合成趋势、周期、冲击分别成交108、108、78笔。",
    "RegimeSwitchingArb": "两档演示各成交123笔，合成趋势、周期、冲击分别成交68、58、60笔。",
}
RET = """
if not i:
    return 0
s.vols.append(c/C[-2]-1)
"""
RANK = """
a=s.slow[-252:]
if len(a)<60:
    return 0
rank=(sum(t<a[-1] for t in a)+(1+sum(t==a[-1] for t in a))/2)/len(a)
"""
SIGN = """
return 1 if score>0 else -1 if score<0 else 0
"""
RULES = {
    "KalmanFilterMR": rule(
        "mean_reversion/kalman_filter_mr",
        "卡尔曼偏离回归",
        "从首根开始更新滤波值，偏离超过2%逆向。",
        """
if not i:
    s.prev,s.flow=c,1.0
p=s.flow+0.01
k=p/(p+1)
s.prev+=k*(c-s.prev)
s.flow=(1-k)*p
d=(c-s.prev)/(s.prev+1e-10)
return 1 if d<-.02 else -1 if d>.02 else 0
""",
    ),
    "EntropyReversion": rule(
        "mean_reversion/entropy_reversion",
        "低熵反转",
        "前30日收益直方图熵低于最大值一半，价格超1.5倍标准差反向。",
        RET
        + """
if i<30:
    return 0
counts=np.histogram(s.vols[-31:-1],bins=10)[0]
p=counts[counts>0]/counts.sum()
if -np.sum(p*np.log2(p))>=0.5*np.log2(10):
    return 0
a=C[-31:-1]
std=np.std(a,ddof=1)
if std<1e-10:
    return 0
z=(c-np.mean(a))/std
return 1 if z< -1.5 else -1 if z>1.5 else 0
""",
    ),
    "HalfLifeMR": rule(
        "mean_reversion/half_life_mr",
        "半衰期价差反转",
        "120日对数价差的历史回归半衰期在1至120日内，偏离超1.5倍标准差反向。",
        """
if i<119:
    return 0
a=np.log(C[-120:])
s.slow.append(a[-1]-a.mean())
prior=np.array(s.slow[-122:-1])
if len(prior)<11:
    return 0
x=prior[:-1]
beta=np.sum(x*np.diff(prior))/(np.sum(x*x)+1e-10)
if beta>=0 or not 1<=-np.log(2)/beta<=120:
    return 0
z=s.slow[-1]/(np.std(prior[-120:],ddof=1)+1e-10)
return 1 if z< -1.5 else -1 if z>1.5 else 0
""",
    ),
    "VarianceRatio": rule(
        "mean_reversion/variance_ratio",
        "分组方差比反转",
        "以此前60日收益计算五日方差比，低于0.8且价格偏离超1.5倍标准差时反向。",
        RET
        + """
if i<60:
    return 0
r=np.array(s.vols[-61:-1])
var=np.var(r)
if var<1e-10:
    return 0
blocks=[r[j:j+5].sum() for j in range(0,len(r)-5,5)]
a=C[-61:]
std=np.std(a)
if np.var(blocks)/(5*var)>=.8 or std<1e-10:
    return 0
z=(c-np.mean(a))/std
return 1 if z< -1.5 else -1 if z>1.5 else 0
""",
    ),
    "ADFBased": rule(
        "mean_reversion/adf_based",
        "负斜率对数偏离",
        "对数价差分回归斜率为负且偏离超过两倍标准差时逆向。只判断斜率，不检验显著性。",
        """
if i<60:
    return 0
a=np.log(C[-61:])
x=a[:-1]-a[:-1].mean()
beta=np.sum(x*np.diff(a))/(np.sum(x**2)+1e-10)
if beta>=0 or a.std()<1e-10:
    return 0
z=(a[-1]-a.mean())/a.std()
return 1 if z< -2 else -1 if z>2 else 0
""",
    ),
    "StraddleStrategy": rule(
        "volatility/straddle_strategy",
        "波动压缩突破",
        "10日波动低于60日波动一半，三日涨跌幅超过1%时顺势。只交易股票。",
        RET
        + """
if i<60 or np.std(s.vols[-10:],ddof=1)/(np.std(s.vols[-60:],ddof=1)+1e-10)>=.5:
    return 0
r=c/C[-4]-1
return 1 if r>.01 else -1 if r<-.01 else 0
""",
    ),
    "VolTargeting": rule(
        "volatility/vol_targeting",
        "绝对波动门槛趋势",
        "20日年化波动低于15%才跟随50日均线方向，原版输出离散方向。",
        RET
        + """
if i<49:
    return 0
ratio=.15/(np.std(s.vols[-20:],ddof=1)*np.sqrt(252)+1e-10)
score=np.sign(c-np.mean(C[-50:]))*min(3,max(.2,ratio))
return 1 if score>1 else -1 if score< -1 else 0
""",
    ),
    "ImpliedRealizedSpread": rule(
        "volatility/implied_realized_spread",
        "历史波动期限差",
        "仅用5日与30日历史波动，短期相对差超过50%做空，低于负50%做多。",
        RET
        + """
if i<30:
    return 0
a,b=[np.std(s.vols[-n:],ddof=1)*np.sqrt(252) for n in (5,30)]
d=(a-b)/(b+1e-10)
return 1 if d<-.5 else -1 if d>.5 else 0
""",
    ),
    "ParabolicSAR": rule(
        "trend_following/parabolic_sar",
        "前日约束抛物线反转",
        "初始多向，按前日高低约束递推线，当日穿越在次开反转，无盘中止损。",
        """
if not i:
    s.side,s.prev,s.top,s.flow=1,l,h,.02
    return 1
s.prev+=s.flow*(s.top-s.prev)
up=s.side==1
s.prev=min(s.prev,L[-2]) if up else max(s.prev,H[-2])
if (l<s.prev if up else h>s.prev):
    s.side=-s.side
    s.prev,s.top,s.flow=s.top,l if up else h,.02
elif (h>s.top if up else l<s.top):
    s.top=h if up else l
    s.flow=min(.2,s.flow+.02)
return s.side
""",
    ),
    "Supertrend": rule(
        "trend_following/supertrend",
        "前日原始振幅带反转",
        "初始做多，收盘突破前日中点上下三倍10日平均真实振幅时翻转。",
        """
if not i:
    s.side=1
if i>=10:
    mid=(H[-2]+L[-2])/2
    width=3*sum(s.vols[-10:])/10
    if c>mid+width:
        s.side=1
    elif c<mid-width:
        s.side=-1
s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
return s.side
""",
    ),
    "AccrualsFactor": rule(
        "factor/accruals_factor",
        "量价趋势背离",
        "比较60日价格与均量变化，差低于负30%多、高于30%空。仅用量价。",
        """
s.vols.append(v)
if i<59:
    return 0
s.slow.append(sum(s.vols[-60:])/60)
if i<119:
    return 0
a,b=s.slow[-1],s.slow[-61]
if not b:
    return 1 if a else 0
d=(c/C[-61]-1)-(a/b-1)
return 1 if d<-.3 else -1 if d>.3 else 0
""",
    ),
    "FundamentalFactor": rule(
        "factor/fundamental_factor",
        "上涨占比与波动分位",
        "以60日上涨占比减历史波动分位，叠加均量变化方向，绝对得分超0.5入场。仅用量价。",
        """
if not i:
    s.volume=[]
s.volume.append(v)
"""
        + RET
        + """
if i<60:
    return 0
s.slow.append(np.std(s.vols[-60:],ddof=1))
"""
        + RANK
        + """
if not sum(s.volume[-80:-20]) and not sum(s.volume[-60:]):
    return 0
score=sum(r>0 for r in s.vols[-60:])/60-rank+.5*np.sign(sum(s.volume[-60:])-sum(s.volume[-80:-20]))
return 1 if score>.5 else -1 if score<-.5 else 0
""",
    ),
    "GrowthFactor": rule(
        "factor/growth_factor",
        "双期非对称增长",
        "20日及60日同涨且短期涨幅超过长期三分之一做多，同跌做空。",
        """
if i<60:
    return 0
a,b=c/C[-21]-1,c/C[-61]-1
return 1 if b>0 and a>b/3 else -1 if a<0 and b<0 else 0
""",
    ),
    "InvestmentFactor": rule(
        "factor/investment_factor",
        "年度温和增长与过热",
        "252日收益在0至30%之间且年化波动低于25%多，收益超60%且波动超40%空。",
        RET
        + """
if i<252:
    return 0
r=c/C[-253]-1
vol=np.std(s.vols[-252:],ddof=1)*np.sqrt(252)
return 1 if 0<r<.3 and vol<.25 else -1 if r>.6 and vol>.4 else 0
""",
    ),
    "LiquidityFactor": rule(
        "factor/liquidity_factor",
        "冲击分位动量",
        "绝对收益除以成交量的20日均值，历史分位高且上涨做多、分位低且下跌做空。",
        RET
        + """
s.vols[-1]=abs(s.vols[-1])/(v+1e-10)
if i<20:
    return 0
s.slow.append(sum(s.vols[-20:])/20)
"""
        + RANK
        + """
return 1 if rank>.7 and c>C[-21] else -1 if rank<1-.7 and c<C[-21] else 0
""",
    ),
    "MultiFactor": rule(
        "factor/multi_factor",
        "动量价值质量投票",
        "60日动量、252日均价反向及120日收益均值方向等权投票。",
        RET
        + """
if i<251:
    return 0
score=np.sign(c/C[-61]-1)-np.sign(c/(np.mean(C[-252:])+1e-10)-1)+np.sign(np.mean(s.vols[-120:]))
"""
        + SIGN,
    ),
    "SizeFactor": rule(
        "factor/size_factor",
        "历史均量分位动量",
        "60日均量在自身历史下半区且20日上涨做多，上半区且下跌做空。未使用市值。",
        """
s.vols.append(v)
if i<59:
    return 0
s.slow.append(sum(s.vols[-60:])/60)
"""
        + RANK
        + """
return 1 if rank<.5 and c>C[-21] else -1 if rank>.5 and c<C[-21] else 0
""",
    ),
    "TechnicalFactor": rule(
        "factor/technical_factor",
        "均线与简单相对强弱评分",
        "50日均线方向与14日简单平均涨跌强弱等权，评分绝对值超0.3入场。",
        """
if i<49:
    return 0
a=np.diff(C[-15:])
rs=np.maximum(a,0).mean()/(np.maximum(-a,0).mean()+1e-10)
score=(np.sign(c-np.mean(C[-50:]))+(100-100/(1+rs)-50)/50)/2
return 1 if score>.3 else -1 if score<-.3 else 0
""",
    ),
    "LowVolatility": rule(
        "factor/low_volatility",
        "单股历史波动分位",
        "60日波动在自身历史最低30%做多，最高30%做空。",
        RET
        + """
if i<60:
    return 0
s.slow.append(np.std(s.vols[-60:],ddof=1))
"""
        + RANK
        + """
return 1 if rank<.3 else -1 if rank>1-.3 else 0
""",
    ),
    "CompositeAlpha": rule(
        "factor/composite_alpha",
        "短反转与趋势投票",
        "20日动量、5日极值逆向与50日均线方向等权投票。",
        """
if i<49:
    return 0
z=(c-np.mean(C[-5:]))/(np.std(C[-5:],ddof=1)+1e-10)
score=np.sign(c/C[-21]-1)+(1 if z< -1.5 else -1 if z>1.5 else 0)+np.sign(c-np.mean(C[-50:]))
"""
        + SIGN,
    ),
    "SmartBeta": rule(
        "factor/smart_beta",
        "相对逆波动趋势",
        "20日波动倒数超过自身滚动均值1.5倍才跟随50日均线。",
        RET
        + """
if i<20:
    return 0
s.slow.append(1/(np.std(s.vols[-20:],ddof=1)+1e-10))
if i<49:
    return 0
score=np.sign(c-np.mean(C[-50:]))*min(3,s.slow[-1]/(np.mean(s.slow[-252:])+1e-10))
return 1 if score>1.5 else -1 if score< -1.5 else 0
""",
    ),
    "MicrostructureArb": rule(
        "stat_arb/microstructure_arb",
        "涨跌量失衡",
        "十日上涨与下跌成交量差占比超过60%时顺向。仅按收盘方向分类。",
        """
s.vols.append(v if i and c>C[-2] else -v if i and c<C[-2] else 0)
if i<9:
    return 0
a=s.vols[-10:]
ratio=sum(a)/(sum(abs(t) for t in a)+1e-10)
return 1 if ratio>.6 else -1 if ratio<-.6 else 0
""",
    ),
    "RegimeSwitchingArb": rule(
        "stat_arb/regime_switching_arb",
        "低波动状态价格回归",
        "20日波动低于过去60期均值且价格偏离30日均价超1.5倍标准差时反向。",
        RET
        + """
if i<20:
    return 0
s.slow.append(np.std(s.vols[-20:],ddof=1))
if i<79 or s.slow[-1]>=np.mean(s.slow[-60:]):
    return 0
z=(c-np.mean(C[-30:]))/(np.std(C[-30:],ddof=1)+1e-10)
return 1 if z< -1.5 else -1 if z>1.5 else 0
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
            "entries": base.importer(owner).collect(root)["entries"]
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
