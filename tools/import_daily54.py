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

A = "ZKLOCK"
PROJECTS = {
    A: (
        "duckling",
        "feb8b9a38934416ff8354ba2488f2267c9455b77",
        "a6cba85bc92e0cff7a450b1d873c0eaa2e9fc96bf472df0247a26bec77bf3ff9",
        "Frank36512 / ZKLOCK/duckling contributors",
        "Apache-2.0",
        "Duckling",
    )
}
HELPER = "strategies/strategy_helpers.py"
FILES = (
    "LICENSE",
    HELPER,
    "business/backtest_engine.py",
    "ui/backtest_panel.py",
    "ui/comparison_panel.py",
    "config/config.yaml",
)
RISK = "标准化研究回放，原成本及收益不可直接比较。来源筛查时0星。收盘判断，次开市价。原版按信号收盘价记录入场基准，涉及止损时按日线条件判断，无盘中保护。原回测器默认单边0.03%，配置文件0.02%，面板初值0.1%，平台默认0.05%，影响后续股数。上游回测虽列滑点和印花税但未执行，两端均未加。跳空或低资金可能拒单，不代表可投资业绩。"
LOT = "按现金95%除收盘价向下取百股，至少委托100股，资金不足也会尝试。"
STRICT = "按现金95%除收盘价向下取百股，不足一手跳过。"
NINETY = STRICT.replace("95%", "90%")
DISCLOSURES = {
    "AlphaArbitrageStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/0、20/0、16/0、34/0、21/0。两档演示最低权益约9823、96816，三组10万探针最低约56318。有场景权益不足初始资金七成，回撤风险高。",
    "ATRBreakoutStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、0/0、0/0、15/0。两档演示最低权益约10000、100000，三组10万探针最低约74125。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
    "BollingerBandsStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为27/15、62/0、23/0、114/0、55/0。两档演示最低权益约5761、30747，三组10万探针最低约23577。有场景权益不足初始资金七成，回撤风险高。",
    "CCIStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/8、36/0、28/0、26/0、32/0。两档演示最低权益约5978、33330，三组10万探针最低约47302。有场景权益不足初始资金七成，回撤风险高。",
    "DMIStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为18/0、18/0、21/0、35/0、27/0。两档演示最低权益约9267、89935，三组10万探针最低约79932。",
    "DualMAEnhancedStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为10/0、10/0、9/0、39/0、27/0。两档演示最低权益约9750、95242，三组10万探针最低约30304。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MAVolumeStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、0/0、0/0、4/0。两档演示最低权益约10000、100000，三组10万探针最低约97872。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
    "MeanReversionStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为2/0、31/0、36/0、54/0、42/0。两档演示最低权益约9916、98105，三组10万探针最低约50921。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MomentumBreakoutStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为36/0、36/0、36/0、26/0、20/0。两档演示最低权益约10000、100000，三组10万探针最低约55828。有场景权益不足初始资金七成，回撤风险高。",
    "OBVStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为116/0、116/0、46/0、38/0、40/0。两档演示最低权益约9670、94870，三组10万探针最低约73006。",
    "SupportResistanceStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、2/0、6/0、0/0。两档演示最低权益约10000、100000，三组10万探针最低约93639。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
    "TrendStrengthStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为34/0、34/0、25/0、29/0、19/0。两档演示最低权益约9390、91424，三组10万探针最低约69933。有场景权益不足初始资金七成，回撤风险高。",
    "TurtleTradingStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为62/0、62/0、17/0、37/0、33/0。两档演示最低权益约9501、92595，三组10万探针最低约73144。",
}
RULES = {
    "AlphaArbitrageStrategy": (
        "alpha_arbitrage",
        "价格偏离与再平衡",
        NINETY
        + "均线偏离及动量评分配合趋势、RSI与再平衡计数入场，评分回落、止盈止损或跌离均线平仓。只做多，无套利对冲或基本面输入。",
    ),
    "ATRBreakoutStrategy": (
        "atr_breakout",
        "前高加波幅突破",
        LOT + "收盘超前高加两倍ATR买，跌破前低减两倍ATR或三倍ATR跟踪线清仓。",
    ),
    "BollingerBandsStrategy": (
        "bollinger",
        "中轨连续减半",
        LOT
        + "触下轨买，触上轨全卖，否则收在中轨或以上且总根数超过10则逐日卖一半向下取整，可剩1股。",
    ),
    "CCIStrategy": (
        "cci",
        "顺势指数超卖修复",
        LOT + "CCI从超卖区回升买，从超买区回落或跌破信号价止损线卖。",
    ),
    "DMIStrategy": (
        "dmi",
        "方向交叉与强度衰减",
        LOT + "正向DI上穿负向DI且ADX达强势条件买，反向交叉、ADX低位下降或止损卖。",
    ),
    "DualMAEnhancedStrategy": (
        "dual_ma_enhanced",
        "均线交叉四项确认",
        STRICT
        + "均线金叉且量能、动量、MACD、趋势至少三项通过买，反向交叉、回撤、止损、跌离慢线或动量转弱卖。",
    ),
    "MAVolumeStrategy": (
        "ma_volume",
        "放量均线交叉",
        LOT + "放量与均线金叉同时出现才买，死叉或信号价止损卖。",
    ),
    "MeanReversionStrategy": (
        "mean_reversion",
        "偏离强度动态仓位",
        "标准分低于阈值且接近下轨买，现金比例为50%加绝对标准分超过2的部分乘15%，上限95%，向下取百股，不足跳过。回归、止盈止损、超期或上破上轨平仓。平价窗口有零标准差风险。",
    ),
    "MomentumBreakoutStrategy": (
        "momentum_breakout",
        "突破动量六项计票",
        STRICT
        + "新高、放量、ROC、RSI、趋势与价格位置满足四项即买，无须实际创新高。回撤、止损、动量反转、过热、跌离均线或盈利缩量卖。",
    ),
    "OBVStrategy": (
        "obv",
        "量潮与价格背离",
        LOT + "量潮上穿自身均线且价格在均线上方买，下穿、盈利后量价背离或止损卖。",
    ),
    "SupportResistanceStrategy": (
        "support_resistance",
        "限幅放量破阻力",
        STRICT
        + "放量突破前高且幅度受限、价格在均线上、RSI未过热时买，回撤、止损、跌回阻力下、盈利后过热或缩量下跌、趋势走弱时卖。",
    ),
    "TrendStrengthStrategy": (
        "trend_strength",
        "趋势强度递增",
        NINETY
        + "ADX强且上升，正向趋势再由方向差或均线确认买。方向反转、强度走弱、止盈止损或跌离均线卖。",
    ),
    "TurtleTradingStrategy": (
        "turtle_trading",
        "日高突破与日低退出",
        LOT + "当日最高突破前高买，最低跌破跟踪ATR线或此前低点卖，均待收盘确认。",
    ),
}
IMPORTS = """import backtrader as bt
import logging
import numpy as np
logger = logging.getLogger(__name__)
"""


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
    for name, (module, title, note) in RULES.items():
        path = f"strategies/{module}_strategy.py"
        cls = extract(blob, path, name)
        files = {file: digest(blob(file)) for file in (*FILES, path)}
        key = framework + "_" + name
        lines = f"策略源文件第{cls.lineno}–{cls.end_lineno}行。"
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            RISK + lines + note + DISCLOSURES.get(name, ""),
            framework,
        )
        nodes = [extract(blob, HELPER, "StrategyMixin")]
        if name == "OBVStrategy":
            nodes.append(extract(blob, path, "OBVIndicator"))
        nodes.append(cls)
        reference = IMPORTS + ast.unparse(ast.Module(body=nodes, type_ignores=[]))
        cls.name = key
        cls.body = [
            n
            for n in cls.body
            if not (isinstance(n, ast.FunctionDef) and n.name == "get_params_info")
        ]
        for node in nodes:
            for n in ast.walk(node):
                if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(n):
                    n.body.pop(0)
        logic = IMPORTS + ast.unparse(ast.Module(body=nodes, type_ignores=[]))
        notice = "# Apache-2.0, no warranty. See docs/licenses/Apache-2.0.txt and https://www.apache.org/licenses/LICENSE-2.0"
        row.update(
            author=author,
            sourceFunction=name,
            sourceLines=[cls.lineno, cls.end_lineno],
            sourceSha256=files[path],
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}#L{cls.lineno}-L{cls.end_lineno}
# Author: {author}
# Modified for StockLab 2027-01-01: inline StrategyMixin, rename class, omit UI metadata and docstrings.
{notice}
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
        collect=lambda root: {"entries": [r for _, r, _ in records(owner, root)]},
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
