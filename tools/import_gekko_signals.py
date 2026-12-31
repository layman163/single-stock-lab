"""Port Gekko direction advice to daily bars. Never execute upstream JavaScript."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from textwrap import indent

from import_community_catalog import entry, sha

REPO = "https://github.com/askmike/gekko"
COMMIT = "ff5698f1ae6329bab5729f145c35a74161e82bac"
LICENSE_SHA = "6ead04e170c9d6325009cb6bb1e747031ec75658ca4d30a49d953753efa8d8e5"
EMA = """
def ema(key,x,n):
    k=2/(n+1)
    value=x*k+self.state.get(key,x)*(1-k)
    self.state[key]=value
    return value
"""
PPO = """
slow=ema('slow',c,26)
ppo=100*((ema('fast',c,12)-slow)/slow)
hist=ppo-ema('signal',ppo,9)
"""
TSI = """
if len(self)<2:
    return
diff=c-d.close[-1]
change=ema('outer',ema('inner',diff,25),13)
scale=ema('absouter',ema('absinner',abs(diff),25),13)
if not scale:
    return
tsi=100*change/scale
"""
RULES = {
    "DEMA": (
        "SMA 减双指数均线",
        "21 根 SMA 减 21 根 DEMA，严格高于 0.025 买入，低于 -0.025 退出。",
        "DEMA EMA SMA",
        EMA
        + """
inner=ema('inner',c,21)
delta=sum(d.close.get(size=min(len(self),21)))/min(len(self),21)-(2*inner-ema('outer',inner,21))
side=1 if delta>.025 else -1 if delta<-.025 else 0
""",
    ),
    "PPO": (
        "百分比振荡持续确认",
        "cykedev 的 PPO(12,26,9) 柱值超过 ±0.025 两次确认，中性日保留计数，反向重置。",
        "PPO EMA",
        EMA
        + PPO
        + """
side=1 if hist>.025 else -1 if hist<-.025 else 0
""",
    ),
    "TSI": (
        "双平滑动量回归",
        "变动及绝对值分别用 25、13 根 EMA 串联平滑，TSI 低于 -25 买入，高于 25 退出。",
        "TSI EMA",
        EMA
        + TSI
        + """
side=1 if tsi< -25 else -1 if tsi>25 else 0
""",
    ),
    "varPPO": (
        "PPO 调节 TSI 阈值",
        "按 PPO(12,26,9) 柱值动态移动 TSI(25,13) 阈值，低于 -25+120×柱值买入，高于 25−120×柱值退出，重叠时买入优先。",
        "PPO TSI EMA",
        EMA
        + PPO
        + TSI
        + """
side=1 if tsi< -25+120*hist else -1 if tsi>25-120*hist else 0
""",
    ),
    "TMA": (
        "三均线错位退出",
        "7、25、99 根 SMA 严格多头排列买入，两对相邻均线方向相反时退出。保留预热期的部分窗口。",
        "SMA",
        """
def mean(n):
    size=min(n,len(self))
    return sum(d.close.get(size=size))/size
a,b,z=mean(7),mean(25),mean(99)
side=1 if a>b>z else -1 if a<b>z or a>b<z else 0
""",
    ),
    "CCI": (
        "典型价偏离回归",
        "90 根典型价均值与平均绝对偏差，CCI 不高于 -100 买入，不低于 100 退出。",
        "CCI",
        """
self.window=(self.window+[(d.high[0]+c+d.low[0])/3])[-90:]
if len(self.window)<90:
    return
mean=sum(self.window)/90
dev=sum(abs(x-mean) for x in self.window)/90
if not dev:
    return
cci=(self.window[-1]-mean)/(.015*dev)
side=1 if cci<=-100 else -1 if cci>=100 else 0
""",
    ),
    "StochRSI": (
        "连续随机强弱极值",
        "SamThomp、askmike 的 3 根 Wilder RSI 在 3 根内归一化，连续三次低于 20 买入或高于 80 退出，中性重置。",
        "RSI SMMA SMA",
        """
if len(self)<2:
    return
diff=c-d.close[-1]
for key,v in [('gain',max(diff,0)),('loss',max(-diff,0))]:
    total=self.state.get(key,0)
    self.state[key]=total+v if len(self)<4 else (total+v)/3 if len(self)==4 else (2*total+v)/3
u,l=self.state['gain'],self.state['loss']
rsi=100-100/(1+u/l) if l else 100 if u else 0
self.window=(self.window+[rsi])[-3:]
lo,hi=min(self.window),max(self.window)
value=(rsi-lo)/(hi-lo)*100 if hi>lo else 50
side=1 if value<20 else -1 if value>80 else 0
if not side:
    self.count=0
""",
    ),
    "UO": (
        "多周期买压回归",
        "买压与真实范围按 7、14、28 根分别求比，以 4、2、1 加权。低于 30 买入，高于 70 退出，首次前收按原实现取零。",
        "UO SMA",
        """
prev=d.close[-1] if len(self)>1 else 0
low=min(prev,d.low[0])
self.window=(self.window+[(c-low,max(prev,d.high[0])-low)])[-28:]
def ratio(n):
    values=self.window[-n:]
    width=sum(x[1] for x in values)
    return sum(x[0] for x in values)/width if width else None
a,b,z=ratio(7),ratio(14),ratio(28)
if a is None or b is None or z is None:
    return
value=100*(4*a+2*b+z)/7
side=1 if value<30 else -1 if value>70 else 0
""",
    ),
}
NOTE = " 仅移植 Gekko 方向建议。原 60 分钟改为单股日线，自第 25 根检查。long 买入一股，short 平仓，次日开盘按平台费率撮合。未模拟交易所、原钱包或滑点，收益不可对比。"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def collect(root):
    if sha(root) != COMMIT:
        raise ValueError("Unexpected Gekko revision")

    def blob(path):
        return subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", COMMIT + ":" + path]
        )

    license_text = blob("LICENSE")
    if digest(license_text) != LICENSE_SHA:
        raise ValueError("Unexpected MIT notice")
    notice = license_text.decode().replace("@", " [at] ")
    rows = []
    for key, (title, description, indicators, body) in RULES.items():
        path = f"strategies/{key}.js"
        deps = [
            "LICENSE",
            "config/plugins/paperTrader.toml",
            "plugins/paperTrader/paperTrader.js",
            "plugins/tradingAdvisor/baseTradingMethod.js",
            "config/plugins/tradingAdvisor.toml",
            f"config/strategies/{key}.toml",
        ]
        deps.extend(f"strategies/indicators/{i}.js" for i in indicators.split())
        if key == "varPPO":
            deps.extend(["config/strategies/TSI.toml", "config/strategies/PPO.toml"])
        name = "Gekko_" + key
        row = entry(
            REPO, COMMIT, path, name, "Gekko · " + title, "MIT", description + NOTE, "Gekko"
        )
        count = {"StochRSI": 3, "PPO": 2}.get(key, 1)
        step = (
            body
            + f"""
if len(self)<25 or not side:
    return
self.count=self.count+1 if side==self.last else 1
self.last=side
if self.count=={count} and side!=self.advised:
    self.advised=side
    if side==1 and not self.position:
        self.buy(size=1)
    elif side==-1 and self.position:
        self.close()
"""
        )
        author = {
            "DEMA": "Mike van Rossum, Paulovms",
            "PPO": "Christian Eiden (cykedev)",
            "CCI": "consp",
            "TSI": "Niklas Buschmann",
            "UO": "Niklas Buschmann",
            "StochRSI": "Samuel Thompson (SamThomp), askmike",
            "TMA": "Benny Neugebauer",
            "varPPO": "Niklas Buschmann",
        }[key]
        code = f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# {author} | Daily advice port, one share at next open.
{indent(notice.strip(), "# ")}
import backtrader as bt

class {name}(bt.Strategy):
    def __init__(self):
        self.window=[]
        self.state={{}}
        self.count=self.last=self.advised=0

    def next(self):
        d=self.data
        c=d.close[0]
{indent(step.strip(), "        ")}
"""
        row.update(
            code=code,
            author=author,
            sourceSha256=digest(blob(path)),
            sourceFiles={p: digest(blob(p)) for p in deps},
            fingerprint=digest(step.encode()),
        )
        rows.append(row)
    return {"entries": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(collect(args.source), ensure_ascii=False), encoding="utf8")
