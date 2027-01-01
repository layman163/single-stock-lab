"""Build StocksX scoring classes and Viprasol vector targets from two pinned Git trees."""

import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily39 as stock
import import_daily46 as vector
import import_daily64 as prior
from daily_signal_adapter import SignalSpec
from import_daily39 import X

V = "Viprasol-Tech"
BASE = "src/backtesting_python/"
PROJECTS = {
    X: (*stock.PROJECTS[X][:-1], "StocksXMore"),
    V: (
        "backtesting-python",
        "4f62d22c64978929913def8df14fb6208713358d",
        "dc80ba485ddde4658af49ef7250a11138acd48dce4af9af357dff7719e5ac6ec",
        "Viprasol Tech Private Limited",
        "MIT",
        "ViprasolTargets",
    ),
}
DISCLOSURES = {
    "XBayesianOptimization": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为18/2、12/5、10/5、44/17、32/13。两档演示最低权益约9204、96441，三组10万探针最低约99705。",
    "XSMACross": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为41/3、35/6、20/5、81/17、46/12。两档演示最低权益约7943、83213，三组10万探针最低约94042。",
    "XPairTrading": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为143/2、140/22、117/5、22/12、13/59。两档演示最低权益约4714、52951，三组10万探针最低约36023。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "XLSTMPredictorOptimized": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为333/3、473/49、344/11、367/16、289/238。两档演示最低权益约361、4033，三组10万探针最低约3265。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTransformerOptimized": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、2/1、69/16、42/29。两档演示最低权益约10000、100000，三组10万探针最低约88316。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "XDQNAgentOptimized": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为353/61、260/203、175/94、255/172、151/64。两档演示最低权益约10000、100000，三组10万探针最低约78312。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XLevel2DepthOptimized": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为645/65、601/225、376/203、387/192、425/122。两档演示最低权益约8259、64573，三组10万探针最低约36257。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XOpeningRangeBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为215/57、154/134、165/65、81/31、100/23。两档演示最低权益约9974、100000，三组10万探针最低约78795。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XDonchianChannelOptimized": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为233/53、164/138、183/69、164/70、122/39。两档演示最低权益约9974、100000，三组10万探针最低约78263。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XVolumeBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、14/3、22/6、12/1。两档演示最低权益约10000、100000，三组10万探针最低约96328。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "XLatencyArbitrage": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为285/3、453/34、508/144、504/100、403/287。两档演示最低权益约52、66，三组10万探针最低约1181。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XETFNavArbitrage": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为333/4、508/54、315/14、400/127、340/274。两档演示最低权益约259、2821，三组10万探针最低约2216。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XIcebergOrders": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为214/26、147/140、151/53、92/6、85/58。两档演示最低权益约9991、99907，三组10万探针最低约78822。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XArrivalPrice": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为343/5、505/50、322/7、388/104、348/196。两档演示最低权益约271、2824，三组10万探针最低约1976。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XVWAPExecution": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为343/5、505/50、322/7、388/104、348/196。两档演示最低权益约271、2824，三组10万探针最低约1976。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTWAPExecution": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为293/4、461/22、312/9、289/287、310/239。两档演示最低权益约422、4406，三组10万探针最低约5380。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XKyleLambda": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为448/16、425/167、293/22、331/37、330/40。两档演示最低权益约7884、77183，三组10万探针最低约19842。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCVaRPosition": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为246/13、228/83、106/25、108/51、67/82。两档演示最低权益约6200、71043，三组10万探针最低约67138。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XEMACrossOptimized": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为26/5、20/8、12/4、40/19、37/11。两档演示最低权益约9897、98972，三组10万探针最低约91557。",
    "XMARibbonOptimized": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为427/27、412/419、356/187、404/32、410/32。两档演示最低权益约10000、99415，三组10万探针最低约9523。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Vmomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为68/31、26/291、10/181、59/46、46/119。两档演示最低权益约8989、99842，三组10万探针最低约27599。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Vrsi_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为13/2、16/106、13/15、18/108、9/73。两档演示最低权益约4168、46886，三组10万探针最低约31167。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Vbollinger_breakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/15、15/231、12/177、50/83、17/169。两档演示最低权益约9722、99842，三组10万探针最低约65689。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Vdonchian_breakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为22/15、22/263、12/179、46/71、40/76。两档演示最低权益约8865、95310，三组10万探针最低约60374。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {}


def add(path, name, title, note, body):
    RULES["X" + name] = (
        X,
        "src/strategies/" + path + ".py",
        title,
        note,
        SignalSpec("target", body).step(),
    )


add(
    "ai_ml/ai_complete",
    "BayesianOptimization",
    "双均线严格穿越",
    "12与26日均线严格交叉，不做贝叶斯优化。",
    """if i<26-1:return 0
d=np.mean(C[-12:])-np.mean(C[-26:])
weight=1 if d>0 and s.prev<0 else -1 if d<0 and s.prev>0 else 0
s.prev=d""",
)
add(
    "trend/trend_complete",
    "SMACross",
    "十日与月线交叉",
    "10与30日均线交叉含前日相等，上穿收盘价记为虚拟入场，收盘跌5%或涨10%或下穿发出−1空头方向并重置，不读取实际成交或盘中价格。",
    """if i<30-1:return 0
d=np.mean(C[-10:])-np.mean(C[-30:])
weight=1 if d>0 and s.prev<=0 else -1 if d<0 and s.prev>=0 else 0
s.prev=d
if s.active:
    move=(c-s.top)/s.top
    if move<=-.05 or move>=.10 or weight==-1:
        weight=-1
        s.active=False
elif weight==1:
    s.active=True
    s.top=c""",
)
add(
    "ai_ml/ai_final",
    "PairTrading",
    "双层偏离回归",
    "收盘减60日均线后再按60日标准化，越过正负2反向。原类只读单股，无配对资产。",
    """if i<59:return 0
s.slow.append(c-np.mean(C[-60:]))
a=s.slow[-60:]
if len(a)<60 or not np.std(a):return 0
z=(a[-1]-np.mean(a))/np.std(a,ddof=1)
weight=1 if z<-2 else -1 if z>2 else 0""",
)
add(
    "ai_ml/ai_microstructure_batch_optimization",
    "LSTMPredictorOptimized",
    "指数偏差逆向",
    "偏离20期指数均线超过2%反向，无神经网络。",
    """s.prev=c if not i else s.prev*19/21+c*2/21
d=(c-s.prev)/s.prev
weight=1 if d<-.02 else -1 if d>.02 else 0""",
)
add(
    "ai_ml/ai_microstructure_batch_optimization",
    "TransformerOptimized",
    "双层收益均值",
    "日收益两度10日平均，超过正负1.5%顺向，无注意力模型。",
    """if i<10:return 0
s.slow.append(np.mean(np.diff(C[-11:])/C[-11:-1]))
if i<19:return 0
d=np.mean(s.slow[-10:])
weight=1 if d>.015 else -1 if d<-.015 else 0""",
)
add(
    "ai_ml/ai_microstructure_batch_optimization",
    "DQNAgentOptimized",
    "收益三档",
    "近5日平均收益高于1%做多，不高于负1%做空，无强化学习。",
    """if i<5:return 0
d=np.mean([C[j]/C[j-1]-1 for j in range(-5,0)])
weight=1 if d>.01 else -1 if d<=-.01 else 0""",
)
add(
    "ai_ml/ai_microstructure_batch_optimization",
    "Level2DepthOptimized",
    "相对振幅强弱",
    "相对收盘振幅五日平均再按50日标准化，越过正负0.3顺向。无盘口数据。",
    """s.vols.append((h-l)/c)
if i<4:return 0
s.slow.append(np.mean(s.vols[-5:]))
a=s.slow[-50:]
if len(a)<50 or not np.std(a):return 0
z=(a[-1]-np.mean(a))/np.std(a,ddof=1)
weight=1 if z>.3 else -1 if z<-.3 else 0""",
)
add(
    "breakout/breakout_strategies_complete",
    "OpeningRangeBreakout",
    "30日通道突破",
    "收盘越过此前30根高低价顺向。不使用盘中数据或额外过滤。",
    """if i<30:return 0
weight=1 if c>max(H[-31:-1]) else -1 if c<min(L[-31:-1]) else 0""",
)
add(
    "trend/phase2_trend_batch_optimization",
    "DonchianChannelOptimized",
    "20日通道突破",
    "收盘越过此前20根高低价顺向。不使用盘中数据或额外过滤。",
    """if i<20:return 0
weight=1 if c>max(H[-21:-1]) else -1 if c<min(L[-21:-1]) else 0""",
)
add(
    "breakout/breakout_strategies",
    "VolumeBreakout",
    "20日通道放量",
    "收盘越过此前20根高低价顺向。量超含当日20日均量两倍。",
    """s.vols.append(v)
if v<=2*np.mean(s.vols[-20:]):return 0
if i<20:return 0
weight=1 if c>max(H[-21:-1]) else -1 if c<min(L[-21:-1]) else 0""",
)
add(
    "execution/execution_complete",
    "LatencyArbitrage",
    "单日涨跌反转",
    "单日涨跌超过0.5%逆向，不做跨市套利。",
    """if not i:return 0
d=c/C[-2]-1
weight=1 if d<-.005 else -1 if d>.005 else 0""",
)
add(
    "execution/execution_complete",
    "ETFNavArbitrage",
    "均线溢价逆向",
    "相对20日均价偏离超过1%逆向，无基金净值。",
    """if i<19:return 0
m=np.mean(C[-20:])
d=(c-m)/m
weight=1 if d<-.01 else -1 if d>.01 else 0""",
)
add(
    "execution/execution_final",
    "IcebergOrders",
    "低波排列",
    "20日收益波动低于近60日三成分位，收盘与20及50日均线排列顺向，不下冰山单。",
    """if i<20:return 0
s.slow.append(np.std(np.diff(C[-21:])/C[-21:-1],ddof=1))
if i<79 or s.slow[-1]>=np.quantile(s.slow[-60:],.3):return 0
a,b=np.mean(C[-20:]),np.mean(C[-50:])
weight=1 if c>a>b else -1 if c<a<b else 0""",
)
add(
    "execution/execution_final",
    "ArrivalPrice",
    "量加权偏离比值",
    "20日典型价按量加权，收盘越过正负1%逆向。无拆单。",
    """s.vols.append(v)
s.slow.append((h+l+c)/3*v)
if i<19 or not sum(s.vols[-20:]):return 0
m=sum(s.slow[-20:])/sum(s.vols[-20:])
weight=1 if c/m-1<-.01 else -1 if c/m-1>.01 else 0""",
)
add(
    "execution/execution_strategies",
    "VWAPExecution",
    "量加权偏离边界",
    "20日典型价按量加权，收盘越过正负1%逆向。无拆单。",
    """s.vols.append(v)
s.slow.append((h+l+c)/3*v)
if i<19 or not sum(s.vols[-20:]):return 0
m=sum(s.slow[-20:])/sum(s.vols[-20:])
weight=1 if c<m*.99 else -1 if c>m*1.01 else 0""",
)
add(
    "execution/execution_strategies",
    "TWAPExecution",
    "五十日均值回归",
    "50日均价上下2%以外逆向，不拆单。",
    """if i<49:return 0
m=np.mean(C[-50:])
weight=1 if c<m*.98 else -1 if c>m*1.02 else 0""",
)
add(
    "microstructure/micro_strategies",
    "KyleLambda",
    "单位量波幅",
    "绝对收益除量的60日均值，无逐笔委托流。低于60根三成分位做多，高于七成做空。",
    """s.vols.append(v)
if i<60:return 0
s.slow.append(np.mean([abs(C[j]/C[j-1]-1)/(s.vols[j]+1e-10) for j in range(-60,0)]))
a=s.slow[-60:]
if len(a)<60:return 0
weight=1 if a[-1]<np.quantile(a,.3) else -1 if a[-1]>np.quantile(a,.7) else 0""",
)
add(
    "risk_management/risk_strategies",
    "CVaRPosition",
    "年窗波动分位",
    "252日收益波动，不计算尾损仓位。低于252根三成分位做多，高于七成做空。",
    """s.vols.append(v)
if i<252:return 0
s.slow.append(np.std(np.diff(C[-253:])/C[-253:-1],ddof=1))
a=s.slow[-252:]
if len(a)<252:return 0
weight=1 if a[-1]<np.quantile(a,.3) else -1 if a[-1]>np.quantile(a,.7) else 0""",
)
add(
    "trend/phase2_trend_batch_optimization",
    "EMACrossOptimized",
    "指数交叉事件",
    "12与26期指数均线交叉含前值相等，无额外滤波。",
    """s.up=c if not i else s.up*11/13+c*2/13
s.down=c if not i else s.down*25/27+c*2/27
d=s.up-s.down
weight=1 if d>0 and s.prev<=0 else -1 if d<0 and s.prev>=0 else 0
s.prev=d""",
)
add(
    "trend/phase2_trend_batch_optimization",
    "MARibbonOptimized",
    "五线队列",
    "10到30期步长5的指数线严格排列顺向。",
    """if not i:s.slow=[c]*5
else:s.slow=[x*(1-2/n)+c*(2/n) for x,n in zip(s.slow,(11,16,21,26,31))]
a,b,d,e,f=s.slow
weight=1 if a>b>d>e>f else -1 if a<b<d<e<f else 0""",
)


def target(name, title, note, body, kind="events"):
    RULES["V" + name] = (V, BASE + "strategies.py", title, note, SignalSpec(kind, body).step())


target(
    "momentum", "二十日动量", "收盘高于20日前收盘持有。", "weight=int(i>=20 and c>C[-21])", "target"
)
target(
    "rsi_reversion",
    "强弱锁存",
    "14期涨跌均值初始化后首日再次递推最后价差，强弱不高于30入、不低于70出。",
    """if i<14:return 0
if i==14:
    a=np.diff(C)
    s.up=np.mean(np.maximum(a,0))
    s.down=np.mean(np.maximum(-a,0))
d=c-C[-2]
s.up=(13*s.up+max(d,0))/14
s.down=(13*s.down+max(-d,0))/14
r=100 if not s.down else 100-100/(1+s.up/s.down)
buy=r<=30
sell=r>=70""",
)
target(
    "bollinger_breakout",
    "总体标准差突破",
    "含当日20期收盘均值加两倍总体标准差上破入，低于均值出。",
    """if i<19:return 0
m=np.mean(C[-20:])
buy=c>m+2*np.std(C[-20:])
sell=c<m""",
)
target(
    "donchian_breakout",
    "前收盘通道",
    "高于此前20日收盘最高入，低于此前10日收盘最低出。",
    """if i<20:return 0
buy=c>max(C[-21:-1])
sell=c<min(C[-11:-1])""",
)


def records(owner, root):
    options = {"projects": PROJECTS, "rules": RULES, "disclosures": DISCLOSURES}
    if owner == V:
        fn = vector.records
        options.update(
            daily_owners=(V,),
            files_by_owner={V: ("LICENSE", BASE + "engine.py", BASE + "metrics.py")},
            costs={
                V: "原版前一日0/1目标乘收盘收益，默认换手费为零，无整股或拒单，不使用可选仓位器。"
            },
        )
    else:
        fn = stock.records
    for rec, row, logic in fn(owner, root, **options):
        if owner == X:
            row["sourceClass"] = rec["name"][1:]
            row["note"] += "评分方向仅对当根有效，未执行独立优化器。"
        row["note"] += "允许同类上游记录。"
        yield rec, row, logic


def importer(owner):
    repo, rev, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=rev,
        collect=lambda root: {
            "entries": (prior.importer(owner).collect(root)["entries"] if owner == X else [])
            + [row for _, row, _ in records(owner, root)]
        },
    )


def collect(roots):
    items = [x for owner, root in roots.items() for x in records(owner, root)]
    return {"entries": [x[1] for x in items]}, {"records": [x[0] for x in items]}


def build(roots, base):
    from near_duplicates import identity
    from repository_intake import classes, registry

    report, candidates, inventory = classes.collect(
        roots[X], base, batch=SimpleNamespace(X=X, PROJECTS=PROJECTS, collect=collect)
    )
    for row in report["records"]:
        if "id" not in row and row.get("class") in {
            "MultiFactorModel",
            "OnlineLearning",
            "MarkovRegime",
            "DynamicHedgeRatio",
            "MovingAverageRibbon",
            "GANPriceGeneration",
            "TWAPSignal",
            "GeneticOptimization",
            "VPINOptimized",
            "ImplementationShortfall",
        }:
            reason = {
                "MultiFactorModel": "no fills on probes (17/22/30 rejects)",
                "GANPriceGeneration": "unseeded random",
                "TWAPSignal": "step depends on final length",
                "GeneticOptimization": "optimizes on evaluation data",
                "VPINOptimized": "threshold outside signal range",
                "ImplementationShortfall": "inactive at default urgency",
            }.get(row["class"], "full sample statistic")
            row["review"] = reason
    report["counts"] = dict(Counter(r["review"] for r in report["records"]))
    repo, rev, lic, author, spdx, _ = PROJECTS[V]
    rows = registry.inspect(
        roots[V], V + "/" + repo, rev, {BASE + "strategies.py": "STRATEGIES"}, lic
    )
    existing = {identity(r): r for r in base if r.get("code")}
    prepared = {r["name"][1:]: (r, item) for r, item, _ in records(V, roots[V])}
    for row in rows:
        if row["function"] == "buy_and_hold":
            row["review"] = "benchmark"
            continue
        rec, item = prepared.pop(row["function"])
        if row["sourceSha256"] != rec["sha256"] or row["lines"] != item["sourceLines"]:
            raise ValueError("Source mismatch")
        old = existing.get(identity(item))
        if old and (old["id"] != item["id"] or old["code"] != item["code"]):
            raise ValueError("Changed published definition")
        row.update(
            id=item["id"],
            dependencies=item["sourceFiles"],
            review="published" if old else "pending",
        )
        if not old:
            candidates["entries"].append(item)
            inventory["records"].append(rec)
    if prepared:
        raise ValueError("Missing registry entry")
    inventory["counts"] = dict(Counter(r["reason"] for r in inventory["records"]))
    return (
        [
            report,
            {
                "repository": V + "/" + repo,
                "commit": rev,
                "license": spdx,
                "licenseSha256": lic,
                "author": author,
                "records": rows,
                "execution": "prior close weight -> DAILY next open, integer 5 bps",
            },
        ],
        candidates,
        inventory,
    )


if __name__ == "__main__":
    from verify_daily64 import bt

    p = argparse.ArgumentParser()
    for owner in PROJECTS:
        p.add_argument(owner, type=Path)
    p.add_argument("base", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    result = build(vars(args), bt.oss_catalog.load(args.base)["entries"])
    args.out.mkdir(exist_ok=False)
    for name, obj in zip(("repositories", "candidates", "inventory"), result, strict=True):
        (args.out / (name + ".json")).write_text(
            json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(result[0][0]["counts"], result[-1]["counts"])
