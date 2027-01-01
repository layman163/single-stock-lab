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
B = "JavaLuSir"
PROJECTS[A] = (*PROJECTS[A][:-1], "WCSignals")
PROJECTS[B] = (
    "backtrader_web",
    "1e47d24d655e0b2b074d8004ffbe36cd9c0a7d0f",
    "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    "JavaLuSir / backtrader_web contributors",
    "Apache-2.0",
    "BTWeb",
)
FILES[B] = ("LICENSE", "btweb/backtest.py")
COSTS[B] = (
    "标准化研究回放，原成本及收益不可直接比较。来源筛查时1星。次开市价，原默认单边0.1%，平台0.05%，费用影响后续股数。跳空可能拒单，无额外滑点或强平，不代表可投资业绩。"
)
DISCLOSURES = {
    "TripleRsiStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为10/0、10/0、4/0、1/0、0/0。两档演示最低权益约10000、100000，三组10万探针最低约76122。部分样本成交稀疏。",
    "MACDStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为66/0、66/0、19/0、0/0、8/0。两档演示最低权益约9232、92322，三组10万探针最低约90243。部分样本成交稀疏。",
    "RiskAverseStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为17/0、17/0、4/0、8/0、3/0。两档演示最低权益约5199、51988，三组10万探针最低约80948。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "PGTrendBreakoutATR": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为18/0、18/0、9/0、7/0、6/0。两档演示最低权益约10000、100000，三组10万探针最低约96820。部分样本成交稀疏。",
}
RULES = {
    "TripleRsiStrategy": (
        A,
        "rsi",
        "三周期强弱确认与自然日退出",
        "120日RSI高于55、60日低于75、20日连续三根高于55且比两根前提升超过2%买入。自委托日起超过60个自然日且收盘低于60日均线才平仓。",
        ("TripleRSI",),
    ),
    "MACDStrategy": (
        A,
        "macd",
        "双线正区间金叉",
        "MACDEXT双线严格为正且金叉买入，死叉清仓。使用TA-Lib三段EMA。",
        (),
    ),
    "RiskAverseStrategy": (
        A,
        "risk_averse",
        "低波动近期新高与双条件退场",
        "20日蜡烛路径波动低于8%、近五收盘触百日高、五日均量超过十万、60日振幅比低于30%才买，至少两项失效才退出。",
        ("RecentHigh", "DailyCandleVolatility", "AverageVolatility", "DiffHighLow"),
    ),
    "PGTrendBreakoutATR": (
        B,
        "pg_trend_breakout_atr",
        "长趋势突破与收盘跟踪",
        "收盘高于EMA200并突破前55根高点入场，按权益1%除三倍ATR和95%资金上限折整股，资金允许时最少一股。收盘低于前20根低点或入场后高水位减三倍ATR退出，无盘中止损。",
        (),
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
    for name, (who, module, title, note, indicators) in RULES.items():
        if owner != who:
            continue
        path = (BASE + "classic/" if owner == A else "strategies/") + module + ".py"
        paths = (*FILES[owner], path, *([IND] if indicators else []))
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
            (RISK if owner == A else "") + COSTS[owner] + lines + note + DISCLOSURES.get(name, ""),
            framework,
        )
        nodes = [extract(blob, IND, i) for i in indicators] + [cls]
        imports = "import backtrader as bt\n"
        original = []
        if owner == A:
            original.append(extract(blob, PARENT, "BaseStrategy"))
        else:
            imports += "import math\n"
            wrapper = next(
                n
                for n in ast.parse(blob("btweb/backtest.py")).body
                if isinstance(n, ast.FunctionDef) and n.name == "_wrap_strategy"
            )
            original.append(wrapper)
        reference = imports + ast.unparse(ast.Module(body=original + nodes, type_ignores=[]))
        if owner == B:
            reference += f"\n{name}=_wrap_strategy({name})"
        cls.name = key
        cls.bases = ast.parse("class X(bt.Strategy):pass").body[0].bases
        cls.body.insert(
            0,
            ast.parse(
                "def start(self):\n    self.setsizer(bt.sizers.PercentSizer(percents=95))"
            ).body[0],
        )
        for node in nodes:
            for n in ast.walk(node):
                if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(n):
                    n.body.pop(0)
        logic = imports + ast.unparse(ast.Module(body=nodes, type_ignores=[]))
        aux = "".join(
            f"# Indicator: https://github.com/{owner}/{repo}/blob/{commit}/{IND}#L{n.lineno}-L{n.end_lineno}\n"
            for n in nodes[:-1]
        )
        notice = (
            "GPLv3, no warranty. See LICENSE and https://www.gnu.org/licenses/gpl-3.0.html"
            if owner == A
            else "Apache-2.0, no warranty. See docs/licenses/Apache-2.0.txt and https://www.apache.org/licenses/LICENSE-2.0"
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
# {notice}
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


def combined(owner, root):
    import import_daily51

    rows = [row for _, row, _ in records(owner, root)]
    if owner == A:
        rows.extend(import_daily51.importer(owner).collect(root)["entries"])
    return rows


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {"entries": combined(owner, root)},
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
