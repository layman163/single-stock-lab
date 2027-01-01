"""Daily direction classes from the pinned Wenhao Xiao strategy repository."""

import argparse
import ast
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily32 as base
import import_daily34 as prior
from import_daily32 import OWNER, rule
from repository_intake.classes import scan

PROJECTS = {OWNER: (*base.PROJECTS[OWNER][:-1], "XiaoSignals")}
DISCLOSURES = {
    "QualityFactor": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为22/0、22/0、24/0、24/0、20/0。两档演示最低权益约9998、99998，三组10万探针最低约99968。",
    "ValueFactor": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为22/0、22/0、10/0、20/0、18/0。两档演示最低权益约9999、99999，三组10万探针最低约99962。",
    "BollingerBands": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为78/0、78/0、70/0、80/0、79/0。两档演示最低权益约9978、99978，三组10万探针最低约99888。",
    "JohansenCointegration": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为65/0、65/0、44/0、30/0、32/0。两档演示最低权益约9936、99936，三组10万探针最低约99917。",
    "MovingAverageReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为51/0、51/0、37/0、71/0、67/0。两档演示最低权益约9808、99808，三组10万探针最低约99746。",
    "OrnsteinUhlenbeck": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为77/0、77/0、61/0、42/0、51/0。两档演示最低权益约9844、99844，三组10万探针最低约99798。",
    "PairsTrading": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为64/0、64/0、36/0、18/0、28/0。两档演示最低权益约9952、99952，三组10万探针最低约99919。",
    "RSIReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为31/0、31/0、109/0、95/0、88/0。两档演示最低权益约9762、99762，三组10万探针最低约99761。",
    "ZScoreReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为78/0、78/0、70/0、80/0、79/0。两档演示最低权益约9978、99978，三组10万探针最低约99888。",
    "RecurrentWeightedStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为175/0、175/0、69/0、68/0、141/0。两档演示最低权益约9887、99887，三组10万探针最低约99957。",
    "DualMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为25/0、25/0、19/0、36/0、25/0。两档演示最低权益约9995、99995，三组10万探针最低约99932。",
    "MACDMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为98/0、98/0、44/0、41/0、46/0。两档演示最低权益约9903、99903，三组10万探针最低约99999。",
    "RSIMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为25/0、25/0、71/0、85/0、134/0。两档演示最低权益约10000、100000，三组10万探针最低约99967。",
    "SectorMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为53/0、53/0、41/0、71/0、70/0。两档演示最低权益约9998、99998，三组10万探针最低约99936。",
    "SimpleMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为111/0、111/0、41/0、79/0、86/0。两档演示最低权益约9998、99998，三组10万探针最低约99905。",
    "TimeSeriesMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/0、12/0、11/0、8/0、5/0。两档演示最低权益约9993、99993，三组10万探针最低约99984。部分样本成交稀疏。",
    "ETFArb": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为285/0、285/0、148/0、107/0、215/0。两档演示最低权益约9890、99890，三组10万探针最低约99581。换手频繁，成本敏感。",
    "PCAStatArb": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为51/0、51/0、27/0、36/0、43/0。两档演示最低权益约9916、99916，三组10万探针最低约99924。",
    "CCIStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为151/0、151/0、130/0、94/0、121/0。两档演示最低权益约9925、99925，三组10万探针最低约99752。",
    "DMIStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为16/0、16/0、21/0、41/0、54/0。两档演示最低权益约10000、100000，三组10万探针最低约99955。",
    "MoneyFlow": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、76/0、82/0、58/0。两档演示最低权益约10000、100000，三组10万探针最低约99884。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "OBVStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为126/0、126/0、62/0、57/0、55/0。两档演示最低权益约9996、99996，三组10万探针最低约99925。",
    "WilliamsR": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为165/0、165/0、147/0、116/0、188/0。两档演示最低权益约9817、99817，三组10万探针最低约99678。",
    "ADXTrend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为23/0、23/0、29/0、40/0、60/0。两档演示最低权益约10000、100000，三组10万探针最低约99938。",
    "KeltnerChannel": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为147/0、147/0、113/0、118/0、104/0。两档演示最低权益约9999、99999，三组10万探针最低约99966。",
    "MovingAverageCrossover": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/0、12/0、9/0、34/0、20/0。两档演示最低权益约9993、99993，三组10万探针最低约99648。部分样本成交稀疏。",
    "TurtleTrading": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为141/0、141/0、220/0、176/0、143/0。两档演示最低权益约10000、100000，三组10万探针最低约99984。换手频繁，成本敏感。",
    "VolRiskPremium": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、50/0、70/0、37/0。两档演示最低权益约10000、100000，三组10万探针最低约99977。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "VolSurface": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为247/0、247/0、164/0、165/0、110/0。两档演示最低权益约9981、99981，三组10万探针最低约99915。换手频繁，成本敏感。",
}
RULES = {}


def add(name, path, title, description, body):
    RULES[name] = rule(path, title, description, body)


add(
    "QualityFactor",
    "factor/quality_factor",
    "收益波动比",
    "252日平均收益除以60日波动率，越过正负0.05顺向，无财务因子。",
    """if i:s.vols.append(c/C[-2]-1)
if i<252:return 0
x=np.mean(s.vols[-252:])/(np.std(s.vols[-60:],ddof=1)+1e-10)
return 1 if x>.05 else -1 if x<-.05 else 0""",
)
add(
    "ValueFactor",
    "factor/value_factor",
    "年线估值代理",
    "收盘与252日均线之比低于0.8多，高于1.25空，无公司估值数据。",
    """if i<251:return 0
x=c/(np.mean(C[-252:])+1e-10)
return 1 if x<.8 else -1 if x>1/.8 else 0""",
)
add(
    "BollingerBands",
    "mean_reversion/bollinger_bands",
    "布林带逆向",
    "含当日20期均线两倍样本标准差之外逆向。",
    """if i<19:return 0
m=np.mean(C[-20:])
d=2*np.std(C[-20:],ddof=1)
return 1 if c<m-d else -1 if c>m+d else 0""",
)
add(
    "ZScoreReversion",
    "mean_reversion/zscore_reversion",
    "标准分数回归",
    "20日收盘标准分数越过正负2逆向，分母加极小量，不锁存。",
    """if i<19:return 0
a=C[-20:]
x=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if x<-2 else -1 if x>2 else 0""",
)
add(
    "MovingAverageReversion",
    "mean_reversion/moving_average_reversion",
    "均线偏离回归",
    "收盘偏离50日均线超过5%逆向，不读取基金净值。",
    """if i<49:return 0
m=np.mean(C[-50:])
x=(c-m)/(m+1e-10)
return 1 if x<-.05 else -1 if x>.05 else 0""",
)
add(
    "ETFArb",
    "stat_arb/etf_arb",
    "均价溢价代理",
    "收盘偏离10日均线超过1%逆向，不读取基金净值。",
    """if i<9:return 0
m=np.mean(C[-10:])
x=(c-m)/(m+1e-10)
return 1 if x<-.01 else -1 if x>.01 else 0""",
)
add(
    "OrnsteinUhlenbeck",
    "mean_reversion/ornstein_uhlenbeck",
    "前窗对数回归",
    "对数收盘越过此前60日均值上下1.5倍样本标准差反向，不拟合随机过程。",
    """if i<60:return 0
a=np.log(C[-61:-1])
d=np.std(a,ddof=1)
if d<1e-10:return 0
x=(np.log(c)-np.mean(a))/d
return 1 if x<-1.5 else -1 if x>1.5 else 0""",
)
add(
    "JohansenCointegration",
    "mean_reversion/johansen_cointegration",
    "指数线对数差",
    "收盘与120期指数均线的对数差按60日标准化，越过正负2逆向，无多资产协整检验。",
    """s.prev=c if not i else s.prev*(1-2/121)+c*(2/121)
s.slow.append(np.log(c)-np.log(s.prev))
if i<59:return 0
a=s.slow[-60:]
x=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if x<-2 else -1 if x>2 else 0""",
)
add(
    "PairsTrading",
    "mean_reversion/pairs_trading",
    "双层价差回归",
    "收盘减60日均线后用60日残差标准差缩放，再中心化，越过正负2逆向，无第二标的。",
    """if i<59:return 0
s.slow.append(c-np.mean(C[-60:]))
if i<118:return 0
a=s.slow[-60:]
x=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if x<-2 else -1 if x>2 else 0""",
)
add(
    "PCAStatArb",
    "stat_arb/pca_stat_arb",
    "未中心化残差回归",
    "收盘减60日均线后用60日残差标准差缩放，不再中心化，越过正负1.5逆向，无主成分分解。",
    """if i<59:return 0
s.slow.append(c-np.mean(C[-60:]))
if i<118:return 0
a=s.slow[-60:]
x=a[-1]/(np.std(a,ddof=1)+1e-10)
return 1 if x<-1.5 else -1 if x>1.5 else 0""",
)
add(
    "RSIReversion",
    "mean_reversion/rsi_reversion",
    "简单强弱回归",
    "涨跌额分别用14日算术平均，强弱值低于30多、高于70空。",
    """if i<14:return 0
a=np.diff(C[-15:])
rs=np.maximum(a,0).mean()/(np.maximum(-a,0).mean()+1e-10)
x=100-100/(1+rs)
return 1 if x<30 else -1 if x>70 else 0""",
)
add(
    "RSIMomentum",
    "momentum/rsi_momentum",
    "简单强弱趋势",
    "涨跌额分别用14日算术平均，强弱值高于60多、低于40空。",
    """if i<14:return 0
a=np.diff(C[-15:])
rs=np.maximum(a,0).mean()/(np.maximum(-a,0).mean()+1e-10)
x=100-100/(1+rs)
return 1 if x>60 else -1 if x<40 else 0""",
)
add(
    "RecurrentWeightedStrategy",
    "ml/lstm_strategy",
    "滞后指数加权收益",
    "第121根起，此前10根收益按指数递增加权，越过正负0.1%顺向。没有训练神经网络。",
    """if i<120:return 0
a=np.exp(np.linspace(-1,0,10))
x=np.dot(a/a.sum(),np.array(C[-11:-1])/C[-12:-2]-1)
return 1 if x>.001 else -1 if x<-.001 else 0""",
)
add(
    "DualMomentum",
    "momentum/dual_momentum",
    "双周期同向",
    "252与63日涨跌同向才持有该方向，不做资产排名。",
    """if i<252:return 0
return 1 if c>C[-253] and c>C[-64] else -1 if c<C[-253] and c<C[-64] else 0""",
)
add(
    "SimpleMomentum",
    "momentum/simple_momentum",
    "二十日动量区间",
    "20日收益超出正负2%顺向。",
    """if i<20:return 0
x=c/C[-21]-1
return 1 if x>.02 else -1 if x<-.02 else 0""",
)
add(
    "SectorMomentum",
    "momentum/sector_momentum",
    "滚动相对动量",
    "60日收益在自身60日窗口标准分数越过正负1顺向，无行业排名。",
    """if i<60:return 0
s.slow.append(c/C[-61]-1)
if i<119:return 0
a=s.slow[-60:]
x=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if x>1 else -1 if x<-1 else 0""",
)
add(
    "TimeSeriesMomentum",
    "momentum/time_series_momentum",
    "风险调整年动量",
    "252日收益除以60日年化波动，按正负决定多空。",
    """if i:s.vols.append(c/C[-2]-1)
if i<252:return 0
x=(c/C[-253]-1)/(np.std(s.vols[-60:],ddof=1)*np.sqrt(252)+1e-10)
return 1 if x>0 else -1 if x<0 else 0""",
)
add(
    "MACDMomentum",
    "momentum/macd_momentum",
    "指数差柱方向",
    "12与26期指数差相对自身9期指数均值，高多低空。",
    """s.up=c if not i else s.up*(1-2/13)+c*(2/13)
s.down=c if not i else s.down*(1-2/27)+c*(2/27)
d=s.up-s.down
s.flow=.8*s.flow+.2*d
x=d-s.flow
return 1 if x>0 else -1 if x<0 else 0""",
)
add(
    "CCIStrategy",
    "technical/cci_strategy",
    "典型价顺势指标反转",
    "20日典型价偏差除以0.015倍平均绝对偏差，越过正负100反向。",
    """s.slow.append((h+l+c)/3)
if i<19:return 0
a=np.array(s.slow[-20:])
m=a.mean()
x=(a[-1]-m)/(.015*np.abs(a-m).mean()+1e-10)
return 1 if x<-100 else -1 if x>100 else 0""",
)
add(
    "DMIStrategy",
    "technical/dmi_strategy",
    "方向指标比较",
    "14日正负方向指标比较，高者定方向，等幅扩张保留两侧。",
    """if not i:return 0
a=max(0,h-H[-2])
b=max(0,L[-2]-l)
s.slow.append(a if a>=b else 0)
s.vols.append(b if b>=a else 0)
if i==1:s.ranges=[]
s.ranges.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])))
if i<14:return 0
d=np.mean(s.ranges[-14:])+1e-10
x=100*np.mean(s.slow[-14:])/d-100*np.mean(s.vols[-14:])/d
return 1 if x>0 else -1 if x<0 else 0""",
)
add(
    "ADXTrend",
    "trend_following/adx_trend",
    "趋势强度过滤",
    "14日方向强度均值高于25时取正负方向指标较强一侧。",
    """if not i:return 0
a=max(0,h-H[-2])
b=max(0,L[-2]-l)
s.slow.append(a if a>=b else 0)
s.vols.append(b if b>=a else 0)
if i==1:s.ranges=[]
s.ranges.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])))
if i<14:return 0
d=np.mean(s.ranges[-14:])+1e-10
a=100*(np.mean(s.slow[-14:])/d)
b=100*(np.mean(s.vols[-14:])/d)
if i==14:s.dx=[]
s.dx.append(100*abs(a-b)/(a+b+1e-10))
if i<27 or np.mean(s.dx[-14:])<=25:return 0
x=a-b
return 1 if x>0 else -1 if x<0 else 0""",
)
add(
    "MoneyFlow",
    "technical/money_flow",
    "典型价资金流逆向",
    "按典型价变化划分14日资金流，指数低于20多、高于80空。",
    """t=(h+l+c)/3
s.slow.append(t*v if t>s.prev else 0)
s.vols.append(t*v if t<s.prev else 0)
s.prev=t
if i<13:return 0
x=100-100/(1+sum(s.slow[-14:])/(sum(s.vols[-14:])+1e-10))
return 1 if x<20 else -1 if x>80 else 0""",
)
add(
    "OBVStrategy",
    "technical/obv_strategy",
    "累积量能方向",
    "按收盘涨跌累加成交量，与20日均量能线比较。",
    """if not i:return 0
s.flow+=v if c>C[-2] else -v if c<C[-2] else 0
s.slow.append(s.flow)
if i<20:return 0
x=s.flow-np.mean(s.slow[-20:])
return 1 if x>0 else -1 if x<0 else 0""",
)
add(
    "WilliamsR",
    "technical/williams_r",
    "威廉位置反转",
    "14日收盘相对高低区间低于负80多，高于负20空。",
    """if i<13:return 0
m=max(H[-14:])
x=-100*(m-c)/(m-min(L[-14:])+1e-10)
return 1 if x<-80 else -1 if x>-20 else 0""",
)
add(
    "MovingAverageCrossover",
    "trend_following/moving_average_crossover",
    "双线持续方向",
    "20日均线高于50日均线多，低于则空。",
    """if i<49:return 0
x=np.mean(C[-20:])-np.mean(C[-50:])
return 1 if x>0 else -1 if x<0 else 0""",
)
add(
    "TurtleTrading",
    "trend_following/turtle_trading",
    "双侧二十日突破",
    "收盘触及或超过此前20日最高价做多，触及或低于此前20日最低价做空，原实现两侧都使用入场周期，未用10日退出参数。",
    """if i>=20 and c<=min(L[-21:-1]):return -1
return 1 if i>=20 and c>=max(H[-21:-1]) else 0""",
)
add(
    "KeltnerChannel",
    "trend_following/keltner_channel",
    "振幅通道突破",
    "20期指数均线上下两倍10日简单平均真实振幅外顺向。",
    """s.prev=c if not i else s.prev*(1-2/21)+c*(2/21)
s.slow.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
if i<9:return 0
d=2*np.mean(s.slow[-10:])
return 1 if c>s.prev+d else -1 if c<s.prev-d else 0""",
)
add(
    "VolRiskPremium",
    "volatility/vol_risk_premium",
    "波动溢价代理",
    "20日年化波动相对120日均值高于1.2多，低于倒数空，无期权数据。",
    """if i:s.vols.append(c/C[-2]-1)
if i<20:return 0
s.slow.append(np.std(s.vols[-20:],ddof=1)*np.sqrt(252))
if i<139:return 0
x=s.slow[-1]/(np.mean(s.slow[-120:])+1e-10)
return 1 if x>1.2 else -1 if x<1/1.2 else 0""",
)
add(
    "VolSurface",
    "volatility/vol_surface",
    "短长波动回归",
    "5日与60日波动比偏离1超过0.3逆向，无期权波动面。",
    """if i:s.vols.append(c/C[-2]-1)
if i<60:return 0
x=np.std(s.vols[-5:],ddof=1)/(np.std(s.vols[-60:],ddof=1)+1e-10)-1
return 1 if x<-.3 else -1 if x>.3 else 0""",
)


def records(owner, root):
    for rec, row, logic in base.records(
        owner, root, projects=PROJECTS, rules=RULES, disclosures=DISCLOSURES, numpy_rules=set(RULES)
    ):
        tree = ast.parse(base.read(root, rec["revision"], row["path"]))
        (cls,) = [c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == rec["name"]]
        row.update(sourceClass=cls.name, sourceLines=[cls.lineno, cls.end_lineno])
        row["code"] = row["code"].replace(
            row["sourceUrl"], row["sourceUrl"] + f"#L{cls.lineno}-L{cls.end_lineno}"
        )
        row["note"] += (
            f"原类第{cls.lineno}–{cls.end_lineno}行。正负一股，资金利用率很低，零信号清仓。允许同类上游记录。"
        )
        yield rec, row, logic


def importer(owner):
    return SimpleNamespace(
        REPO=prior.importer(owner).REPO,
        COMMIT=PROJECTS[owner][1],
        collect=lambda root: {
            "entries": prior.importer(owner).collect(root)["entries"]
            + [row for _, row, _ in records(owner, root)]
        },
    )


def build(root, existing):
    repo, rev, lic, author, spdx, _ = PROJECTS[OWNER]
    url = f"https://github.com/{OWNER}/{repo}"
    found = scan(root, rev, lic, base.ROOT + "strategies", "generate_signals")
    prepared = {(row["path"], rec["name"]): (rec, row) for rec, row, _ in records(OWNER, root)}
    known = {}
    for row in existing:
        if row.get("code") and row["sourceUrl"].startswith(url + "/blob/"):
            if row["path"] in known:
                raise ValueError("Ambiguous published module")
            known[row["path"]] = row
    queue = []
    rows = []
    for item in found:
        path = item["path"]
        name = item["class"]
        old = known.pop(path, None)
        candidate = prepared.pop((path, name), None)
        if old:
            if (
                old["sourceSha256"] != item["sourceSha256"]
                or old.get("sourceClass", old["entry"].split("_", 1)[1]) != name
            ):
                raise ValueError(("Review changed module", path))
            if candidate and (
                candidate[1]["id"] != old["id"] or candidate[1]["code"] != old["code"]
            ):
                raise ValueError("Changed implementation")
            item.update(review="published", id=old["id"])
        elif candidate:
            rec, row = candidate
            if (
                row["sourceLines"] != item["lines"]
                or row["sourceSha256"] != item["sourceSha256"]
                or not item["review"].startswith("unverified")
            ):
                raise ValueError(("Check source time", path))
            item.update(review="pending", id=row["id"], dependencies=row["sourceFiles"])
            queue.append(rec)
            rows.append(row)
        elif name == "Strategy":
            item["review"] = "abstract base"
        elif name == "HurstExponent":
            item["review"] = "inactive in prior probes"
        elif "/ml/" in path:
            item["review"] = "model and training timing unverified"
    if prepared or known:
        raise ValueError(("Unmapped definitions", list(prepared), list(known)))
    return {"entries": rows}, {
        "counts": dict(Counter(x["review"] for x in found)),
        "records": queue,
        "repository": url,
        "commit": rev,
        "license": spdx,
        "licenseSha256": lic,
        "author": author,
        "contract": "daily close direction -> signed one share at next open, 5 bps",
        "discovery": found,
    }


if __name__ == "__main__":
    from verify_daily_bt import oss_catalog

    p = argparse.ArgumentParser()
    for key in ["root", "base", "out"]:
        p.add_argument(key, type=Path)
    a = p.parse_args()
    data, inv = build(a.root, oss_catalog.load(a.base)["entries"])
    a.out.mkdir(exist_ok=False)
    for obj, label in [(data, "candidates"), (inv, "inventory")]:
        (a.out / (label + ".json")).write_text(
            json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8"
        )
    print(inv["counts"])
