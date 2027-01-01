"""Build reviewed daily single-stock exposure ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

import import_daily46 as previous
from import_daily35 import Q
from import_daily45 import BASE, OWNER
from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

A = "aryangorde8"
PROJECTS = {
    Q: (*previous.PROJECTS[Q][:-1], "LudoonCalendar"),
    OWNER: (*previous.PROJECTS[OWNER][:-1], "LabFlow"),
    A: (
        "quantlab",
        "caa394ac1f673b2999574010a9a7e47b612701c7",
        "1e25c7b3dfc7d62cec4340a9c5689b29db55afbb03857d334d3e06ccd9bc5b75",
        "Aryan Gorde",
        "MIT",
        "GordeWeights",
    ),
}
FILES = {**previous.FILES, A: ("LICENSE", "quantlab/backtest.py", "run_research.py")}
RISK = previous.RISK
COSTS = {
    **previous.COSTS,
    A: "仅复现单序列风险资产目标函数。原函数将收盘目标后移一天，原收益按换手收0.1%。平台按信号日目标逐日定股，次开交易，不重复滞后。原研究另用三倍杠杆基金和防御性债券，本条不含杠杆、债券或闲资收益，不能代表原组合。",
}
DISCLOSURES = {
    "Qturn_of_month": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为105/39、59/142、66/75、46/114、28/130。两档演示最低权益约8837、86417，三组10万探针最低约70588。部分场景拒单多于成交，结果受执行限制影响大。",
    "BCMFTrend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为52/17、12/37、8/9、0/23、4/21。两档演示最低权益约9661、94356，三组10万探针最低约62549。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Avol_managed_regime": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为57/6、60/14、34/7、64/12、22/38。两档演示最低权益约9388、91296，三组10万探针最低约69474。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Atrend_ladder_vt": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为13/5、12/63、11/48、28/42、38/52。两档演示最低权益约9464、98558，三组10万探针最低约68543。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}
VOL = """if i:s.vols.append(c/C[-2]-1)
if i<504:return 0
short=np.std(s.vols[-20:],ddof=1)
long=np.std(s.vols,ddof=1)
"""
RULES = {
    "Qturn_of_month": (
        Q,
        "strategies/more.py",
        "跨月自然日持有",
        "按已到达日线的自然日号，28日起至翌月3日持有，不提前猜测最后一个交易日。",
        "return int(day.day>=28 or day.day<=3)",
    ),
    "BCMFTrend": (
        OWNER,
        BASE + "volumerules.py",
        "量加权收盘位置",
        "20日收盘在各自日内区间相对中点的位置按成交量加权，正值持有，否则清仓。无振幅贡献零，不代表真实资金流。",
        """s.vols.append(((c-l)-(h-c))/(h-l)*v if h>l else 0.)
return int(i>=19 and sum(s.vols[-20:])>0)""",
    ),
    "Avol_managed_regime": (
        A,
        "quantlab/strategies.py",
        "长趋势与扩展波动比",
        "至少504个日收益样本。高于200日均线时，按全部已到达收益的样本波动与20日波动之比配置，最高100%。",
        VOL
        + """if c<=sum(C[-200:])/200:return 0
return min(1,long/short) if short else int(long>0)""",
    ),
    "Atrend_ladder_vt": (
        A,
        "quantlab/strategies.py",
        "双速恢复与条件降仓",
        "至少504个收益样本。高于50或200日均线任一条就持有，20日波动超过扩展波动的1.25倍才按长短波动比降仓。",
        VOL
        + """if c<=min(sum(C[-200:])/200,sum(C[-50:])/50):return 0
return 1 if short<=1.25*long else long/short""",
    ),
}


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
            if isinstance(n, ast.ClassDef if owner == OWNER else ast.FunctionDef)
            and n.name == name[1:]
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
        init = "" if owner in (Q, A) else "        self.last_weight=0\n"
        guard_change = (
            ""
            if owner in (Q, A)
            else "        if w==self.last_weight:return\n        self.last_weight=w\n"
        )
        strategy = f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()
{init}
    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
{guard_change}        self.order_target_size(target=int(self.broker.getvalue()*w/c))
"""
        row.update(
            author=author,
            **({"sourceClass": cls.name} if owner == OWNER else {"sourceFunction": cls.name}),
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
            + (
                previous.importer(owner).collect(root)["entries"]
                if owner in previous.PROJECTS
                else []
            )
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
