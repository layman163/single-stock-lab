"""Build reviewed daily direction position ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

R, A = "vc-tr", "arnavryie"
PROJECTS = {
    R: (
        "finlib",
        "50727aa7e103a2b01831bedcda87e816c2ddc4eb",
        "1806d5610f7dfb5c304d32fcf186d4224ee39e4c45fc032fefe2e6a35360a7a5",
        "Victor Vo",
        "MIT",
        "Finlib",
    ),
    A: (
        "orch-trading",
        "7013c56fc3a27165aae03edd4956b04bb4965fd0",
        "b2462e1412dcef83f566fc2c92f05c3db716d64741eeb91f570e243b0148ac42",
        "arnavryie",
        "MIT",
        "OrchDaily",
    ),
}
BASE = "forecast/src/strategies/"
FILES = {
    R: ("LICENSE", BASE + "base.py", BASE + "registry.py"),
    A: ("LICENSE", "analysis/technical.py"),
}
RISK = "标准化研究回放，原成本及收益不可直接比较。收盘按权益和目标权重向零取整股，次开成交、单边0.05%、不另模拟滑点，满仓易因费用或跳空拒单，实际仓位可能持续偏离目标。不模拟借券、强平，极端行情可能出现非正权益，不代表可投资业绩。"
COSTS = {
    R: "空翻多时若跳空可能仅平空、开多被拒，成交列表可能漏记平空。原版多空或空仓，以昨日方向乘今日收盘收益，未扣费。",
    A: "原版按收盘全额多头或空仓复利，未扣费，末笔按收盘记账，平台不强平。",
}
DISCLOSURES = {
    "VThreeBarReversal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为400/13、556/65、253/38、305/36、165/90。两档演示最低权益约70、625，三组10万探针最低约2457。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "VDojiReversal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为46/11、36/16、34/12、14/14、28/13。两档演示最低权益约9899、99237，三组10万探针最低约80407。",
    "VVolumeSpike": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为90/38、62/59、159/55、142/55、155/51。两档演示最低权益约10000、100000，三组10万探针最低约96575。",
    "VBollingerBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为80/12、49/34、67/49、89/52、98/39。两档演示最低权益约9998、100000，三组10万探针最低约77516。",
    "VRSIOverbought": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为280/15、320/97、236/21、140/48、70/108。两档演示最低权益约1767、32114，三组10万探针最低约11261。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "VPostEarningsDrift": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、20/0、24/31、185/66。两档演示最低权益约10000、100000，三组10万探针最低约76333。10万演示无成交，仅探针有成交。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "VPowerLawTail": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/0、2/6、2/0、2/7、511/0。两档演示最低权益约7332、72225，三组10万探针最低约40053。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "VOrnsteinUhlenbeck": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、0/0、11/8、3/32。两档演示最低权益约10000、100000，三组10万探针最低约90637。10万演示无成交，仅探针有成交。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "AHeikinAshi": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为62/30、14/367、6/187、25/211、43/103。两档演示最低权益约10000、99415，三组10万探针最低约63816。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "ADonchian": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为14/7、12/246、8/140、49/24、27/18。两档演示最低权益约9451、96317，三组10万探针最低约19536。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "AKeltner": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为15/0、14/103、14/14、15/328、18/125。两档演示最低权益约2427、30939，三组10万探针最低约21399。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "AInsideBar": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为28/3、27/148、21/123、47/73、29/113。两档演示最低权益约7822、83048，三组10万探针最低约62536。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "ADualMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为14/3、14/43、13/15、23/41、6/149。两档演示最低权益约3953、38734，三组10万探针最低约34817。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {}


def fin(name, path, title, note, step):
    RULES["V" + name] = (R, BASE + path + ".py", title, note, step)


def orch(name, title, note, step):
    RULES["A" + name] = (
        A,
        "engine/backtest.py",
        title,
        note,
        step
        + """
s.action=int(buy)-int(sell)
if s.action:s.active=buy
return int(s.active)""",
    )


fin(
    "ThreeBarReversal",
    "retail/three_bar_reversal",
    "连涨跌逆势",
    "连续三根同向变动反向持有，序列中断即平。",
    """if i<3:return 0
return -1 if c>C[-2]>C[-3]>C[-4] else 1 if c<C[-2]<C[-3]<C[-4] else 0""",
)
fin(
    "DojiReversal",
    "retail/doji_reversal",
    "急动后停顿反转",
    "仅用收盘收益，前日绝对变化超过0.5%、今日不足0.1%才反向。",
    """if i<2:return 0
r=C[-2]/C[-3]-1
return (-1 if r>0 else 1) if abs(r)>0.005 and abs(c/C[-2]-1)<0.001 else 0""",
)
ret = """s.vols.append(c/C[-2]-1 if i else float('nan'))
r=s.vols[-1]
"""
fin(
    "VolumeSpike",
    "retail/volume_spike",
    "绝对收益中位数脉冲",
    "原名放量，实际用20日绝对收益中位数两倍识别冲击，不使用成交量。",
    ret
    + """if i<20 or abs(r)<=2*np.median(np.abs(s.vols[-20:])):return 0
return 1 if r>0 else -1""",
)
fin(
    "BollingerBreakout",
    "retail/bollinger_breakout",
    "带外方向暴露",
    "20日样本标准差两倍，带外顺势，回带立即归零。",
    """if i<19:return 0
m=np.mean(C[-20:])
d=2*np.std(C[-20:],ddof=1)
return 1 if c>m+d else -1 if c<m-d else 0""",
)
fin(
    "RSIOverbought",
    "retail/rsi_overbought",
    "超买超卖即期反向",
    "首个涨跌初始化指数平均，14日后仅在30/70外持仓，回区间即归零。",
    """if not i:return 0
d=c-C[-2]
s.up=max(d,0) if i==1 else s.up*13/14+max(d,0)/14
s.down=max(-d,0) if i==1 else s.down*13/14+max(-d,0)/14
if i<14:return 0
r=100-100/(1+s.up/s.down) if s.down else 100
return 1 if r<30 else -1 if r>70 else 0""",
)
fin(
    "PostEarningsDrift",
    "academic/post_earnings_drift",
    "冲击漂移与冲突退出",
    "仅以3%加63日波动代理事件，20日内正负冲击并存则退出，不含真实财报。",
    ret
    + """if i<63:return 0
t=0.03+np.std(s.vols[-63:],ddof=1)
s.slow.append(1 if r>t else -1 if r<-t else 0)
return int(1 in s.slow[-20:])-int(-1 in s.slow[-20:])""",
)
fin(
    "PowerLawTail",
    "econophysics/power_law_tail",
    "尾指数防守切换",
    "前252日非零绝对收益的Hill尾指数触发多空，中间区间平仓。",
    ret
    + """if i<252:return 0
a=sorted([abs(x) for x in s.vols[-253:-1] if abs(x)>0],reverse=True)
if len(a)<10:return 0
k=max(5,int(len(a)**0.5))
d=np.sum(np.log(np.array(a[:k])/a[k]))
alpha=k/d if d else 10
return 1 if alpha>=3.5 else -1 if alpha<=2.5 else 0""",
)
fin(
    "OrnsteinUhlenbeck",
    "econophysics/ornstein_uhlenbeck",
    "均衡速度门控",
    "前252日对数价格拟合均衡，慢回归清仓，1.5倍进、0.5倍出。",
    """if i<252:return 0
p=np.log(C[-253:-1])
x,y=p[:-1],p[1:]
cov=np.cov(x,y)
b=np.clip(cov[0,1]/cov[0,0] if cov[0,0]>0 else 1,0,0.9999)
a=np.mean(y)-b*np.mean(x)
sd=np.std(y-(a+b*x))/np.sqrt(1-b*b+1e-10)
if b>np.exp(-0.01) or sd<1e-10:s.side=0
else:
    z=(np.log(c)-a/(1-b))/sd
    if not s.side:s.side=1 if z<-1.5 else -1 if z>1.5 else 0
    elif s.side*z>=-0.5:s.side=0
return s.side""",
)
orch(
    "HeikinAshi",
    "无影线与均线",
    "递归平均蜡烛无反向影线并通过21日EMA过滤切换。",
    """p=(o+h+l+c)/4
s.top=(s.top+s.prev)/2 if i else p
s.prev=p
s.flow=s.flow*10/11+c/11 if i else c
buy=l>=s.top and p>s.top and c>s.flow
sell=h<=s.top and p<s.top and c<s.flow""",
)
orch(
    "Donchian",
    "双区间过滤突破",
    "突破前20日高低且越过前50日通道中线才切换。",
    """mid=(max(H[-51:-1])+min(L[-51:-1]))/2 if i>=50 else 0
buy=i>=50 and c>max(H[-21:-1]) and c>mid
sell=i>=50 and c<min(L[-21:-1]) and c<mid""",
)
orch(
    "Keltner",
    "通道逆势持有",
    "20日EMA与10日简单平均真实波幅两倍，下破做多上破离场。",
    """s.flow=s.flow*19/21+c*2/21 if i else c
s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
d=sum(s.vols[-10:])/5
buy=i>=9 and c<s.flow-d
sell=i>=9 and c>s.flow+d""",
)
orch(
    "InsideBar",
    "内包后突破",
    "前一根被严格内包，今日收盘突破前高买入或跌破前低退出。",
    """inside=i>=2 and H[-2]<H[-3] and L[-2]>L[-3]
buy=inside and c>H[-2]
sell=inside and c<L[-2]""",
)
orch(
    "DualMomentum",
    "定步绝对动量",
    "原代码从第91根起每21根按90日绝对动量切换，无跨资产排名。",
    """due=i>=90 and (i-90)%21==0
buy=due and c>C[-91]
sell=due and not buy""",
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
        cls = next(
            n
            for n in ast.parse(raw).body
            if isinstance(n, ast.ClassDef) and n.name == name[1:] + "Strategy"
        )
        lines = f"源文件第{cls.lineno}–{cls.end_lineno}行。"
        files = {file: digest(blob(file)) for file in (*FILES[owner], path)}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            RISK + COSTS[owner] + lines + note + DISCLOSURES.get(name, ""),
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
