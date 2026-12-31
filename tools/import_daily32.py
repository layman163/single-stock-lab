"""Build reviewed daily direction position ports from immutable source objects."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

OWNER = "riversxiao"
PROJECTS = {
    OWNER: (
        "portforlio_construction",
        "131a9e82b52dfb1f9d1ce009de819b87330de7ed",
        "bc99d5749cb34e3a98943a3f6a9cc9c4c9e0ea98b0957fe4a1323052017ab4df",
        "Wenhao Xiao",
        "MIT",
        "Xiao",
    )
}
ROOT = "src/quant_portfolio/"
FILES = {
    OWNER: (
        "LICENSE",
        ROOT + "strategies/base.py",
        ROOT + "backtesting/metrics.py",
        ROOT + "backtesting/engine.py",
    )
}
RISK = "标准化研究回放。原版按收盘收益、换仓佣金0.1%和滑点0.05%计算。平台将每日方向映射为正负一股或空仓，次开成交、单边0.05%。原成本及收益不可直接比较。不模拟滑点、借券和强平，资金不足可拒单并偏离目标，不代表可投资业绩。"
DISCLOSURES = {
    "VolMomentum": "两档演示均无成交，合成趋势、周期、冲击情景分别成交110、116、89笔。",
    "PivotPoints": "合成行情换手频繁，结果对成本敏感。",
    "VolBreakout": "合成行情换手频繁，结果对成本敏感。",
}


def rule(path, title, note, step):
    return OWNER, ROOT + "strategies/" + path + ".py", title, note, step


TR = """
s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
"""
VOL = """
if not i:
    return 0
s.vols.append(c/C[-2]-1)
if i<20:
    return 0
a=s.vols[-20:]
m=sum(a)/20
vol=(sum((x-m)**2 for x in a)/19)**.5
s.slow.append(vol)
"""
RULES = {
    "ElderRay": rule(
        "technical/elder_ray",
        "多空力量区间",
        "高低价相对EMA13衡量多空力量，容差为收盘的1%。两侧同时满足时保留上游后写的空头。",
        """
s.flow=c if not i else (1-1/7)*s.flow+1/7*c
bull,bear=h-s.flow,l-s.flow
if bear<0 and bull<.01*c:
    return -1
return int(bull>0 and bear>-.01*c)
""",
    ),
    "ChaikinOscillator": rule(
        "technical/chaikin_oscillator",
        "累积派发快慢差",
        "按收盘在振幅内的位置累计带符号成交量，按累计线3日和10日指数均线差定方向。",
        """
s.flow+=((c-l)-(h-c))/(h-l+1e-10)*v
s.top=s.flow if not i else .5*s.top+.5*s.flow
s.bottom=s.flow if not i else (1-2/11)*s.bottom+2/11*s.flow
return int(s.top>s.bottom)-int(s.top<s.bottom)
""",
    ),
    "FibonacciRetracement": rule(
        "technical/fibonacci_retracement",
        "区间两翼反转",
        "50日高低区间内，回撤超过61.8%做多，不足38.2%做空，区间极值及中部空仓。",
        """
if i<49:
    return 0
hi,lo=max(H[-50:]),min(L[-50:])
return int(lo<c<hi-.618*(hi-lo))-int(hi-.382*(hi-lo)<c<hi)
""",
    ),
    "ForceIndex": rule(
        "technical/force_index",
        "价差量能方向",
        "每日收盘差乘成交量，13日指数平滑后按正负持仓。",
        """
if not i:
    return 0
x=(c-C[-2])*v
s.flow=x if i==1 else (1-1/7)*s.flow+1/7*x
return int(s.flow>0)-int(s.flow<0)
""",
    ),
    "PivotPoints": rule(
        "technical/pivot_points",
        "前日枢轴内带",
        "前日典型价至第一阻力区间做多，第一支撑至典型价做空，越界或触线空仓。",
        """
if not i:
    return 0
p=(H[-2]+L[-2]+C[-2])/3
return int(p<c<2*p-L[-2])-int(2*p-H[-2]<c<p)
""",
    ),
    "TRIXStrategy": rule(
        "technical/trix_strategy",
        "三重平滑增速",
        "三重EMA15的单日百分比变化与其EMA9比较，逐日取相对方向。",
        """
if not i:
    s.flow=s.top=s.bottom=c
    return 0
s.flow=.875*s.flow+.125*c
s.top=.875*s.top+.125*s.flow
old=s.bottom
s.bottom=.875*old+.125*s.top
x=(s.bottom/old-1)*100
s.prev=x if i==1 else .8*s.prev+.2*x
return int(x>s.prev)-int(x<s.prev)
""",
    ),
    "UltimateOscillator": rule(
        "technical/ultimate_oscillator",
        "多窗口买压反转",
        "买压与真实波幅之比按7、14、28日窗口以4比2比1综合，低于30做多，高于70做空。",
        TR
        + """
s.slow.append(c-(min(l,C[-2]) if i else l))
if i<27:
    return 0
x=100*sum(k*sum(s.slow[-n:])/(sum(s.vols[-n:])+1e-10) for k,n in ((4,7),(2,14),(1,28)))/7
return int(x<30)-int(x>70)
""",
    ),
    "VWAPStrategy": rule(
        "technical/vwap_strategy",
        "量权中心收盘波带",
        "20日典型价量权均值上下两倍收盘样本标准差，越界逆向持仓，带内归零。",
        """
s.vols.append(v)
s.slow.append((h+l+c)/3*v)
if i<19:
    return 0
center=sum(s.slow[-20:])/(sum(s.vols[-20:])+1e-10)
m=sum(C[-20:])/20
d=2*(sum((x-m)**2 for x in C[-20:])/19)**.5
return int(c<center-d)-int(c>center+d)
""",
    ),
    "AroonTrend": rule(
        "trend_following/aroon_trend",
        "双极值时序",
        "26根内最高与最低价的首次出现位置分别超过70%和低于30%才做多，反向做空。",
        """
if i<25:
    return 0
a,b=H[-26:],L[-26:]
up=a.index(max(a))/25*100
down=b.index(min(b))/25*100
return int(up>70 and down<30)-int(down>70 and up<30)
""",
    ),
    "HeikinAshi": rule(
        "trend_following/heikin_ashi",
        "三根平均蜡烛同向",
        "从第四根开始，最近三根平均蜡烛全部阳线做多，全部非阳做空，混合空仓。",
        """
s.top=(o+c)/2 if not i else (s.top+s.bottom)/2
s.bottom=(o+h+l+c)/4
s.vols.append(s.bottom>s.top)
if i<3:
    return 0
n=sum(s.vols[-3:])
return int(n==3)-int(n==0)
""",
    ),
    "LinearRegressionChannel": rule(
        "trend_following/linear_regression_channel",
        "前窗回归投影",
        "前50根拟合直线并投影至当日，正斜率且未跌至负两倍残差做多，负斜率且未升至正两倍残差做空。",
        """
if i<50:
    return 0
x=np.arange(50)
y=np.array(C[-51:-1])
b,a=np.polyfit(x,y,1)
std=(y-(b*x+a)).std()
d=(c-(b*50+a))/(std+1e-10)
return int(b>0 and d>-2)-int(b<0 and d<2)
""",
    ),
    "VolBreakout": rule(
        "volatility/vol_breakout",
        "开盘偏移突破",
        "收盘偏离当日开盘超过20日平均真实波幅的一半，顺向持仓。仅按收盘判定。",
        TR
        + """
if i<19:
    return 0
width=.5*sum(s.vols[-20:])/20
return int(c>o+width)-int(c<o-width)
""",
    ),
    "VolMomentum": rule(
        "volatility/vol_momentum",
        "波动变化择时",
        "20日收益波动较10日前下降超过20%做多，上升超过20%做空。",
        VOL
        + """
if i<30:
    return 0
base=s.slow[-11]
if not base:
    return -int(vol>0)
x=vol/base-1
return int(x<-.2)-int(x>.2)
""",
    ),
    "VolMeanReversion": rule(
        "volatility/vol_mean_reversion",
        "短波动极值回归",
        "10日收益波动在60日分布上的标准分高于1.5做多，低于负1.5做空。",
        """
if not i:
    return 0
s.vols.append(c/C[-2]-1)
if i<10:
    return 0
m=sum(s.vols[-10:])/10
vol=(sum((x-m)**2 for x in s.vols[-10:])/9)**.5
s.slow.append(vol)
if i<69:
    return 0
a=s.slow[-60:]
avg=sum(a)/60
x=(vol-avg)/((sum((v0-avg)**2 for v0 in a)/59)**.5+1e-10)
return int(x>1.5)-int(x< -1.5)
""",
    ),
    "VolRegime": rule(
        "volatility/vol_regime",
        "非对称波动状态",
        "波动低于120日中位数且站上20日线做多，超过中位数1.5倍且低于20日线做空。",
        VOL
        + """
if i<139:
    return 0
a=sorted(s.slow[-120:])
med=(a[59]+a[60])/2
avg=sum(C[-20:])/20
return int(vol<med and c>avg)-int(vol>1.5*med and c<avg)
""",
    ),
    "AdaptiveMomentum": rule(
        "momentum/adaptive_momentum",
        "波动分位调节动量",
        "20日波动在至多252根中的百分位决定10至60日回看期，区间涨跌超过2%才持仓。",
        VOL
        + """
if len(s.slow)<60:
    return 0
a=s.slow[-252:]
rank=(sum(x<vol for x in a)+(1+sum(x==vol for x in a))/2)/len(a)
n=int(60-rank*50)
x=(c-C[-1-n])/C[-1-n]
return int(x>.02)-int(x<-.02)
""",
    ),
    "MomentumAcceleration": rule(
        "momentum/momentum_acceleration",
        "动量加速度确认",
        "20日涨跌幅与其10日变化同为正做多，同为负做空。",
        """
if i<30:
    return 0
x=c/C[-21]-1
y=C[-11]/C[-31]-1
return int(x>0 and x>y)-int(x<0 and x<y)
""",
    ),
    "MomentumReversal": rule(
        "momentum/momentum_reversal",
        "年趋势与周反转",
        "252日上涨且5日跌超3%做多，252日下跌且5日涨超3%做空。前252根不持仓。",
        """
if i<252:
    return 0
x=c/C[-6]-1
return int(c>C[-253] and x<-.03)-int(c<C[-253] and x>.03)
""",
    ),
    "RiskAdjustedMomentum": rule(
        "momentum/risk_adjusted_momentum",
        "年化风险调整动量",
        "60日日收益均值除以样本标准差并按252日年化，高于0.5做多，低于负0.5做空。",
        """
if not i:
    return 0
s.vols.append(c/C[-2]-1)
if i<60:
    return 0
a=s.vols[-60:]
m=sum(a)/60
x=m/((sum((z-m)**2 for z in a)/59)**.5+1e-10)*252**.5
return int(x>.5)-int(x<-.5)
""",
    ),
    "VolumeWeightedMomentum": rule(
        "momentum/volume_weighted_momentum",
        "量比调节动量",
        "20日动量乘当日成交量与20日均量的比值，超过正负2%时顺向持仓。",
        """
s.vols.append(v)
if i<20:
    return 0
x=(c/C[-21]-1)*(v/(sum(s.vols[-20:])/20+1e-10))
return int(x>.02)-int(x<-.02)
""",
    ),
}


def records(
    owner,
    root,
    *,
    projects=PROJECTS,
    rules=RULES,
    disclosures=DISCLOSURES,
    numpy_rules=("LinearRegressionChannel",),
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
        files = {file: digest(blob(file)) for file in (*FILES[owner], path)}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            RISK + note + disclosures.get(name, ""),
            framework,
        )
        logic = signal(name, step)
        if name in numpy_rules:
            logic = "import numpy as np\n" + logic
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        row.update(
            author=author,
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}
# Modified for StockLab: {name}, daily streaming, next-open integer orders
{notice}

{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        self.order_target_size(target=w)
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
        collect=lambda root: {"entries": [row for _, row, _ in records(owner, root) if row]},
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
