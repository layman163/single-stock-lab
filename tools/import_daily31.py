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

B = "bmonagan"
G = "giahuygiahuy271105-create"
V = "voletivinay532-cell"
PROJECTS = {
    B: (
        "backtester",
        "ba5156ec58f8d240af7b09b476fa8493171228d3",
        "f2e4aa36d1dcc4142a3f06d589e87d9088e3b9d699890c83a37bdf52ca33b750",
        "Bernard Monagan",
        "MIT",
        "Monagan",
    ),
    G: (
        "Quant_Trading",
        "8200239660835496ef6db0a02680ef64ec262e45",
        "3bc82d934a8952b884fec0288ee696655f6c38a97cfe75bf6f39132ae33bb689",
        "Bui Gia Huy",
        "MIT",
        "HuyQuant",
    ),
    V: (
        "stock-trend-lab",
        "b21f8f39a8018792574d1a8227aa8085256df82b",
        "f1d43743e763e3c0ed2ce5d0e37a73aa25fa32a33f5a8d8d312a677f6d8a9a9e",
        "Vinay Voleti",
        "MIT",
        "Voleti",
    ),
}
FILES = {
    B: (
        "LICENSE",
        *(
            "src/backtester/" + n + ".py"
            for n in ("strategy", "engine", "portfolio", "instruments")
        ),
    ),
    G: (
        "LICENSE",
        "notebooks/03_03_cost_analysis.py",
        *(
            "src/" + n + ".py"
            for n in (
                "features/rsi",
                "features/momentum",
                "features/mean_reversion",
                "features/naive_combination",
                "features/regime_aware_combination",
                "risk/atr",
                "risk/stops",
                "risk/__init__",
                "backtest/engine",
            )
        ),
    ),
    V: (
        "LICENSE",
        "src/stocktrend/indicators.py",
        "src/stocktrend/backtest.py",
        "src/stocktrend/config.py",
    ),
}
EXTRA = "src/backtester/extra_strategies.py"
SIGNALS = "src/stocktrend/signals.py"
TR = """
if i:
    s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])))
"""
RSI = """
if not i:
    return 0
d=c-C[-2]
if i<=14:
    s.flow+=max(d,0)/14
    s.atr+=max(-d,0)/14
    if i<14:
        return 0
else:
    s.flow=max(d,0)/14+(1-1/14)*s.flow
    s.atr=max(-d,0)/14+(1-1/14)*s.atr
r=100-100/(1+s.flow/s.atr) if s.atr else (100 if s.flow else 50)
if s.side==0:
    s.side=1 if r<30 else (-1 if r>70 else 0)
elif (s.side==1 and r>=40) or (s.side==-1 and r<=60):
    s.side=0
"""
RULES = {
    "StochasticOscillatorStrategy": (
        B,
        EXTRA,
        "随机值回穿",
        "14日原始K上穿20买入，下穿80卖出，平幅取50。",
        """
if i<13:
    return 0
hi,lo=max(H[-14:]),min(L[-14:])
k=50 if hi==lo else 100*(c-lo)/(hi-lo)
if s.prev<=20<k:
    s.active=True
elif s.prev>=80>k:
    s.active=False
s.prev=k
return int(s.active)*100
""",
    ),
    "CciStrategy": (
        B,
        EXTRA,
        "典型价偏离回穿",
        "20日典型价CCI上穿负100买入，下穿正100卖出。",
        """
s.vols.append((h+l+c)/3)
if i<19:
    return 0
a=s.vols[-20:]
m=sum(a)/20
dev=sum(abs(x-m) for x in a)/20
z=(a[-1]-m)/(.015*dev) if dev else 0
if s.prev<=-100<z:
    s.active=True
elif s.prev>=100>z:
    s.active=False
s.prev=z
return int(s.active)*100
""",
    ),
    "KeltnerChannelStrategy": (
        B,
        EXTRA,
        "前上轨突破与动态下轨退出",
        "EMA20与10日平均真实波幅的两倍构成通道，突破前上轨入场，下穿当日下轨退出。",
        TR
        + """
s.flow=c if not i else 2/21*c+(1-2/21)*s.flow
width=2*sum(s.vols[-10:])/10
if i>=21:
    if not s.active and c>s.top:
        s.active=True
    elif s.active and C[-2]>=s.bottom and c<s.flow-width:
        s.active=False
s.top,s.bottom=s.flow+width,s.flow-width
return int(s.active)*100
""",
    ),
    "AtrTrailingBreakoutStrategy": (
        B,
        EXTRA,
        "突破后收盘跟踪",
        "收盘突破前20日最高价后记录峰值，收盘低于峰值减三倍14日平均真实波幅离场。原版仅收盘判断，不挂盘中保护单。",
        TR
        + """
if i<20:
    return 0
if not s.active and c>max(H[-21:-1]):
    s.top=h
    s.active=True
elif s.active:
    s.top=max(s.top,h)
    if c<s.top-3*(sum(s.vols[-14:])/14):
        s.active=False
return int(s.active)*100
""",
    ),
    "IchimokuCloudStrategy": (
        B,
        EXTRA,
        "历史云层与转基线",
        "使用26日前的云层。收盘高于云顶且转换线高于基准线入场，低于云底退出。",
        """
s.vols.append((max(H[-9:])+min(L[-9:]))/2)
s.slow.append((max(H[-26:])+min(L[-26:]))/2)
if i<77:
    return 0
a=(s.vols[-27]+s.slow[-27])/2
b=(max(H[-78:-26])+min(L[-78:-26]))/2
if c>max(a,b) and s.vols[-1]>s.slow[-1]:
    s.active=True
elif c<min(a,b):
    s.active=False
return int(s.active)*100
""",
    ),
    "VwapMeanReversionStrategy": (
        B,
        EXTRA,
        "量权下轨与前均价恢复",
        "20日典型价按量加权，低于均价减1.5倍加权标准差买入。前收不高于昨日均价且今收高于昨日均价卖出。",
        """
s.vols.append(v)
s.slow.append((h+l+c)/3)
p,q=s.slow[-20:],s.vols[-20:]
total=sum(q)
avg=sum(x*y for x,y in zip(p,q))/total if total>0 else 0
if i>=20 and avg:
    low=avg-1.5*(sum(y*(x-avg)**2 for x,y in zip(p,q))/total)**.5
    if low and not s.active and c<low:
        s.active=True
    elif low and s.active and C[-2]<=s.prev<c:
        s.active=False
s.prev=avg
return int(s.active)*100
""",
    ),
    "RegimeV1": (
        G,
        "src/features/regime_aware_combination.py",
        "均线状态屏蔽逆势仓位",
        "先独立递推RSI14多空状态，再按50与200日均线方向屏蔽逆势仓位。屏蔽不重置内部状态。",
        RSI
        + """
if i<199:
    return 0
trend=sum(C[-50:])/50-sum(C[-200:])/200
return 0 if s.side*trend<0 else s.side
""",
    ),
    "NaiveAvg": (
        G,
        "src/features/naive_combination.py",
        "非对称三信号投票",
        "均线20/50只投多或空仓，标准分与RSI14各投多空或空仓。均值严格越过正负0.5才持仓。",
        RSI
        + """
if i>=19:
    a=C[-20:]
    m=sum(a)/20
    std=(sum((x-m)**2 for x in a)/19)**.5
    if std>1e-8:
        s.valid=1
        z=(c-m)/std
        if v>0:
            if not s.until:
                s.until=1 if z< -1.5 else (-1 if z>1.5 else 0)
            elif abs(z)<.5:
                s.until=0
if i<49 or not s.valid:
    return 0
votes=int(sum(C[-20:])/20>sum(C[-50:])/50)+s.until+s.side
return 1 if votes>=2 else (-1 if votes<=-2 else 0)
""",
    ),
    "macd_trend": (
        V,
        SIGNALS,
        "双条件趋势持仓",
        "MACD主线高于信号线且收盘高于200日均线即持有，无须当日金叉。任一条件失效即空仓。",
        """
s.flow=c if not i else (1-2/13)*s.flow+2/13*c
s.atr=c if not i else (1-2/27)*s.atr+2/27*c
if i<25:
    return 0
line=s.flow-s.atr
s.prev=line if i==25 else .8*s.prev+.2*line
return int(i>=199 and line>s.prev and c>sum(C[-200:])/200)
""",
    ),
    "rsi_reversion": (
        V,
        SIGNALS,
        "超卖恢复与到位退出",
        "RSI14从低于30回升至30以上（含）入场，持有时达到65即退出，无须下穿。",
        """
if not i:
    return 0
d=c-C[-2]
s.flow=max(d,0) if i==1 else (1-1/14)*s.flow+max(d,0)/14
s.atr=max(-d,0) if i==1 else (1-1/14)*s.atr+max(-d,0)/14
if i<14:
    return 0
r=100-100/(1+s.flow/s.atr) if s.atr else (100 if s.flow else 50)
if not s.active and s.prev<30<=r:
    s.active=True
elif s.active and r>=65:
    s.active=False
s.prev=r
return int(s.active)
""",
    ),
}
RISK = "标准化研究回放。日线收盘决策，次开市价、单边0.05%，不模拟滑点。原成本及收益不可直接比较。资金不足会拒单，实际仓位可能偏离目标，不代表可投资业绩。"
MAPPING = {
    B: "保留原版默认每笔100股、只做多。原版默认零佣金，按实际成交状态决策。",
    G: "原版为滞后一日收盘收益，默认零成本。方向映射为正负一股或空仓，不模拟借券和强平。",
    V: "原版按复权收盘收益和单边10基点计算。平台使用所选行情，方向映射为一股或空仓。",
}


DISCLOSURES = {
    "StochasticOscillatorStrategy": "1万资金演示拒单15次。",
    "CciStrategy": "1万资金演示拒单14次，10万演示仅11笔成交。",
    "VwapMeanReversionStrategy": "1万资金演示拒单60次。",
    "IchimokuCloudStrategy": "10万演示仅10笔成交，趋势情景9笔，样本稀疏。",
    "KeltnerChannelStrategy": "趋势情景仅9笔成交，样本稀疏。",
    "rsi_reversion": "10万演示仅11笔成交，趋势情景8笔，样本稀疏。",
    "RegimeV1": "前199根预热不持仓。",
}


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != license_hash
    ):
        raise ValueError("Wrong source revision or license")
    for name, (source_owner, path, title, note, step) in RULES.items():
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
            RISK + MAPPING[owner] + note + DISCLOSURES.get(name, ""),
            framework,
        )
        logic = signal(name, step)
        sync = "self.rule.active=bool(self.position.size)" if owner == B else ""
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
        {sync}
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
