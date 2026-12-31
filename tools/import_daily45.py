"""Build reviewed daily single-stock exposure ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

import import_daily39 as prior
from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

OWNER = "mangalvinayak13-vin"
PROJECTS = {
    OWNER: (
        "Backtest-lab",
        "4c60b846914cbfd0932e47b39f493636c8f58116",
        "2191d42f0e2784fddfe0b7600308961da3dc5b258e02c3ae55b2764778eb287f",
        OWNER,
        "MIT",
        "LabTargets",
    )
}
BASE = "src/backtestlab/"
FILES = {
    OWNER: (
        "LICENSE",
        *(
            BASE + n + ".py"
            for n in [
                "errors",
                "indicators",
                "signals",
                "strategy",
                "vectorstrategy",
                "settings",
                "costs",
                "engine",
                "vectordriver",
                "reversion",
                "pricewarnings",
                "window",
            ]
        ),
    )
}
RISK = prior.RISK
COSTS = {
    OWNER: "仅移植独立日线目标及变化时点。原版按次开权益和开盘价取整股、佣金0.1%、不利滑点0.05%，买入缩至可付数量。平台按收盘定股，成交和股数可能不同。仅目标改变才提交，拒单后不补单，可能长期空仓。"
}
DISCLOSURES = {
    "BVolatilityTarget": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为138/0、138/0、173/1、171/1、124/0。两档演示最低权益约7749、77429，三组10万探针最低约59175。有场景权益不足初始资金七成，回撤风险高。",
    "BVolatilityFilter": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为67/24、24/46、6/20、8/22、12/7。两档演示最低权益约6556、82436，三组10万探针最低约44132。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "BATRSizing": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为609/0、768/0、514/0、534/0、527/0。两档演示最低权益约7854、78427，三组10万探针最低约76329。换手频繁，成本敏感。",
    "BTrendEnsemble": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为59/2、57/4、48/5、80/7、74/8。两档演示最低权益约9815、89778，三组10万探针最低约78423。",
    "BBreakoutEnsemble": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为37/0、33/4、23/0、40/0、27/0。两档演示最低权益约9190、92855，三组10万探针最低约73221。",
    "BElderRay": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为46/16、12/33、0/14、10/18、4/32。两档演示最低权益约9799、100000，三组10万探针最低约94884。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "BFaberTiming": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为7/1、3/3、3/3、0/3、0/4。两档演示最低权益约7084、87869，三组10万探针最低约73714。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "BStochasticReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为11/0、3/4、8/1、6/17、0/14。两档演示最低权益约1998、62954，三组10万探针最低约28324。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "BIchimokuCloud": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为10/2、0/7、2/7、8/13、4/12。两档演示最低权益约9898、100000，三组10万探针最低约71760。10万演示无成交，1万演示和探针有成交。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
}
RULES = {}


def add(file, name, title, note, step):
    RULES["B" + name] = (OWNER, BASE + file + ".py", title, note, step)


add(
    "exposure",
    "VolatilityTarget",
    "分档波动目标",
    "21根起按20日对数收益年化样本波动反比配置，目标15%，四舍六入五取偶至一成档，最高满仓。",
    """if i<20:return 0
u=np.std(np.log(np.array(C[-20:])/C[-21:-1]),ddof=1)*np.sqrt(252)
return np.round(min(.15/u,1)/.1)*.1 if u else 1""",
)
add(
    "exposure",
    "VolatilityFilter",
    "长窗波动中位数过滤",
    "272根起仅当20日对数收益波动低于过去252个读数的中位数持有。",
    """if i<20:return 0
s.vols.append(np.std(np.log(np.array(C[-20:])/C[-21:-1]),ddof=1))
return int(i>=271 and s.vols[-1]<np.median(s.vols[-252:]))""",
)
add(
    "exposure",
    "ATRSizing",
    "真实波幅风险预算",
    "220根起按1%价格风险除以20日 Wilder 真实波幅调整敞口，上限100%。",
    """if not i:return 0
x=max(h-l,abs(h-C[-2]),abs(l-C[-2]))
s.vols.append(x)
if i==20:s.atr=np.mean(s.vols)
if i>20:s.atr=(1-1/20)*s.atr+1/20*x
if i<219:return 0
return min(.01/(s.atr/c),1) if s.atr else 1""",
)
add(
    "trendrules",
    "TrendEnsemble",
    "四均线趋势表决",
    "200根起按收盘高于50、100、150、200日均线的比例持仓。",
    """if i<199:return 0
return sum(c>sum(C[-n:])/n for n in (50,100,150,200))/4""",
)
add(
    "extras",
    "BreakoutEnsemble",
    "四路通道持仓表决",
    "201根起分别突破前20、50、100、200日高点锁存，跌破半窗低点退出，按激活比例持仓。",
    """if i<200:return 0
if i==200:s.states=[0,0,0,0]
for j,n in enumerate((20,50,100,200)):
    if c>max(H[-n-1:-1]):s.states[j]=1
    if c<min(L[-n//2-1:-1]):s.states[j]=0
return sum(s.states)/4""",
)
add(
    "extras",
    "ElderRay",
    "空头力量回升",
    "78根起EMA13上升且低价在均线下方、负偏离收窄时入场，均线转降退出。",
    """if i<12:return 0
old=s.prev
s.prev=np.mean(C) if i==12 else (1-1/7)*old+c/7
bear=l-s.prev
enter=i>=77 and s.prev>old and bear<0 and bear>s.bottom
leave=s.prev<old
s.bottom=bear""",
)
add(
    "extras",
    "FaberTiming",
    "已结束月份趋势",
    "253根起用上个已结束月份的末收盘与十个已结束月份的末收均值比较。",
    """if i and s.month!=(day.year,day.month):s.vols.append(C[-2])
s.month=(day.year,day.month)
return int(i>=252 and len(s.vols)>=10 and s.vols[-1]>sum(s.vols[-10:])/10)""",
)
add(
    "reversion",
    "StochasticReversion",
    "低位双慢线交叉",
    "20根起14日区间位置连续两次三日平滑，两线低于20且慢K上穿慢D时入，慢K超过80出。",
    """if i<13:return 0
a=min(L[-14:])
b=max(H[-14:])
s.vols.append(100*(c-a)/(b-a) if b>a else float('nan'))
if i<15:return 0
k=sum(s.vols[-3:])/3
s.slow.append(k)
d=sum(s.slow[-3:])/3
enter=i>=19 and k<20 and d<20 and k>d and s.prev<=s.bottom
leave=k>80
s.prev,s.bottom=k,d""",
)
add(
    "trendrules",
    "IchimokuCloud",
    "滞后云顶双重过滤",
    "78根起收盘高于26日前计算的云顶，且当前9日区间中点高于26日区间中点才持有。",
    """if i<77:return 0
a=(max(H[-9:])+min(L[-9:]))/2
b=(max(H[-26:])+min(L[-26:]))/2
u=(max(H[-35:-26])+min(L[-35:-26])+max(H[-52:-26])+min(L[-52:-26]))/4
w=(max(H[-78:-26])+min(L[-78:-26]))/2
return int(a>b and c>max(u,w))""",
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
            n for n in ast.parse(raw).body if isinstance(n, ast.ClassDef) and n.name == name[1:]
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
        self.last_weight=0

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        if w==self.last_weight:return
        self.last_weight=w
        self.order_target_size(target=int(self.broker.getvalue()*w/c))
"""
        row.update(
            author=author,
            sourceClass=cls.name,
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
