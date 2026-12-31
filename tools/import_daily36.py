"""Build reviewed daily direction position ports from immutable source objects."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

import import_daily35 as previous
from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

OWNER = "Saraid10"
PROJECTS = {
    OWNER: (
        "Comprehensive-Stock-Backtester",
        "da3cdda81a1846ab5acfa53178fda92c7a110816",
        "a657996b4c7b8b53346cacc7c5c0420bb0cb1a8b2dba0183e70f4e98c30a7376",
        OWNER,
        "MIT",
        "Saraid",
    )
}
FILES = {
    OWNER: [
        "LICENSE",
        "app.py",
        *(
            "backtest/" + n + ".py"
            for n in ("strategy", "event", "engine", "data", "execution", "portfolio")
        ),
    ]
}
RISK = "标准化研究回放。原版收盘零费账本独立算股，取组合类默认初始资金2%（网页默认5%），受原现金上限约束且至少1股。平台次开市价、单边0.05%，不模拟滑点。原成本及收益不可直接比较。低资金或跳空可拒单，不补单，实际持仓可能偏离原版，不代表可投资业绩。"
DISCLOSURES = {
    "AroonIndicator": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/0、12/0、11/0、39/0、27/0。两档演示最低权益约9997、99968，三组10万探针最低约95714。",
    "KeltnerChannel": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为42/0、42/0、19/0、37/0、21/0。两档演示最低权益约9984、99840，三组10万探针最低约99557。",
    "MARibbon": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为64/0、64/0、13/0、0/0、22/0。两档演示最低权益约9987、99867，三组10万探针最低约99633。部分样本成交稀疏。",
    "MACD": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为132/0、132/0、31/0、27/0、38/0。两档演示最低权益约9841、98095，三组10万探针最低约99897。",
    "OnBalanceVolume": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为124/0、124/0、60/0、56/0、54/0。两档演示最低权益约9990、99894，三组10万探针最低约98897。",
    "ParabolicSAR": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为122/0、122/0、75/0、52/0、64/0。两档演示最低权益约9889、98643，三组10万探针最低约99266。",
    "RSI": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为11/0、11/0、10/0、40/0、24/0。两档演示最低权益约9806、97649，三组10万探针最低约97088。",
    "Trix": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为32/0、32/0、21/0、33/0、19/0。两档演示最低权益约9983、99823，三组10万探针最低约98602。",
    "DEMACrossover": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为8/0、8/0、3/0、5/0、5/0。两档演示最低权益约9997、99964，三组10万探针最低约98877。部分样本成交稀疏。",
    "TEMACrossover": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为6/0、6/0、3/0、14/0、6/0。两档演示最低权益约10000、100000，三组10万探针最低约97742。部分样本成交稀疏。",
    "s03_wiki_edit_proxy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/3、2/11、18/13、19/25、16/16。两档演示最低权益约8035、78205，三组10万探针最低约32682。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s11_intraday_momentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为272/177、58/418、158/221、137/231、80/260。两档演示最低权益约4389、86124，三组10万探针最低约72387。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。",
    "s29_stealth_vol": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/3、2/11、40/22、22/25、18/29。两档演示最低权益约8035、78205，三组10万探针最低约36122。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s48_kurtosis_premium": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为39/7、26/46、3/2、0/17、0/36。两档演示最低权益约9615、100000，三组10万探针最低约79969。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s12_fomc_drift": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为70/20、11/67、18/40、22/38、11/46。两档演示最低权益约8972、98997，三组10万探针最低约87408。部分场景拒单多于成交，结果受执行限制影响大。",
}
RULES = {}

# Upstream 'total' in current_holdings changes only by commission (zero).
# Its marked-to-market snapshots are NOT the order sizing base.
BOOK = """
    def order(s,initial,day,o,h,l,c,v):
        if not s.valid:
            s.cash=initial
            s.qty=0
            s.valid=1
        action=s.step(day,o,h,l,c,v)
        if action==1 and not s.qty:
            s.qty=max(1,min(int(initial*0.02/c),int(s.cash/c)))
            s.cash-=s.qty*c
            return s.qty
        if action==-1 and s.qty:
            q=s.qty
            s.cash+=q*c
            s.qty=0
            return -q
        return 0
"""

EMA = """def ema(x,n):
    a=2/(n+1)
    out=[x[0]]
    for z in x[1:]:
        out.append((1-a)*out[-1]+a*z)
    return np.array(out)
"""
CROSS = """
buy=x[-1]>0 and x[-2]<=0
sell=x[-1]<0 and x[-2]>=0
"""


def rule(name, file, title, n, body):
    step = (
        f"if i<{n - 1}: return 0\n"
        + body
        + """
if buy and not s.active:
    s.active=True
    return 1
if sell and s.active:
    s.active=False
    return -1
return 0"""
    )
    RULES[name] = (OWNER, "strategies/" + file + "_strategy.py", title, title + "。", step)


rule(
    "AroonIndicator",
    "aroon_indicator",
    "25日高低点先后，26根起算",
    26,
    """
x=np.argmax(H[-25:])-np.argmin(L[-25:])
buy,sell=x>0,x<0""",
)
rule(
    "KeltnerChannel",
    "keltner_channel",
    "20根内重算EMA和10期真幅，上破两倍真幅买、下穿中线出",
    20,
    EMA
    + """
a=H[-20]-L[-20]
for j in range(-19,0):
    a=0.9*a+0.1*max(H[j]-L[j],abs(H[j]-C[j-1]),abs(L[j]-C[j-1]))
mid=ema(C[-20:],20)[-1]
buy,sell=c>mid+2*a,c<mid""",
)
rule(
    "MARibbon",
    "ma_ribbon",
    "中线高于长线时5日上穿10日买，下穿即出",
    20,
    """
m=np.mean(C[-10:])
x=np.mean(C[-5:])-m
y=np.mean(C[-6:-1])-np.mean(C[-11:-1])
buy,sell=x>0 and y<=0 and m>np.mean(C[-20:]),x<0 and y>=0""",
)
rule(
    "MACD",
    "macd",
    "截取最近35根重置双指数差及信号线，26根起判交叉",
    26,
    EMA
    + """
d=ema(C[-35:],12)-ema(C[-35:],26)
x=d-ema(d,9)
"""
    + CROSS,
)
rule(
    "OnBalanceVolume",
    "on_balance_volume",
    "21根重置能量潮与20期均线交叉",
    1,
    """
s.vols.append(v)
if i<20: return 0
q=np.cumsum([0]+list(np.sign(np.diff(C[-21:]))*s.vols[-20:]))
x=[q[-2]-np.mean(q[:-1]),q[-1]-np.mean(q[1:])]
"""
    + CROSS,
)
rule(
    "ParabolicSAR",
    "parabolic_sar",
    "抛物线反转，第二根初始化趋势不下单，日终判断",
    2,
    """
if i==1:
    s.active=c>C[-2]
    s.prev=L[-2] if s.active else H[-2]
    s.top=h if s.active else l
    s.atr=0.02
    return 0
s.prev+=s.atr*(s.top-s.prev)
if (s.active and h>s.top) or (not s.active and l<s.top):
    s.top=h if s.active else l
    s.atr=min(s.atr+0.02,0.2)
buy,sell=not s.active and s.prev<h,s.active and s.prev>l
if buy or sell:
    s.prev=s.top
    s.top=h if buy else l
    s.atr=0.02""",
)
rule(
    "RSI",
    "rsi",
    "每15根重置指数加权涨跌，低于30买、高于70出",
    15,
    """
d=np.diff(C[-15:])*(13/14)**np.arange(13,-1,-1)
a,b=sum(d[d>0]),-sum(d[d<0])
if a+b==0: return 0
x=100*a/(a+b)
buy,sell=x<30,x>70""",
)
rule(
    "Trix",
    "trix",
    "45根重算三重指数变动率交叉9期信号线",
    45,
    EMA
    + """
p=ema(ema(ema(C[-45:],15),15),15)
d=np.diff(p)/p[:-1]*100
x=d-ema(d,9)
"""
    + CROSS,
)
rule(
    "DEMACrossover",
    "dema_crossover",
    "200根重算50与200双重去滞后均线交叉",
    200,
    EMA
    + """
def dema(n):
    a=ema(C[-200:],n)
    return 2*a-ema(a,n)
x=dema(50)-dema(200)
"""
    + CROSS,
)
rule(
    "TEMACrossover",
    "tema_crossover",
    "200根重算50与200三重去滞后均线交叉",
    200,
    EMA
    + """
def tema(n):
    a=ema(C[-200:],n)
    b=ema(a,n)
    return 3*a-3*b+ema(b,n)
x=tema(50)-tema(200)
"""
    + CROSS,
)


L = previous.L
PROJECTS[L] = (*previous.PROJECTS[L][:-1], "HackDaily")
FILES[L] = previous.FILES[L]
RULES.update(
    {
        "s03_wiki_edit_proxy": previous.alt(
            "高波动率变动叠加放量避险",
            "仅用价格成交量代理，无外部编辑数据。",
            """
s.vols.append(v)
if i<21: return 1
p=np.array(C[-22:])
s.slow.append(np.std(p[1:]/p[:-1]-1,ddof=1)*np.sqrt(252))
if i<83: return 1
if i==83: s.vov=[]
s.vov.append(np.std(s.slow[-63:],ddof=1))
return int(not (i>=334 and s.vov[-1]>np.quantile(s.vov[-252:],0.8) and v>2*np.mean(s.vols[-20:])))
""",
        ),
        "s11_intraday_momentum": previous.alt(
            "开盘正跳空后次日持仓",
            "开盘相对昨收涨逾0.1%才做多，按源码移位到下一日，不做盘中交易。",
            "return int(i>0 and o/C[-2]-1>0.001)",
        ),
        "s29_stealth_vol": previous.alt(
            "高低开收波动对收盘波动避险",
            "21日GK与收盘收益波动率比大于1.5时离场。",
            """
u,d=np.log(h/o),np.log(l/o)
s.vols.append(0.5*(u-d)**2-(2*np.log(2)-1)*np.log(c/o)**2)
if i<21: return 1
p=np.array(C[-22:])
b=np.std(p[1:]/p[:-1]-1,ddof=1)
return int(not (b and np.sqrt(np.mean(s.vols[-21:]))/b>1.5))
""",
        ),
        "s48_kurtosis_premium": previous.alt(
            "高峰度顺势持仓",
            "21日超额峰度年内排名超过90%且站上200日均线买，低于中位退出。",
            """
if i<21: return 0
p=np.array(C[-22:])
r=p[1:]/p[:-1]-1
d=r-np.mean(r)
a=sum(d**2)
k=21*22*20/19/18*sum(d**4)/a**2-3*20**2/19/18 if a>0 else 0
s.vols.append(k)
if i<272: return 0
z=np.array(s.vols[-252:])
rank=(sum(z<k)+(sum(z==k)+1)/2)/252
buy=rank>0.9 and c>np.mean(C[-200:])
sell=rank<0.5
"""
            + previous.MR,
        ),
        "s12_fomc_drift": previous.alt(
            "指定月份中旬周二、周三持仓",
            "原代码按1、3、5、6、7、9、11、12月13至20日的周二或周三取信号，仅日历近似，无实际会议数据。",
            "return int(day.month in (1,3,5,6,7,9,11,12) and 13<=day.day<=20 and day.weekday() in (1,2))",
        ),
    }
)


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
            (RISK if owner == OWNER else previous.RISK + previous.COSTS[L])
            + note
            + DISCLOSURES.get(name, ""),
            framework,
        )
        logic = "import numpy as np\n" + signal(name, step) + (BOOK if owner == OWNER else "")
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        strategy = (
            f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()
        self.initial=self.broker.getcash()

    def next(self):
        c=self.data.close[0]
        q=self.rule.order(self.initial,self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        if q>0: self.buy(size=q)
        if q<0 and self.position: self.close()
"""
            if owner == OWNER
            else f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        self.order_target_size(target=int(self.broker.getvalue()*w/c))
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
            + (previous.importer(owner).collect(root)["entries"] if owner == L else [])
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
