"""Build reviewed daily single-stock exposure ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

A = "whchien"
PROJECTS = {
    A: (
        "ai-trader",
        "7681fe331fb638beab1ae20d3552c802bbaa9174",
        "fe3eea6c599e23a00c08c5f5cb2320c30adc8f8687db5fcec9b79a662c53ff6b",
        "whchien / ai-trader contributors",
        "GPL-3.0-only",
        "WCClassic",
    )
}
BASE = "ai_trader/backtesting/strategies/"
IND = BASE + "indicators.py"
PARENT = BASE + "base.py"
SIZER = "ai_trader/utils/backtest.py"
FILES = {A: ("LICENSE", PARENT, SIZER)}
RISK = "标准化研究回放，原成本及收益不可直接比较。保留原版按可用现金95%除以收盘价买入小数股，持仓信号离场全平，次开市价。原默认单边0.1425%，平台0.05%，费用会改变后续股数。跳空可能拒单，无额外滑点或强平，不代表可投资业绩。"
COSTS = {A: "来自经典规则模块，不使用机器学习。"}
DISCLOSURES = {
    "MomentumStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为52/0、52/0、37/0、95/0、105/0。两档演示最低权益约9610、96099，三组10万探针最低约57274。有场景权益不足初始资金七成，回撤风险高。",
    "ROCStochStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/0、1/0、0/0、0/0、4/0。两档演示最低权益约7038、70376，三组10万探针最低约80090。部分样本成交稀疏。",
    "ROCMAStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为16/0、16/0、9/0、39/0、29/0。两档演示最低权益约9769、97689，三组10万探针最低约69498。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "VCPStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、4/0、0/0、0/0。两档演示最低权益约10000、100000，三组10万探针最低约85269。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
    "AlphaRSIProStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、0/0、3/0、1/0。两档演示最低权益约10000、100000，三组10万探针最低约80123。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
}
RULES = {
    "MomentumStrategy": (
        "momentum",
        "动量入场均线离场",
        "14根收盘动量为正时买入，收盘低于50日均线退出。即使低于均线也可重新入场。",
        None,
    ),
    "ROCStochStrategy": (
        "roc",
        "正动量随机低位",
        "12日ROC为正且随机指标慢K低于20买入，ROC为负且慢K高于80退出。两档演示仅买入未平仓，未完成交易闭环。",
        None,
    ),
    "ROCMAStrategy": (
        "roc",
        "动量过滤双均线交叉",
        "12日ROC为正且10日均线上穿30日线买入，ROC为负或均线下穿退出。按原代码要求交叉当天。",
        None,
    ),
    "VCPStrategy": (
        "vcp",
        "量价收缩后创新高",
        "近五根有量价同步收缩、收盘百日新高、量能达标、量价乘积超200万且高于250日线并满足窄幅条件才买，低于60日线离场。",
        "VCPPattern",
    ),
    "AlphaRSIProStrategy": (
        "alpharsi_pro",
        "波动调节平滑相对强弱",
        "ATR相对均值调整超买超卖线，平滑RSI上穿下界且趋势均线上行买入，下穿上界且趋势非上行退出。",
        "AlphaRSIPro",
    ),
}


def extract(blob, path, name):
    return next(
        n for n in ast.parse(blob(path)).body if isinstance(n, ast.ClassDef) and n.name == name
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
    for name, (module, title, note, indicator) in RULES.items():
        path = BASE + "classic/" + module + ".py"
        paths = (*FILES[owner], path, *([IND] if indicator else []))
        files = {file: digest(blob(file)) for file in paths}
        cls = extract(blob, path, name)
        lines = f"策略源文件第{cls.lineno}–{cls.end_lineno}行。"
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
        nodes = [extract(blob, PARENT, "BaseStrategy")]
        if indicator:
            nodes.append(extract(blob, IND, indicator))
        nodes.append(cls)
        reference = "import backtrader as bt\n" + ast.unparse(
            ast.Module(body=nodes, type_ignores=[])
        )
        cls.name = key
        cls.bases = ast.parse("class X(bt.Strategy):pass").body[0].bases
        cls.body.insert(
            0,
            ast.parse(
                "def start(self):\n    self.setsizer(bt.sizers.PercentSizer(percents=95))"
            ).body[0],
        )
        for node in nodes[1:]:
            for n in ast.walk(node):
                if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(n):
                    n.body.pop(0)
            for n in ast.walk(node):
                if isinstance(n, ast.ExceptHandler):
                    n.body = [s for s in n.body if not ast.unparse(s).startswith("logger.warning(")]
        logic = ast.unparse(ast.Module(body=nodes[1:], type_ignores=[]))
        aux = (
            f"# Indicator: https://github.com/{owner}/{repo}/blob/{commit}/{IND}#L{nodes[1].lineno}-L{nodes[1].end_lineno}\n"
            if indicator
            else ""
        )
        row.update(
            author=author,
            sourceFunction=name,
            sourceLines=[cls.lineno, cls.end_lineno],
            sourceSha256=files[path],
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}#L{cls.lineno}-L{cls.end_lineno}
{aux}# Author: {author}
# Modified for StockLab 2027-01-01: inline indicators, omit logging, install original percent sizer.
# GPLv3, no warranty. See LICENSE and https://www.gnu.org/licenses/gpl-3.0.html
import backtrader as bt
{logic}
""",
        )
        yield (
            {
                "owner": owner,
                "revision": commit,
                "name": name,
                "path": path,
                "sha256": files[path],
                "reason": "reviewed",
                "id": row["id"],
            },
            row,
            reference,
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
