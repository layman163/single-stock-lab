"""StocksX score-path daily targets, second reviewed group."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import import_daily39 as prior
from import_daily39 import X

PROJECTS = {X: (*prior.PROJECTS[X][:-1], "StocksXDaily")}
DISCLOSURES = {
    "XInsideBarBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为132/11、80/45、179/58、133/71、132/54。两档演示最低权益约10000、100000，三组10万探针最低约91792。",
    "XDualThrustBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为50/15、48/16、81/14、56/19、75/30。两档演示最低权益约10000、100000，三组10万探针最低约94997。",
    "XPivotBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为571/257、492/418、362/182、406/200、361/176。两档演示最低权益约10000、83156，三组10万探针最低约88169。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XBollingerSqueeze": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、4/0、0/0、2/0。两档演示最低权益约10000、100000，三组10万探针最低约99010。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "XFibonacciBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为366/119、289/241、301/90、267/245、303/221。两档演示最低权益约10000、100000，三组10万探针最低约65930。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTripleTopBottom": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为303/5、318/50、323/33、201/20、210/20。两档演示最低权益约10000、100000，三组10万探针最低约31662。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XDiamondPattern": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为66/20、49/79、126/50、45/13、122/19。两档演示最低权益约9830、98393，三组10万探针最低约92122。部分场景拒单多于成交，结果受执行限制影响大。",
    "XElliottWave": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为174/31、170/136、118/121、274/25、162/131。两档演示最低权益约7586、65279，三组10万探针最低约12863。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XWyckoffMethod": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为105/15、79/34、119/39、35/30、58/35。两档演示最低权益约10000、98315，三组10万探针最低约67401。部分场景拒单频繁，现金约束显著影响回放。有场景权益不足初始资金七成，回撤风险高。",
    "XMarketMaking": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为228/15、176/41、143/28、136/21、163/35。两档演示最低权益约5229、62991，三组10万探针最低约60944。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XFlashCrashDetection": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、0/0、0/2、2/8。两档演示最低权益约10000、100000，三组10万探针最低约98279。10万演示无成交，仅探针有成交。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "XPOVStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、54/17、50/23、44/19。两档演示最低权益约10000、100000，三组10万探针最低约98157。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "XImplementationShortfallEnhanced": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为4/4、6/246、218/125、167/190、190/147。两档演示最低权益约7650、88817，三组10万探针最低约26428。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XBollingerPercentB": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为113/5、100/26、135/19、133/34、99/64。两档演示最低权益约8285、81602，三组10万探针最低约21617。有场景权益不足初始资金七成，回撤风险高。",
    "XARFIMA": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为168/10、180/49、170/38、242/22、116/34。两档演示最低权益约442、7474，三组10万探针最低约3956。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCopulaDependence": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为869/0、935/0、260/65、670/0、215/31。两档演示最低权益约5962、59430，三组10万探针最低约71048。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCointegrationPair": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为234/4、234/67、71/69、8/37、11/49。两档演示最低权益约7202、74947，三组10万探针最低约70450。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。",
    "XChangePointDetection": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为555/337、496/450、416/299、388/325、377/334。两档演示最低权益约10000、80636，三组10万探针最低约55752。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCCI": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为122/14、80/35、79/25、52/21、60/31。两档演示最低权益约10000、100000，三组10万探针最低约67845。有场景权益不足初始资金七成，回撤风险高。",
    "XZLEMA": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为214/41、150/73、176/70、59/28、128/54。两档演示最低权益约10000、100000，三组10万探针最低约62939。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTillsonT3": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为534/114、462/427、406/243、415/271、423/273。两档演示最低权益约10000、95139，三组10万探针最低约66496。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XADXStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为534/88、513/323、398/266、398/353、367/191。两档演示最低权益约10000、45293，三组10万探针最低约50845。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {}


def stock(name, path, title, note, step):
    RULES["X" + name] = (X, "src/strategies/" + path + ".py", title, note, step)


B = "breakout/breakout_strategies"
P = "pattern/pattern_complete"
E = "execution/execution_final"
T = "trend/trend_complete"
A = "trend/advanced_trend_strategies"
S = "statistical/stat_complete"
D = "statistical/stat_strategies"
stock(
    "InsideBarBreakout",
    "breakout/breakout_final",
    "内包线区间突破",
    "近三日含内包线，收盘突破此前三日内包线的极值。",
    """s.vols.append(bool(i and h<H[-2] and l>L[-2]))
if i<2 or not any(s.vols[-3:]):return 0
a=[j for j in range(max(1,i-3),i) if s.vols[j]]
if not a:return 0
return 1 if c>max(H[j] for j in a) else -1 if c<min(L[j] for j in a) else 0""",
)
stock(
    "DualThrustBreakout",
    B,
    "昨收振幅突破",
    "日收盘变动超含当日四根高低区间一半，顺向。",
    """if i<3:return 0
a=(max(H[-4:])-min(L[-4:]))/2
return 1 if c>C[-2]+a else -1 if c<C[-2]-a else 0""",
)
stock(
    "PivotBreakout",
    B,
    "枢轴双向突破",
    "昨日典型价两倍减昨低或昨高，今日高低相对昨日极值穿越对应门槛。",
    """if not i:return 0
p=2*((H[-2]+L[-2]+C[-2])/3)
return -1 if l<p-H[-2]<=L[-2] else 1 if h>p-L[-2]>=H[-2] else 0""",
)
stock(
    "BollingerSqueeze",
    B,
    "带宽扩张首日突破",
    "20日双倍样本标准差带宽从不足5%扩大到至少5%，同日收盘破带顺势。三组探针仅出现空向信号，多向分支未触发。",
    """if i<19:return 0
a=np.mean(C[-20:])
b=np.std(C[-20:],ddof=1)*2
was=s.active
s.active=(a+b-(a-b))/a<0.05
if not was or s.active:return 0
return 1 if c>a+b else -1 if c<a-b else 0""",
)
stock(
    "FibonacciBreakout",
    B,
    "区间回撤与日实体",
    "当日低点触及50日区间自下61.8%且收阳做多，反向用高点和阴线。",
    """if i<49:return 0
a=max(H[-50:])
b=min(L[-50:])
return 1 if l<=b+0.618*(a-b) and c>o else -1 if h>=a-0.618*(a-b) and c<o else 0""",
)
stock(
    "TripleTopBottom",
    B,
    "远期通道越界",
    "当日收盘越过截至50日前的50日高低界顺势，不识别三重顶底。",
    """if i<99:return 0
return 1 if c>max(H[-100:-50]) else -1 if c<min(L[-100:-50]) else 0""",
)
stock(
    "DiamondPattern",
    P,
    "振幅收缩后破位",
    "40日前的20日平均振幅低于当时40日均值，再按今日高低突破前40日极值，双破优先空。",
    """s.vols.append(h-l)
if i>=19:s.slow.append(sum(s.vols[-20:])/20)
if i<98 or s.slow[-41]>=sum(s.slow[-80:-40])/40:return 0
return -1 if l<min(L[-41:-1]) else 1 if h>max(H[-41:-1]) else 0""",
)
stock(
    "ElliottWave",
    P,
    "分段动量衰减",
    "20日涨超10%做多，20日前满足而当前不足5%做空。仅为收益门槛。",
    """if i<20:return 0
x=c/C[-21]-1
return 1 if x>0.1 else -1 if x<0.05 and i>=40 and C[-21]/C[-41]-1>0.1 else 0""",
)
stock(
    "WyckoffMethod",
    P,
    "越界收回",
    "极值刺穿前50日边界且收回时逆向，同时满足优先空。",
    """if i<50:return 0
return -1 if h>max(H[-51:-1])>c else 1 if l<min(L[-51:-1])<c else 0""",
)
stock(
    "MarketMaking",
    "execution/execution_strategies",
    "日中点邻域",
    "用日高低中点上下0.05%构造参考价，收盘相距不足0.1%触发，重叠优先空。无真实报价、挂单或做市模拟。",
    """a=(h+l)/2
b=a*0.9995
d=a*1.0005
return -1 if abs(c-d)/d<0.001 else 1 if abs(c-b)/b<0.001 else 0""",
)
stock(
    "FlashCrashDetection",
    "execution/execution_complete",
    "急跌及次日反弹",
    "单日跌超5%做多，次日反弹超2%做空，无盘中检测。三组探针仅出现多向信号，次日反弹分支未触发。",
    """if not i:return 0
x=c/C[-2]-1
return 1 if x< -0.05 else -1 if x>0.02 and i>=2 and C[-2]/C[-3]-1< -0.05 else 0""",
)
stock(
    "POVStrategy",
    E,
    "相对量能确认趋势",
    "日量超20日均量1.5倍且收盘偏离20日均价超1%，顺向。未使用参与率或拆单。",
    """s.vols.append(v)
if i<19 or v<=np.mean(s.vols[-20:])*1.5:return 0
x=c/np.mean(C[-20:])-1
return 1 if x>0.01 else -1 if x< -0.01 else 0""",
)
stock(
    "ImplementationShortfallEnhanced",
    E,
    "量能动量波动评分",
    "5日动量、日量相对20日均量、20日波动在60日内排名加权，超正负0.1顺向。无真实执行缺口测量。10万演示仅成交6笔、拒单246次。",
    """s.vols.append(v)
if i<20:return 0
a=np.array(C[-21:])
s.slow.append(np.std(a[1:]/a[:-1]-1,ddof=1))
if i<79 or not sum(s.vols[-20:]):return 0
z=np.array(s.slow[-60:])
p=(sum(z<z[-1])+(1+sum(z==z[-1]))/2)/60
x=(c/C[-6]-1)*0.5+v/np.mean(s.vols[-20:])*0.7-p*0.3
return 1 if x>0.1 else -1 if x< -0.1 else 0""",
)
stock(
    "BollingerPercentB",
    "oscillator/final_oscillators",
    "带外反转与回穿",
    "收盘在20日双倍标准差带外逆向，并在重新穿回当日延续原方向，按原赋值次序处理。",
    """if i<19:return 0
a=np.mean(C[-20:])
b=np.std(C[-20:],ddof=1)*2
x=(c-(a-b))/(a+b-(a-b)+1e-10)
p=s.prev
s.prev=x
return -1 if x<1<p else 1 if x>0>p else -1 if x>1 else 1 if x<0 else 0""",
)
stock(
    "ARFIMA",
    S,
    "幂律滞后收益",
    "按距窗口起点的序号负1.3次幂加权60日收益，最早权重最大，超正负1%顺向。无模型拟合。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<60:return 0
a=np.array([(j+1)**(-1.3) for j in range(60)])
x=np.dot(s.vols[-60:],a/a.sum())
return 1 if x>0.01 else -1 if x< -0.01 else 0""",
)
stock(
    "CopulaDependence",
    S,
    "收益自相关反向",
    "60日收益一阶自相关低于负0.1做多、高于0.1做空，无多资产联合建模。每日重定股数，成交数包含同方向调仓。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<60:return 0
a=s.vols[-60:]
if min(a[:-1])==max(a[:-1]) or min(a[1:])==max(a[1:]):return 0
x=np.corrcoef(a[1:],a[:-1])[0,1]
return 1 if x< -0.1 else -1 if x>0.1 else 0""",
)

stock(
    "CointegrationPair",
    D,
    "单股价格残差回归",
    "收盘减60日均价所得残差除以残差自身60日标准差，超两倍逆向。原版只读单列，无配对或协整检验。",
    """if i<59:return 0
s.vols.append(c-np.mean(C[-60:]))
if i<118:return 0
x=s.vols[-1]/(np.std(s.vols[-60:],ddof=1)+1e-10)
return 1 if x< -2 else -1 if x>2 else 0""",
)
stock(
    "ChangePointDetection",
    D,
    "标准化累积差分",
    "50日收益标准分累计值的单日变化超正负0.05顺向。",
    """if not i:return 0
s.vols.append(c/C[-2]-1)
if i<50:return 0
a=s.vols[-50:]
p=s.flow
s.flow+=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
if i==50:return 0
return 1 if s.flow-p>0.05 else -1 if p-s.flow>0.05 else 0""",
)
stock(
    "CCI",
    A,
    "商品通道回穿",
    "典型价对20日均值的偏离按平均绝对离差缩放，向上穿负100做多、向下穿100做空。",
    """s.vols.append((h+l+c)/3)
if i<19:return 0
a=np.array(s.vols[-20:])
b=a-np.mean(a)
d=np.mean(abs(b))*0.015
x=b[-1]/d if d else float('nan')
p=s.prev
s.prev=x
return -1 if x<100<p else 1 if x> -100>p else 0""",
)
stock(
    "ZLEMA",
    A,
    "滞后校正交叉",
    "收盘与两倍收盘减10日前价格的21日指数均线严格交叉。",
    """if i<10:return 0
a=2*c-C[-11]
s.flow=s.flow*(1-1/11)+a/11 if i>10 else a
p=s.prev
s.prev=c-s.flow
return 1 if s.prev>0>p else -1 if s.prev<0<p else 0""",
)
stock(
    "TillsonT3",
    A,
    "平滑斜率共振",
    "按原版四层14日指数平滑组合，线向上且价格在线上做多，反向做空。",
    """a=c
if not i:s.vols=[c]*4
for j in range(4):
    a=s.vols[j]*(1-2/15)+a*(2/15) if i else c
    s.vols[j]=a
a,b,d,e=s.vols
x=0.7*(2*a-2*b+d)+(1-0.7)*(2*b-2*d+e)
p=s.prev
s.prev=x
return 1 if c>x>p else -1 if c<x<p else 0""",
)
stock(
    "ADXStrategy",
    T,
    "方向强度门控",
    "高点上移与低点下移各自取正值按14日指数平滑，ADX高于25时按较强方向。",
    """if not i:return 0
a=max(0,h-H[-2])
b=max(0,L[-2]-l)
s.top=s.top*(1-2/15)+a*(2/15) if i>1 else a
s.bottom=s.bottom*(1-2/15)+b*(2/15) if i>1 else b
if not s.top+s.bottom:return 0
x=100*abs(s.top-s.bottom)/(s.top+s.bottom)
s.flow=s.flow*(1-2/15)+x*(2/15) if s.active else x
s.active=True
if s.flow<=25:return 0
return 1 if s.top>s.bottom else -1 if s.top<s.bottom else 0""",
)


def records(owner, root):
    return prior.records(owner, root, projects=PROJECTS, rules=RULES, disclosures=DISCLOSURES)


def importer(owner):
    base = prior.importer(owner)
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
