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

OWNER = "244196806qq"
PROJECTS = {
    OWNER: (
        "quant-research-platform",
        "19c49e186681201bd5efc6616d0bda997f9b904b",
        "06bea2c6e78c2083bd217a782c94b2d59195e94b133ecef1e953ef5ac2da5c0d",
        "Devin Liang",
        "MIT",
        "LiangDaily",
    )
}
FILES = {OWNER: ("LICENSE", "src/indicators.py", "src/backtest.py", "src/position_sizing.py")}
RISK = prior.RISK
COSTS = {
    OWNER: "原 simulate_strategy 默认单股手工权重1、每日固定敞口、禁杠杆，原始信号裁至0至1，预热期默认满仓。所选收盘同时作为 Adj Close；原版按前日权重乘收盘收益，默认零费用及滑点、无整手门槛。"
}
DISCLOSURES = {
    "Lma": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为262/4、648/17、545/4、567/9、559/9。两档演示最低权益约7099、68211，三组10万探针最低约49001。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Lzscore": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为64/12、52/358、63/34、58/37、53/34。两档演示最低权益约8014、79993，三组10万探针最低约23815。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Lrsi": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为67/4、229/31、206/21、243/35、172/38。两档演示最低权益约2672、28073，三组10万探针最低约23708。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Lrolling_std": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为392/3、918/11、653/4、683/2、671/0。两档演示最低权益约8783、85523，三组10万探针最低约40620。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Lewma": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/3、2/11、3/0、3/1、126/19。两档演示最低权益约8035、78205，三组10万探针最低约34226。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {}


def add(name, title, note, step):
    RULES["L" + name] = (OWNER, "src/strategies.py", title, note, step)


add(
    "ma",
    "三均线顺序降仓",
    "10日均线低于50日降至75%，低于200日覆盖为50%，50日低于200日再覆盖为25%。",
    """a=sum(C[-10:])/10
b=sum(C[-50:])/50 if i>=49 else float('nan')
d=sum(C[-200:])/200 if i>=199 else float('nan')
return .25 if b<d else .5 if a<d else .75 if a<b else 1""",
)
add(
    "zscore",
    "价格标准分过热清仓",
    "20日样本标准分高于2清仓，低于负2的原始两倍信号按原引擎默认上限回到满仓。",
    """if i<19:return 1
x=C[-20:]
return 0 if c-np.mean(x)>2*np.std(x,ddof=1) and max(x)>min(x) else 1""",
)
add(
    "rsi",
    "涨跌均值过热留底仓",
    "14日简单均值 RSI 超过70保留20%，低于30时原始两倍信号按默认上限回到满仓。",
    """if i<14:return 1
d=np.diff(C[-15:])
up=sum(max(t,0) for t in d)
down=sum(max(-t,0) for t in d)
return .2 if 3*up>7*down else 1""",
)
add(
    "rolling_std",
    "收益波动四级敞口",
    "20日简单收益样本波动超过1%、2%、3%依次降至75%、50%、25%。",
    """if i<19:return 1
x=[C[j]/C[j-1]-1 if j else 0 for j in range(i-19,i+1)]
u=np.std(x,ddof=1)
return .25 if u>.03 else .5 if u>.02 else .75 if u>.01 else 1""",
)
add(
    "ewma",
    "收益指数加权波动异常减半",
    "按跨度20的偏差修正指数加权收益标准差判断，超过自身百日均值1.5倍时减半。",
    """if not i:
    s.mass=s.mass2=1
    s.sx=s.xx=0
    s.hist=[]
    return 1
q=19/21
r=c/C[-2]-1
s.mass=q*s.mass+1
s.mass2=q*q*s.mass2+1
s.sx=q*s.sx+r
s.xx=q*s.xx+r*r
w=s.mass
u=(max(0,w*s.xx-s.sx*s.sx)/(w*w-s.mass2))**.5
s.hist.append(u)
return .5 if i>=100 and u>1.5*sum(s.hist[-100:])/100 else 1""",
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
            if isinstance(n, ast.FunctionDef) and n.name == name[1:] + "_strategy"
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
