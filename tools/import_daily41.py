"""StocksX score-path daily targets, third reviewed group."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import import_daily39 as prior
import import_daily40 as previous
from import_daily39 import X

PROJECTS = {X: (*prior.PROJECTS[X][:-1], "StocksXRules")}
DISCLOSURES = {
    "XDoubleThrust": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为503/269、428/379、272/120、324/193、291/104。两档演示最低权益约10000、100000，三组10万探针最低约57283。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XPivotPointBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为208/45、152/73、297/88、272/97、263/106。两档演示最低权益约10000、100000，三组10万探针最低约85423。换手频繁，成本敏感。",
    "XFibonacciRetracement": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/5、9/14、8/8、10/18、13/16。两档演示最低权益约10000、100000，三组10万探针最低约93422。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "XLevel2Analysis": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为496/61、313/176、311/113、287/137、280/132。两档演示最低权益约5717、78080，三组10万探针最低约52307。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XSeasonalStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为403/4、444/69、335/177、336/142、347/69。两档演示最低权益约4777、60050，三组10万探针最低约62752。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XYieldCurve": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为440/11、434/407、383/179、377/18、344/23。两档演示最低权益约9223、95881，三组10万探针最低约2433。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XVIXTrading": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、62/0、278/1、389/0。两档演示最低权益约10000、100000，三组10万探针最低约53459。10万演示无成交，仅探针有成交。部分样本成交稀疏。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCreditSpread": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为149/13、139/71、162/72、137/45、82/28。两档演示最低权益约5837、37923，三组10万探针最低约25470。有场景权益不足初始资金七成，回撤风险高。",
    "XKellyCriterion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为26/10、20/133、11/53、36/35、6/95。两档演示最低权益约8735、98393，三组10万探针最低约41628。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "XParabolicSAR": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为270/55、211/99、140/74、128/67、166/98。两档演示最低权益约9958、68343，三组10万探针最低约71698。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XHullMA": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为206/43、146/73、192/65、83/33、142/62。两档演示最低权益约10000、100000，三组10万探针最低约72642。换手频繁，成本敏感。",
    "XTEMA": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为218/40、152/73、152/61、72/27、109/52。两档演示最低权益约10000、100000，三组10万探针最低约86932。换手频繁，成本敏感。",
    "XStochasticRSI": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为74/6、50/18、127/39、45/18、105/40。两档演示最低权益约10000、100000，三组10万探针最低约87477。",
    "XCustomOscillator": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为247/21、192/104、196/18、262/29、124/122。两档演示最低权益约9887、99338，三组10万探针最低约6403。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTransformerPredict": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为484/109、470/386、392/264、441/76、372/334。两档演示最低权益约9460、30990，三组10万探针最低约22578。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XEnsembleVoting": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为238/13、266/76、193/4、0/15、35/45。两档演示最低权益约3046、43968，三组10万探针最低约13157。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTransferLearning": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为173/5、183/44、223/42、221/25、103/63。两档演示最低权益约2831、38849，三组10万探针最低约7417。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XContrastiveLearning": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为328/177、71/453、88/6、62/101、46/6。两档演示最低权益约8860、99448，三组10万探针最低约91597。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。",
    "XLSTMPredictor": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为307/81、223/202、224/111、282/189、184/74。两档演示最低权益约9729、100000，三组10万探针最低约80862。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XEnsembleVotingFinal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、39/4、134/29、56/29。两档演示最低权益约10000、100000，三组10万探针最低约30081。10万演示无成交，仅探针有成交。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "XGraphNeuralNetwork": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为228/19、154/56、64/7、34/11、48/11。两档演示最低权益约8961、94375，三组10万探针最低约86080。换手频繁，成本敏感。",
}
RULES = {}


def stock(name, path, title, note, step):
    RULES["X" + name] = (X, "src/strategies/" + path + ".py", title, note, step)


B = "breakout/breakout_strategies_complete"
M = "macro/macro_strategies"
F = "ai_ml/ai_final"
A = "ai_ml/ai_complete"
HULL = "trend/hull_ma_strategy"
RSI = """s.vols.append(c-C[-2] if i else 0)
a=s.vols[-14:]
u=sum(max(x,0) for x in a)/14
d=sum(max(-x,0) for x in a)/14
r=(100-100/(1+u/d) if d else 100 if u else float('nan')) if i>=13 else float('nan')
"""
CROSS = """
p=s.prev
s.prev=x
return 1 if x>0>p else -1 if x<0<p else 0"""
stock(
    "DoubleThrust",
    B,
    "连阳连阴收盘极值",
    "连续两根同色且收盘等于五日最高或最低收盘，顺势。",
    """if i<4:return 0
return 1 if c>o and C[-2]>O[-2] and c==max(C[-5:]) else -1 if c<o and C[-2]<O[-2] and c==min(C[-5:]) else 0""",
)
stock(
    "PivotPointBreakout",
    B,
    "收盘交叉移动枢轴",
    "今昨收盘分别与前一日高低收算出的第一阻力、支撑比较，严格穿越。",
    """if not i:return 0
p=2*((H[-2]+L[-2]+C[-2])/3)
a=s.top
b=s.bottom
s.top=p-L[-2]
s.bottom=p-H[-2]
return 1 if c>s.top and C[-2]<a else -1 if c<s.bottom and C[-2]>b else 0""",
)
stock(
    "FibonacciRetracement",
    B,
    "回撤位邻近回升",
    "收盘上涨且距50日高低区间自下61.8%位不足收盘的1%时做多，否则清仓。",
    """if i<49:return 0
a=min(L[-50:])
return int(c>C[-2] and abs(c-(a+0.618*(max(H[-50:])-a)))/c<0.01)""",
)
stock(
    "Level2Analysis",
    "microstructure/micro_strategies",
    "日振幅比例分位",
    "日高低差除以收盘，低于20日两成分位做多、高于八成做空。原版不读盘口、逐笔或二档报价。",
    """s.vols.append((h-l)/c)
if i<19:return 0
a,b=np.quantile(s.vols[-20:],[0.2,0.8])
return 1 if s.vols[-1]<a else -1 if s.vols[-1]>b else 0""",
)
stock(
    "SeasonalStrategy",
    M,
    "日历月份切换",
    "按交易日月份，1、4、11、12月多，5至9月空，其他月清仓。",
    """return 1 if day.month in (1,4,11,12) else -1 if 5<=day.month<=9 else 0""",
)
stock(
    "YieldCurve",
    M,
    "双均价相对差",
    "10日与50日收盘均价相对差超过正负2%顺向。原版不使用利率曲线。",
    """if i<49:return 0
b=np.mean(C[-50:])
x=(np.mean(C[-10:])-b)/b
return 1 if x>0.02 else -1 if x< -0.02 else 0""",
)
stock(
    "VIXTrading",
    M,
    "实现波动双门槛",
    "20日收益样本标准差年化低于15%多、高于30%空。原版无外部波动率指数。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<20:return 0
x=np.std(s.vols[-20:],ddof=1)*np.sqrt(252)*100
return 1 if x<15 else -1 if x>30 else 0""",
)
stock(
    "CreditSpread",
    "macro/macro_complete",
    "波动偏离反向",
    "60日收益波动相对自身60日均值标准化，超正负1.5反向。未用信用市场数据。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<60:return 0
s.slow.append(np.std(s.vols[-60:],ddof=1))
if i<119:return 0
a=s.slow[-60:]
x=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if x< -1.5 else -1 if x>1.5 else 0""",
)
stock(
    "KellyCriterion",
    "risk_management/risk_strategies",
    "涨跌盈亏比过滤",
    "60日上涨次数除61，结合正负均幅算凯利值。超过0.1取多头目标，原评分未用凯利比例定股。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<60:return 0
a=[x for x in s.vols[-60:] if x>0]
b=[-x for x in s.vols[-60:] if x<0]
p=len(a)/61
ratio=(np.mean(a) if a else 0)/((np.mean(b) if b else 0)+1e-10)
return int(min(0.25,max(0,p-(1-p)/(ratio+1e-10)))>0.1)""",
)
stock(
    "ParabolicSAR",
    "trend/trend_complete",
    "抛物转向脉冲",
    "起始向上，初值首低，加速0.02至0.2，触及即反向。保留原递推不重置线值，只在翻向日给目标。",
    """if not i:
    s.side=1
    s.prev=l
    s.top=h
    s.flow=0.02
    return 0
s.prev+=s.flow*(s.top-s.prev)
if (s.side==1 and l<=s.prev) or (s.side<0 and h>=s.prev):
    s.side=-s.side
    s.top=h if s.side==1 else l
    s.flow=0.02
    return s.side
if (s.side==1 and h>s.top) or (s.side<0 and l<s.top):
    s.top=h if s.side==1 else l
    s.flow=min(0.2,s.flow+0.02)
return 0""",
)
stock(
    "HullMA",
    HULL,
    "赫尔加权交叉",
    "10日与20日线性加权均价组合再取4日加权均价，收盘严格交叉。",
    """if i<19:return 0
s.vols.append(2*np.dot(C[-10:],np.arange(1,11))/55-np.dot(C[-20:],np.arange(1,21))/210)
if i<22:return 0
x=c-np.dot(s.vols[-4:],np.arange(1,5))/10"""
    + CROSS,
)
stock(
    "TEMA",
    HULL,
    "三层指数消滞交叉",
    "收盘严格穿越21日三层指数均值按3、−3、1合成的线。",
    """a=2/22
s.top=s.top*(1-a)+a*c if i else c
s.bottom=s.bottom*(1-a)+a*s.top if i else c
s.flow=s.flow*(1-a)+a*s.bottom if i else c
x=c-(3*s.top-3*s.bottom+s.flow)"""
    + CROSS,
)
stock(
    "StochasticRSI",
    "oscillator/advanced_oscillators",
    "相对强弱区间回穿",
    "14日简单涨跌均幅RSI再按14日极差归一化，上穿0.2多、下穿0.8空。",
    RSI
    + """s.slow.append(r)
if i<26:return 0
a=s.slow[-14:]
lo=np.min(a)
hi=np.max(a)
x=(r-lo)/(hi-lo) if hi>lo else float('nan')
p=s.prev
s.prev=x
return -1 if x<0.8<p else 1 if x>0.2>p else 0""",
)
stock(
    "CustomOscillator",
    "oscillator/final_oscillators",
    "三振荡合成",
    "简单RSI、九日区间位置三日均值和按20日最大绝对柱归一的MACD柱等权，低于20多、高于80空。",
    RSI
    + """s.top=s.top*(1-2/13)+c*(2/13) if i else c
s.bottom=s.bottom*(1-2/27)+c*(2/27) if i else c
m=s.top-s.bottom
s.flow=s.flow*0.8+m*0.2
s.slow.append(abs(m-s.flow))
if i<19:return 0
k=0
for j in range(i-2,i+1):
    a=min(L[j-8:j+1])
    k+=100*(C[j]-a)/(max(H[j-8:j+1])-a+1e-10)
x=(r/100+k/3/100+(0.5+0.5*(m-s.flow)/(max(s.slow[-20:])+1e-10)))/3*100
return 1 if x<20 else -1 if x>80 else 0""",
)
stock(
    "TransformerPredict",
    A,
    "多尺度均价斜率",
    "10、30、60日均价按1:2:1合成，看单日斜率方向。原实现无神经网络。",
    """if i<59:return 0
p=s.prev
s.prev=(np.mean(C[-10:])+2*np.mean(C[-30:])+np.mean(C[-60:]))/4
return 1 if s.prev>p else -1 if s.prev<p else 0""",
)
stock(
    "EnsembleVoting",
    A,
    "五周期强弱投票",
    "20至40日每隔5日的简单RSI，低于30投多、高于70投空，净票绝对值超过3。原版无训练。",
    """s.vols.append(c-C[-2] if i else 0)
votes=0
for n in (20,25,30,35,40):
    if i+1<n:continue
    a=s.vols[-n:]
    u=sum(max(t,0) for t in a)/n
    d=sum(max(-t,0) for t in a)/n
    r=100-100/(1+u/(d+1e-10))
    votes+=1 if r<30 else -1 if r>70 else 0
return 1 if votes>3 else -1 if votes< -3 else 0""",
)
stock(
    "TransferLearning",
    F,
    "价格偏离与强弱共振",
    "20日价格标准分低于−1.5且RSI低于30做多，高于1.5且RSI高于70做空。无跨市场训练。",
    RSI
    + """if i<19:return 0
a=C[-20:]
d=np.std(a,ddof=1)
if not d:return 0
x=(c-np.mean(a))/d
return 1 if x< -1.5 and r<30 else -1 if x>1.5 and r>70 else 0""",
)
stock(
    "ContrastiveLearning",
    F,
    "序列相关与波动转折",
    "20日收益与滞后一日收益相关超过0.3且波动收缩做多，低于−0.3且波动扩大做空。无模型训练。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<21:return 0
a=s.vols[-21:]
u=np.std(a[1:],ddof=1)
d=np.std(a[:-1],ddof=1)
if not u or not d:return 0
x=np.corrcoef(a[1:],a[:-1])[0,1]
return 1 if x>0.3 and u<d else -1 if x< -0.3 and u>d else 0""",
)
stock(
    "LSTMPredictor",
    F,
    "加权均价偏离",
    "5、10、20日收盘相对均价偏离按1、0.5、0.25加总，超正负5%顺向。原版无网络，量比未参加判断。",
    """if i<19:return 0
x=0
for n,w in ((5,1),(10,0.5),(20,0.25)):
    a=np.mean(C[-n:])
    x+=w*(c-a)/a
return 1 if x>0.05 else -1 if x< -0.05 else 0""",
)

stock(
    "EnsembleVotingFinal",
    F,
    "多因子净票门槛",
    "均线方向、RSI、带外逆向、放量涨跌及价格标准分净票至少三票。带外与标准分按原版重复投票，无模型训练。",
    RSI
    + """s.slow.append(v)
if i<19:return 0
a=np.mean(C[-20:])
b=np.std(C[-20:],ddof=1)
votes=1 if r<30 else -1 if r>70 else 0
if i>=49:
    z=np.mean(C[-50:])
    votes+=1 if a>z else -1 if a<z else 0
votes+=1 if c<a-2*b else -1 if c>a+2*b else 0
if v>np.mean(s.slow[-20:]):votes+=1 if c>C[-2] else -1 if c<C[-2] else 0
if b:
    x=(c-a)/b
    votes+=1 if x< -2 else -1 if x>2 else 0
return 1 if votes>=3 else -1 if votes<=-3 else 0""",
)
stock(
    "GraphNeuralNetwork",
    "ai_ml/ai_strategies",
    "短长自相关交叉",
    "30与60日收益一阶自相关交叉，60日收益之和同向才触发。无资产图或神经网络。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<60:return 0
x=[]
for n in (30,60):
    a=s.vols[-n:]
    x.append(np.corrcoef(a[1:],a[:-1])[0,1] if min(a[1:])<max(a[1:]) and min(a[:-1])<max(a[:-1]) else float('nan'))
p=s.prev
s.prev=x[0]-x[1]
return 1 if s.prev>0 and p<=0 and sum(a)>0 else -1 if s.prev<0 and p>=0 and sum(a)<0 else 0""",
)


def records(owner, root):
    return prior.records(owner, root, projects=PROJECTS, rules=RULES, disclosures=DISCLOSURES)


def importer(owner):
    base = previous.importer(owner)
    return SimpleNamespace(
        REPO=base.REPO,
        COMMIT=base.COMMIT,
        collect=lambda root: {
            "entries": base.collect(root)["entries"] + [row for _, row, _ in records(owner, root)]
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args()
    items = list(records(X, args.root))
    if len(items) != len(RULES) or len({r["id"] for r, _, _ in items}) != len(RULES):
        raise ValueError("Missing or duplicate")
    args.output.write_text(
        json.dumps({"entries": [row for _, row, _ in items]}, ensure_ascii=False)
    )
    args.inventory.write_text(
        json.dumps(
            {"records": [r for r, _, _ in items], "counts": {"reviewed": len(items)}}, indent=2
        )
    )
