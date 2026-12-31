"""Build reviewed daily Eterna Pine and volatility target ports from immutable source objects."""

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

PROJECTS = {
    "EternaHybridExchange": (
        "tradingview-strategies",
        "882564096838e7a449d4666dd9f8771891b293ae",
        "1536eec774c5704762fe2f66bf99cda8723345d1788c5055e2b28e3289a73a22",
        "Eterna Hybrid Exchange",
        "MIT",
        "Eterna",
    )
}
VT_OWNER = "carlosrtarque-arch"
PROJECTS[VT_OWNER] = (
    "spy-volatility-targeting",
    "d3116ae320a240136b2c1be2f75d1ccb8dbd14a3",
    "a147bd2c44ab35a0cccca199ae1b19e81223ce971dbbb843850e48fa3428b44f",
    "Carlos del Río Tarque",
    "MIT",
    "EwmaVT",
)
MODULES = ("strategies", "volatility", "execution", "backtest_open")
RULES = {
    "volatility_targeting": (
        "EWMA 年化波动目标",
        "以20次日收益样本方差初始化，按0.94递推，目标年化波动15%，权益上限100%。次开成交，按收盘权益折整股，平台费率，可能拒单。原研究按开盘分数仓位，成本0.1%。",
        """
if not i:
    return 0
r=c/C[-2]-1
if i<=20:
    s.vols.append(r)
    if i<20:
        return 0
    mean=sum(s.vols)/20
    s.flow=sum((x-mean)**2 for x in s.vols)/19
else:
    s.flow=.94*s.flow+(1-.94)*r**2
return min(1,.15/(s.flow**.5*252**.5)) if s.flow else 1
""",
    ),
    "cci_strategy": (
        "双区间偏离回归",
        "收盘CCI20回穿正负100，或从正负200外回到同侧100至200之间。",
        """
if i<19:
    return 0
avg=sum(C[-20:])/20
dev=sum(abs(x-avg) for x in C[-20:])/20
cci=(c-avg)/(0.015*dev) if dev else float('nan')
buy=(s.prev<=-100 and cci>-100) or (s.prev<-200 and -200<cci<-100)
sell=(s.prev>=100 and cci<100) or (s.prev>200 and 100<cci<200)
s.prev=cci
""",
    ),
    "tsi_strategy": (
        "双重平滑零轴过滤",
        "价格变化和绝对变化做25、13期EMA。负区上穿13期信号线看多，正区下穿看空。",
        """
if not i:
    return 0
change=c-C[-2]
if i==1:
    s.a=s.b=change
    s.d=s.e=abs(change)
    s.line=float('nan')
s.a+=(change-s.a)/13
s.b+=(s.a-s.b)/7
s.d+=(abs(change)-s.d)/13
s.e+=(s.d-s.e)/7
if not s.e:
    return 0
tsi=100*s.b/s.e
s.line=tsi if s.line!=s.line else s.line+(tsi-s.line)/7
buy=s.prev<=0 and tsi>s.line and tsi<0
sell=s.prev>=0 and tsi<s.line and tsi>0
s.prev=tsi-s.line
""",
    ),
    "mfi_strategy": (
        "资金流极值背离",
        "以收盘计14期MFI，回穿20或80或与五日价格极值背离，按中线限制方向。",
        """
s.vols.append(c*v)
if i<13:
    return 0
p=sum(s.vols[j] for j in range(max(1,i-13),i+1) if C[j]>C[j-1])
m=sum(s.vols[j] for j in range(max(1,i-13),i+1) if C[j]<C[j-1])
x=100-100/(1+p/m) if m else (100 if p else float('nan'))
s.slow.append(x)
valid=[a for a in s.slow[-5:] if a==a]
buy=((s.prev<=20 and x>20) or (x<20 and l==min(L[-5:]) and x>min(valid))) and x<50
sell=((s.prev>=80 and x<80) or (x>80 and h==max(H[-5:]) and x<max(valid))) and x>50
s.prev=x
""",
    ),
    "stoch_rsi_crossover": (
        "随机强弱双线交叉",
        "14期RSI的14期随机值经两次三日均线平滑，快线在20以下上穿或80以上下穿慢线。",
        """
if not i:
    s.raw=[]
    return 0
d=c-C[-2]
s.flow+=max(d,0)
s.decay+=max(-d,0)
if i<14:
    return 0
rs=100-100/(1+s.flow/s.decay) if s.decay else (100 if s.flow else float('nan'))
s.flow*=13/14
s.decay*=13/14
s.vols.append(rs)
values=[a for a in s.vols[-14:] if a==a]
if values and max(values)>min(values) and rs==rs:
    s.raw.append(100*(rs-min(values))/(max(values)-min(values)))
if len(s.raw)<3:
    return 0
k=sum(s.raw[-3:])/3
s.slow.append(k)
if len(s.slow)<3:
    return 0
line=sum(s.slow[-3:])/3
buy=s.prev<=0 and k>line and k<20
sell=s.prev>=0 and k<line and k>80
s.prev=k-line
""",
    ),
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
    for name, (title, note, step) in RULES.items():
        weighted = owner == VT_OWNER
        if weighted != (name == "volatility_targeting"):
            continue
        path = "src/strategies.py" if weighted else f"strategies/momentum/{name}.pine"
        raw = blob(path)
        files = {"LICENSE": digest(blob("LICENSE")), path: digest(raw)}
        if weighted:
            for file in [*(f"src/{m}.py" for m in MODULES), "scripts/run_backtests.py"]:
                files[file] = digest(blob(file))
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            note
            if weighted
            else note
            + " 空仓时按100%权益折整股，反向仅平仓。日线次开按平台费率执行，满仓可能拒单。仅模拟Pine订单，不执行交易所杠杆警报。",
            framework,
        )
        logic = signal(name, step if weighted else step + "\nreturn int(buy)-int(sell)")
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        action = (
            """        delta=int(self.broker.getvalue()*w/c)-self.position.size
        if delta>0:
            self.buy(size=delta)
        elif delta<0:
            self.sell(size=-delta)
"""
            if weighted
            else """        if w:
            if not self.position:
                self.order_target_percent(target=w)
            elif self.position.size*w<0:
                self.close()
"""
        )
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
        w=self.rule.step(None,self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
{action}""",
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
