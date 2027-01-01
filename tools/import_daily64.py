"""StocksX daily scorer classes discovered in a pinned Git snapshot."""

import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily39 as stock
import import_daily62 as prior
from daily_signal_adapter import SignalSpec
from import_daily39 import X

PROJECTS = {X: (*stock.PROJECTS[X][:-1], "StocksXClasses")}
DISCLOSURES = {
    "XTTOOpeningRange": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为519/334、466/418、537/176、519/202、515/199。两档演示最低权益约10000、100000，三组10万探针最低约74591。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XOpeningRangeBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为634/267、570/400、519/220、510/243、494/253。两档演示最低权益约10000、73000，三组10万探针最低约69764。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XSidewaysReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为91/3、75/17、114/7、102/36、79/50。两档演示最低权益约7178、74774，三组10万探针最低约34451。有场景权益不足初始资金七成，回撤风险高。",
    "XCupAndHandle": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为78/48、35/133、38/102、26/95、10/78。两档演示最低权益约9870、100000，三组10万探针最低约96590。部分场景拒单多于成交，结果受执行限制影响大。",
    "XTripleBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为58/48、34/108、38/69、15/13、6/33。两档演示最低权益约10000、100000，三组10万探针最低约96969。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "XHorizontalChannel": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为233/53、164/138、183/69、164/70、122/39。两档演示最低权益约9974、100000，三组10万探针最低约78263。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XMeanReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为91/3、75/17、114/7、102/36、79/50。两档演示最低权益约7178、74774，三组10万探针最低约34451。有场景权益不足初始资金七成，回撤风险高。",
    "XVolumeBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、24/6、30/7、20/4。两档演示最低权益约10000、100000，三组10万探针最低约90845。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "XDonchianChannel": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为233/53、164/138、183/69、164/70、122/39。两档演示最低权益约9974、100000，三组10万探针最低约78263。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XEMACross": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为26/5、20/8、12/4、40/19、37/11。两档演示最低权益约9897、98972，三组10万探针最低约91557。",
    "XMACDCross": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为214/43、150/75、78/24、42/20、63/28。两档演示最低权益约9847、98461，三组10万探针最低约88243。换手频繁，成本敏感。",
    "XAntiMartingale": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为26/4、20/7、14/2、40/18、35/11。两档演示最低权益约9897、98972，三组10万探针最低约89387。",
    "XFixedFractional": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为18/2、12/5、8/4、32/17、18/10。两档演示最低权益约9766、98977，三组10万探针最低约90972。部分样本成交稀疏。",
    "XFixedRatio": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为167/1、280/15、281/15、307/38、194/155。两档演示最低权益约255、2698，三组10万探针最低约8123。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XGoldRealRate": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为462/18、461/352、404/221、443/46、452/230。两档演示最低权益约8762、39063，三组10万探针最低约4323。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCountryRotation": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为505/114、490/386、391/309、401/350、411/339。两档演示最低权益约9949、38019，三组10万探针最低约75247。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCrossCommoditySpread": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为234/4、234/67、71/69、8/37、11/49。两档演示最低权益约7202、74947，三组10万探针最低约70450。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。",
    "XHarmonicPatterns": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为41/11、9/38、15/11、7/31、13/22。两档演示最低权益约9912、100000，三组10万探针最低约92802。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "XVolumeProfileShape": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为230/1、311/59、142/5、93/81、54/133。两档演示最低权益约1537、19345，三组10万探针最低约20884。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XSDEMeanReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为276/2、458/26、295/5、299/206、303/183。两档演示最低权益约488、5500，三组10万探针最低约6847。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XBootstrapConfidence": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为31/2、11/15、48/20、56/9、20/11。两档演示最低权益约6931、89397，三组10万探针最低约58535。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "XKalmanFilter": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为801/6、848/100、242/8、53/40、15/3。两档演示最低权益约6910、59423，三组10万探针最低约45542。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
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


A = "breakout/breakout_strategies"
B = "breakout/breakout_strategies_complete"
T = "trend/trend_complete"
R = "risk_management/risk_strategies"
M = "macro/macro_complete"
S = "statistical/stat_complete"
P = "pattern/pattern_complete"


def channel(n):
    return (
        f"weight=0 if i<{n} else 1 if c>max(H[-{n + 1}:-1]) else -1 if c<min(L[-{n + 1}:-1]) else 0"
    )


add(
    "breakout/breakout_complete",
    "TTOOpeningRange",
    "前振幅半幅越界",
    "以当日开盘加减前一日高低差的一半为界，高点突破做多、低点下破做空，双触发空优先。日终信号，不是开盘区间成交。",
    """if not i:return 0
d=(H[-2]-L[-2])*.5
weight=-1 if l<o-d else 1 if h>o+d else 0""",
)
add(
    A,
    "OpeningRangeBreakout",
    "前高低点越界",
    "当日高点高于前高做多，低点低于前低做空并优先。原评分未使用止损参数，无盘中成交。",
    "weight=0 if not i else -1 if l<L[-2] else 1 if h>H[-2] else 0",
)
add(
    A,
    "SidewaysReversion",
    "区间偏离回归",
    "20日收盘偏离均值超过两倍样本标准差加微量修正时逆向。",
    """if i<19:return 0
z=(c-np.mean(C[-20:]))/(np.std(C[-20:],ddof=1)+1e-10)
weight=1 if z< -2 else -1 if z>2 else 0""",
)
add(
    B,
    "CupAndHandle",
    "二十日收盘突破",
    "原类只判断高于此前20日最高收盘，未识别杯柄。",
    "weight=int(i>=20 and c>max(C[-21:-1]))",
)
add(
    B,
    "TripleBreakout",
    "五十日收盘突破",
    "原类仅在收盘突破前50日最高收盘时做多。",
    "weight=int(i>=50 and c>max(C[-51:-1]))",
)
add(
    B,
    "HorizontalChannel",
    "前二十日高低通道",
    "收盘高于前20日最高做多，低于最低做空。",
    channel(20),
)
add(
    B,
    "MeanReversion",
    "样本波动反转",
    "收盘在含当日20日均线两倍样本标准差轨道外反向。",
    """if i<19:return 0
m=np.mean(C[-20:])
d=2*np.std(C[-20:],ddof=1)
weight=1 if c<m-d else -1 if c>m+d else 0""",
)
add(
    B,
    "VolumeBreakout",
    "放量收盘新高低",
    "量超过含当日20日均量两倍且收盘为20日最高或最低，最低优先。",
    """s.vols.append(v)
if i<19 or v<=2*np.mean(s.vols[-20:]):return 0
weight=-1 if c==min(C[-20:]) else 1 if c==max(C[-20:]) else 0""",
)
add(T, "DonchianChannel", "唐奇安双向突破", "收盘突破前20日最高或最低，仅当根给方向。", channel(20))


def ema(f, b, macd=False, strict=False):
    return f"""s.fast=c if not i else (1-2/{f + 1})*s.fast+2/{f + 1}*c
s.base=c if not i else (1-2/{b + 1})*s.base+2/{b + 1}*c
line=s.fast-s.base
s.sig=.75*s.sig+.25*line if i and {macd} else 0
d=line-s.sig
weight=1 if d>0 and s.prev{"<" if strict else "<="}0 else -1 if d<0 and s.prev{">" if strict else ">="}0 else 0
s.prev=d"""


add(T, "EMACross", "双指数交叉", "12与26日指数均线交叉，允许前日相等。", ema(12, 26))
add(
    T,
    "MACDCross",
    "快慢差交叉",
    "8与30日指数线差穿越7日指数信号线，允许前日相等。",
    ema(8, 30, True),
)
add(
    R,
    "AntiMartingale",
    "双指数严格交叉",
    "仅12与26日指数均线严格交叉，不按连胜加仓。",
    ema(12, 26, strict=True),
)


def cross(a, b):
    return f"""if i<{b - 1}:return 0
d=np.mean(C[-{a}:])-np.mean(C[-{b}:])
weight=1 if d>0 and s.prev<0 else -1 if d<0 and s.prev>0 else 0
s.prev=d"""


add(
    R,
    "FixedFractional",
    "双均线交叉方向",
    "仅20与50日均线严格交叉，不按风险比例调仓。",
    cross(20, 50),
)
add(
    R,
    "FixedRatio",
    "简单强弱反转",
    "14日简单涨跌均值强弱低于30做多，高于70做空，不按固定比率加仓。",
    """if i<13:return 0
d=np.diff(C[-15:])
up=sum(max(x,0) for x in d)/14
dn=sum(max(-x,0) for x in d)/14
r=100-100/(1+up/(dn+1e-10))
weight=1 if r<30 else -1 if r>70 else 0""",
)
add(
    M,
    "GoldRealRate",
    "六十日价格方向",
    "只取60日收盘涨跌方向，未使用黄金或实际利率。",
    "weight=0 if i<60 else int(c>C[-61])-int(c<C[-61])",
)
add(
    "macro/macro_strategies",
    "CountryRotation",
    "十二日价格方向",
    "只取12日收盘涨跌方向，无国家排名或轮动。",
    "weight=0 if i<12 else int(c>C[-13])-int(c<C[-13])",
)
add(
    M,
    "CrossCommoditySpread",
    "偏离序列反转",
    "收盘减60日均值的差超过该差60日样本标准差两倍时逆向，单序列，无跨商品交易。",
    """if i<59:return 0
s.slow.append(c-np.mean(C[-60:]))
if len(s.slow)<60:return 0
z=s.slow[-1]/(np.std(s.slow[-60:],ddof=1)+1e-10)
weight=1 if z< -2 else -1 if z>2 else 0""",
)
add(
    P,
    "HarmonicPatterns",
    "区间比例接近",
    "最低价在含当日50日高低区间61.8%位置的上下1%内做多，不识别完整形态。",
    """if i<49:return 0
m=min(L[-50:])
level=m+.618*(max(H[-50:])-m)
weight=int(level*.99<=l<=level*1.01)""",
)
add(
    P,
    "VolumeProfileShape",
    "量加权价格带",
    "百日量加权收盘均值加减1.28倍收盘样本标准差，越界逆向。无逐价成交分布。",
    """s.vols.append(v)
if i<99 or not sum(s.vols[-100:]):return 0
m=np.average(C[-100:],weights=s.vols[-100:])
d=1.28*np.std(C[-100:],ddof=1)
weight=1 if c<m-d else -1 if c>m+d else 0""",
)
add(
    S,
    "SDEMeanReversion",
    "六十日偏离回归",
    "偏离60日均线超过2%逆向，不估计随机微分方程。",
    """if i<59:return 0
m=np.mean(C[-60:])
d=(c-m)/m
weight=1 if d<-.02 else -1 if d>.02 else 0""",
)
add(
    S,
    "BootstrapConfidence",
    "收益带反转",
    "当日简单收益在60日均值加减1.96倍样本标准差外逆向，不做重采样。",
    """if not i:return 0
s.slow.append(c/C[-2]-1)
if i<60:return 0
m=np.mean(s.slow[-60:])
d=1.96*np.std(s.slow[-60:],ddof=1)
weight=1 if s.slow[-1]<m-d else -1 if s.slow[-1]>m+d else 0""",
)
add(
    "statistical/stat_strategies",
    "KalmanFilter",
    "慢指数偏离",
    "固定增益0.00001除以0.10001的指数均值，上下偏离2%逆向，不更新滤波协方差。",
    """a=.00001/(.00001+.1)
s.prev=c if not i else (1-a)*s.prev+a*c
weight=1 if c<s.prev*.98 else -1 if c>s.prev*1.02 else 0""",
)


def records(owner, root):
    for rec, row, logic in stock.records(
        owner, root, projects=PROJECTS, rules=RULES, disclosures=DISCLOSURES
    ):
        row["sourceClass"] = rec["name"][1:]
        row["note"] += "上游评分方向仅对本根有效，实际仓位可能持续偏离，允许同类上游记录。"
        yield rec, row, logic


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
