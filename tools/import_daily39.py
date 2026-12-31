"""Build reviewed daily direction position ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

import import_daily38 as prior
from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

R = prior.R
PROJECTS = {R: (*prior.PROJECTS[R][:-1], "FinlibDaily")}
FILES = {R: prior.FILES[R]}
RULES = {}
RISK = prior.RISK + "按实际成交记账，空翻多可能平空成交、开多拒单，手续费只扣一次。"
COSTS = {R: "原版按前日多空方向乘收盘收益，不扣费。"}
DISCLOSURES = {
    "VGapAndGo": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为299/166、263/205、255/118、245/125、159/71。两档演示最低权益约10000、100000，三组10万探针最低约94576。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "VLowVolAnomaly": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为416/12、374/175、230/82、229/121、184/19。两档演示最低权益约6056、79391，三组10万探针最低约13663。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "VCarryTrade": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为329/4、335/324、420/59、494/0、492/0。两档演示最低权益约8795、49768，三组10万探针最低约74905。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "VHurstExponent": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为398/24、448/127、364/228、381/23、289/174。两档演示最低权益约2660、21323，三组10万探针最低约7439。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTRIX": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/1、12/5、10/4、42/15、22/12。两档演示最低权益约9515、98411，三组10万探针最低约98706。",
    "XKlingerOscillator": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为112/19、84/33、109/38、95/42、96/45。两档演示最低权益约9196、88363，三组10万探针最低约79964。",
    "XChandeMomentumOscillator": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为38/7、28/12、42/16、48/21、49/19。两档演示最低权益约10000、100000，三组10万探针最低约94852。",
    "XDetrendedPriceOscillator": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为34/6、24/11、15/6、46/23、44/18。两档演示最低权益约10000、100000，三组10万探针最低约93189。",
    "XUlcerIndex": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为564/143、513/361、385/314、411/334、392/355。两档演示最低权益约9126、91230，三组10万探针最低约52945。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XMassIndex": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/0、2/1、16/15、7/24、6/0。两档演示最低权益约7162、72322，三组10万探针最低约38652。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "XAwesomeOscillator": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为43/5、28/13、10/5、40/19、28/11。两档演示最低权益约9530、98306，三组10万探针最低约94797。",
    "XVortexOscillator": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为27/1、16/7、18/9、46/17、56/23。两档演示最低权益约9954、99318，三组10万探针最低约99533。",
    "XOrderFlowAnalysis": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为275/35、188/184、312/84、353/35、343/53。两档演示最低权益约9731、99116，三组10万探针最低约16636。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCumulativeDelta": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为38/4、28/9、27/8、39/19、27/10。两档演示最低权益约9990、99480，三组10万探针最低约95553。",
    "XPOCValueArea": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为251/13、248/257、243/79、172/58、157/23。两档演示最低权益约10000、100000，三组10万探针最低约47985。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XAmihudIlliquidity": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为337/22、308/160、245/50、260/77、251/50。两档演示最低权益约8080、85010，三组10万探针最低约28268。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XMicroPrice": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为290/4、461/22、306/4、293/273、317/278。两档演示最低权益约420、4374，三组10万探针最低约4932。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XTickRule": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为305/24、237/210、236/121、307/38、172/69。两档演示最低权益约9465、98877，三组10万探针最低约38656。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "XCandlestickPatterns": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为24/2、12/8、81/20、54/22、91/27。两档演示最低权益约10000、100000，三组10万探针最低约86104。",
    "XMarketStructure": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为278/75、204/187、282/120、227/110、204/80。两档演示最低权益约9964、100000，三组10万探针最低约75728。部分场景拒单频繁，现金约束显著影响回放。换手频繁，成本敏感。",
    "XFlagPennant": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、7/5、0/1、6/1。两档演示最低权益约10000、100000，三组10万探针最低约99703。10万演示无成交，仅探针有成交。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "XNR7NR4": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为181/15、171/21、34/1、52/8、50/7。两档演示最低权益约9864、99580，三组10万探针最低约84207。",
    "XWMPattern": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为127/5、113/61、8/49、16/48、11/49。两档演示最低权益约9451、95970，三组10万探针最低约96147。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
}
RULES["VGapAndGo"] = (
    R,
    "forecast/src/strategies/retail/gap_and_go.py",
    "波动门槛顺势",
    "原名跳空，实际用收盘收益绝对值同时超过1%和20日标准差。",
    """s.vols.append(c/C[-2]-1 if i else float('nan'))
r=s.vols[-1]
if i<20 or abs(r)<=max(0.01,np.std(s.vols[-20:],ddof=1)):return 0
return 1 if r>0 else -1""",
)
RULES["VLowVolAnomaly"] = (
    R,
    "forecast/src/strategies/academic/low_vol_anomaly.py",
    "波动历史分位",
    "21日波动在252日内排名，低分位做多、高分位做空。",
    """s.vols.append(c/C[-2]-1 if i else float('nan'))
r=s.vols[-1]
if i<21:return 0
s.slow.append(float(np.std(s.vols[-21:],ddof=1)))
if len(s.slow)<252:return 0
a=np.array(s.slow[-252:])
p=(np.sum(a<a[-1])+(1+np.sum(a==a[-1]))/2)/252
return 1 if p<=0.33 else -1 if p>=0.67 else 0""",
)
RULES["VCarryTrade"] = (
    R,
    "forecast/src/strategies/academic/carry_trade.py",
    "平滑超额方向",
    "以252日收益减年化4%代理利差，按21日均值符号持仓。",
    """if i<252:return 0
s.slow.append(c/C[-253]-1-((1.04**(1/252))**252-1))
if i<272:return 0
r=sum(s.slow[-21:])
return 1 if r>0 else -1 if r<0 else 0""",
)
RULES["VHurstExponent"] = (
    R,
    "forecast/src/strategies/econophysics/hurst_exponent.py",
    "重标极差择向",
    "前126日重标极差回归，按持续或反转区间切换21根价格方向。",
    """if i<126:return 0
a=np.diff(np.log(C[-127:-1]))
sizes=[]
means=[]
for n in range(10,63,6):
    x=a[:125//n*n].reshape(-1,n)
    d=np.std(x,axis=1,ddof=1)
    if np.any(d>0):
        y=np.cumsum(x-np.mean(x,axis=1)[:,None],axis=1)
        sizes.append(n)
        means.append(np.mean(np.ptp(y,axis=1)[d>0]/d[d>0]))
if len(sizes)<3 or min(means)<=0:return 0
z=np.polyfit(np.log(sizes),np.log(means),1)[0]
side=1 if C[-2]>C[-22] else -1
return side if z>0.55 else -side if z<0.45 else 0""",
)
X = "iiooiioo888"
PROJECTS[X] = (
    "StocksX_V0",
    "21220e21bffb47e314da01924db0138f076b1afd",
    "3e3c6b691e303602fdadd5b679dc7ba680cdeb6c20cdbdde06ecd8140242cdb8",
    "StocksX Team",
    "MIT",
    "StocksX",
)
FILES[X] = ("LICENSE", "src/strategies/base_strategy.py", "src/analytics/strategy_scorer.py")
COSTS[X] = (
    "复现原 StrategyScorer 的日线目标（+1多、−1空、0清仓），原评分用次日收盘收益、不扣费，未调用波动仓位函数。"
)


def stock(name, path, title, note, step):
    RULES["X" + name] = (X, "src/strategies/" + path + ".py", title, note, step)


OSC = "oscillator/complete_oscillators"
ADV = "oscillator/advanced_oscillators"
MIC = "microstructure/micro_strategies"
PAT = "pattern/pattern_strategies"
BRK = "breakout/breakout_complete"
CROSS = """
p=s.prev
s.prev=x
return 1 if x>0>p else -1 if x<0<p else 0"""
stock(
    "TRIX",
    OSC,
    "三重平滑变向",
    "三重15日指数均线变化率严格过零。",
    """if not i:
    s.top=s.bottom=s.flow=c
    return 0
s.top=s.top*0.875+c*0.125
s.bottom=s.bottom*0.875+s.top*0.125
old=s.flow
s.flow=old*0.875+s.bottom*0.125
x=s.flow/old-1"""
    + CROSS,
)
stock(
    "KlingerOscillator",
    OSC,
    "振幅量能交叉",
    "按振幅与典型价格变动比较给成交量定符号，比较34/55快慢差与13日信号。",
    """price=(h+l+c)/3
a=v if h-l>abs(price-s.atr) and i else -v
s.atr=price
s.top=s.top*(1-2/35)+a*(2/35) if i else a
s.bottom=s.bottom*(1-2/56)+a*(2/56) if i else a
d=s.top-s.bottom
s.flow=s.flow*(1-1/7)+d/7
x=d-s.flow"""
    + CROSS,
)
stock(
    "ChandeMomentumOscillator",
    OSC,
    "钱德动量回穿",
    "14日净动量回穿正负50做反向。",
    """s.vols.append(c-C[-2] if i else 0)
if i<13:return 0
a=s.vols[-14:]
x=100*sum(a)/(sum(abs(t) for t in a)+1e-10)
p=s.prev
s.prev=x
return -1 if x<50<p else 1 if x>-50>p else 0""",
)
stock(
    "DetrendedPriceOscillator",
    OSC,
    "滞后均线穿越",
    "收盘穿越11日前的20日均价。",
    """if i<30:return 0
x=c-sum(C[-31:-11])/20"""
    + CROSS,
)
stock(
    "UlcerIndex",
    OSC,
    "回撤强度变向",
    "14日回撤均方根下降做多、上升做空。",
    """a=max(C[-14:])
s.vols.append(((c-a)/a*100)**2)
if i<13:return 0
x=np.sqrt(sum(s.vols[-14:])/14)
p=s.prev
s.prev=x
return 1 if x<p else -1 if x>p else 0""",
)
stock(
    "MassIndex",
    OSC,
    "振幅质量指数",
    "振幅单重与双重指数均值比的25日和低于26.5做多、高于27做空。",
    """s.top=s.top*0.8+(h-l)*0.2 if i else h-l
s.bottom=s.bottom*0.8+s.top*0.2 if i else s.top
s.vols.append(s.top/s.bottom if s.bottom else float('nan'))
if i<24:return 0
x=sum(s.vols[-25:])
return 1 if x<26.5 else -1 if x>27 else 0""",
)
stock(
    "AwesomeOscillator",
    ADV,
    "中间价动量过零",
    "日内高低中点的5日与34日均值严格交叉。",
    """s.vols.append((h+l)/2)
if i<33:return 0
x=sum(s.vols[-5:])/5-sum(s.vols[-34:])/34"""
    + CROSS,
)
stock(
    "VortexOscillator",
    ADV,
    "涡旋方向交叉",
    "跨日两向极值距离之和除以真实波幅，严格交叉触发。",
    """if not i:return 0
s.vols.append(abs(h-L[-2]))
s.slow.append(abs(l-H[-2]))
if i<14:return 0
a=sum(max(H[j],C[j-1])-min(L[j],C[j-1]) for j in range(-14,0))
x=(sum(s.vols[-14:])-sum(s.slow[-14:]))/a if a else float('nan')"""
    + CROSS,
)
stock(
    "OrderFlowAnalysis",
    MIC,
    "涨跌量压差",
    "以涨跌日成交量代理买卖压力，20日不平衡超过30%顺向。",
    """s.vols.append(v if i and c>C[-2] else -v if i and c<C[-2] else 0)
if i<19:return 0
a=s.vols[-20:]
x=sum(a)/(sum(abs(t) for t in a)+1e-10)
return 1 if x>0.3 else -1 if x< -0.3 else 0""",
)
stock(
    "CumulativeDelta",
    MIC,
    "区间量差翻转",
    "按日收盘在振幅内位置估算量差，50日累积翻转。",
    """s.vols.append(((c-l)/(h-l+1e-10)-0.5)*2*v)
if i<49:return 0
p=s.prev
s.prev=sum(s.vols[-50:])
return 1 if s.prev>0 and p<=0 else -1 if s.prev<0 and p>=0 else 0""",
)
stock(
    "POCValueArea",
    MIC,
    "量价价值区突破",
    "100日收盘量加权均值上下1.28倍价格标准差突破。",
    """s.vols.append(v)
if i<99 or not sum(s.vols[-100:]):return 0
a=np.average(C[-100:],weights=s.vols[-100:])
b=np.std(C[-100:],ddof=1)*1.28
return 1 if c>a+b else -1 if c<a-b else 0""",
)
stock(
    "AmihudIlliquidity",
    MIC,
    "流动性冲击择向",
    "单位量绝对收益60日均值相对自身60日标准化偏离一倍。",
    """if not i:return 0
s.vols.append(abs(c/C[-2]-1)/(v+1e-10))
if i<60:return 0
s.slow.append(sum(s.vols[-60:])/60)
if i<119:return 0
a=s.slow[-60:]
x=(a[-1]-np.mean(a))/(np.std(a,ddof=1)+1e-10)
return 1 if x< -1 else -1 if x>1 else 0""",
)
stock(
    "MicroPrice",
    MIC,
    "量价中枢回归",
    "收盘偏离50日收盘量加权价2%逆向。",
    """s.vols.append(v)
if i<49 or not sum(s.vols[-50:]):return 0
a=np.average(C[-50:],weights=s.vols[-50:])
return 1 if c<a*0.98 else -1 if c>a*1.02 else 0""",
)
stock(
    "TickRule",
    MIC,
    "涨跌日数主导",
    "20日涨或跌的日数超过六成顺向，日线代理、非逐笔。",
    """s.vols.append(1 if i and c>C[-2] else -1 if i and c<C[-2] else 0)
if i<19:return 0
a=s.vols[-20:]
return 1 if a.count(1)>12 else -1 if a.count(-1)>12 else 0""",
)
stock(
    "CandlestickPatterns",
    PAT,
    "实体吞没",
    "相邻两根反色且今日实体严格吞没前日，顺今日方向。",
    """if not i:return 0
return 1 if o<C[-2]<O[-2]<c else -1 if c<O[-2]<C[-2]<o else 0""",
)
stock(
    "MarketStructure",
    PAT,
    "双边极值突破",
    "日高或低破前20日边界，同日双破以空为准。",
    """if i<20:return 0
return -1 if l<min(L[-21:-1]) else 1 if h>max(H[-21:-1]) else 0""",
)
stock(
    "FlagPennant",
    BRK,
    "滞后盘整突破",
    "前10日价格通道突破需更早10日振幅低于5%。",
    """if i<19:return 0
a=min(L[-20:-10])
if (max(H[-20:-10])-a)/a>=0.05:return 0
return 1 if c>max(H[-11:-1]) else -1 if c<min(L[-11:-1]) else 0""",
)
stock(
    "NR7NR4",
    BRK,
    "非对称窄幅突破",
    "七日最窄上破昨高做多，四日最窄下破昨低做空。",
    """s.vols.append(h-l)
if i>=6 and h-l==min(s.vols[-7:]) and c>H[-2]:return 1
return -1 if i>=3 and h-l==min(s.vols[-4:]) and c<L[-2] else 0""",
)
stock(
    "WMPattern",
    BRK,
    "分段极值折返",
    "以50日分段旧突破及当日极值接近程度逆向，双触发优先多。",
    """if i<149:return 0
if l<min(L[-100:-50])*1.02 and L[-51]<min(L[-150:-100]):return 1
return -1 if h>max(H[-100:-50])*0.98 and H[-51]>max(H[-150:-100]) else 0""",
)


def records(
    owner,
    root,
    *,
    projects=PROJECTS,
    rules=RULES,
    disclosures=DISCLOSURES,
    files_by_owner=FILES,
    costs=COSTS,
):
    repo, commit, license_hash, author, license_id, framework = projects[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != license_hash
    ):
        raise ValueError("Wrong source revision or license")
    for name, (source_owner, path, title, note, step) in rules.items():
        if source_owner != owner:
            continue
        raw = blob(path)
        cls = next(
            n
            for n in ast.parse(raw).body
            if isinstance(n, ast.ClassDef)
            and n.name == name[1:] + ("Strategy" if owner == R else "")
        )
        lines = f"源文件第{cls.lineno}–{cls.end_lineno}行。"
        files = {file: digest(blob(file)) for file in (*files_by_owner[owner], path)}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            RISK + costs[owner] + lines + note + disclosures.get(name, ""),
            framework,
        )
        logic = "import numpy as np\n" + signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        strategy = f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        self.order_target_size(target=int(self.broker.getvalue()*w/c))
"""
        row.update(
            author=author,
            sourceLines=[cls.lineno, cls.end_lineno],
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}#L{cls.lineno}-L{cls.end_lineno}
# Author: {author}
# Modified for StockLab: {name}, daily streaming, next-open integer orders
{notice}

{logic}
{strategy}
""",
        )
        yield (
            {
                "owner": owner,
                "revision": commit,
                "name": name,
                "path": path,
                "sha256": digest(raw),
                "reason": "reviewed",
                "id": row["id"],
            },
            row,
            logic,
        )


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {
            "entries": [row for _, row, _ in records(owner, root) if row]
            + ([row for _, row, _ in prior.records(R, root) if row] if owner == R else [])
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
