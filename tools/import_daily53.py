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

A = "breeze101792"
PROJECTS = {
    A: (
        "TradeBot",
        "da4d6f03e2f113b4e416df6d819f7af34010eaa4",
        "7fcd0273bd9e31ee3379460c7261f99fde884e5b2f852e1ab140ef3b9d3bea4a",
        "Shaowu / breeze101792",
        "MIT",
        "TradeBotDaily",
    )
}
PARENT = "strategy/basic/basicstrategy.py"
MOVE = "strategy/basic/movingprofit.py"
CONFIG = "core/config.py"
RISK = "标准化研究回放，原成本及收益不可直接比较。来源筛查时0星，规则驱动，无训练模型。20日均量至少5万才入场，可用现金80%按收盘折整股。收盘触发固定止损或策略退出则全平，跟踪止盈或跟踪止损则减仓，次开市价，非盘中保护。减仓向上取整五分之一，不足5股或向下取整部分市值不足1000则全平。保留原次开不利滑点0.1%并裁至日高低，单边佣金原0.1%、平台默认0.05%，影响后续仓位。跳空可能拒单，不代表可投资业绩。"
DISCLOSURES = {
    "AdaptiveTrendStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为16/0、16/0、13/0、37/0、35/0。两档演示最低权益约9724、97238，三组10万探针最低约58012。有场景权益不足初始资金七成，回撤风险高。",
    "ATRTrendStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为36/0、36/0、17/0、19/0、7/0。两档演示最低权益约9940、99403，三组10万探针最低约70401。部分样本成交稀疏。",
    "ConfluenceStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为16/0、16/0、13/0、39/0、21/0。两档演示最低权益约9486、94845，三组10万探针最低约71194。",
    "CycleBuyStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/0、12/0、8/0、22/0、18/0。两档演示最低权益约7718、77093，三组10万探针最低约57684。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "DonchianStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/0、12/0、13/0、37/0、27/0。两档演示最低权益约9382、93796，三组10万探针最低约60230。有场景权益不足初始资金七成，回撤风险高。",
    "DualMomentumStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为16/0、16/0、21/0、7/0、2/0。两档演示最低权益约9160、91604，三组10万探针最低约81884。部分样本成交稀疏。",
    "DualThrustStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为144/0、144/0、39/0、46/0、68/0。两档演示最低权益约10000、100000，三组10万探针最低约63814。有场景权益不足初始资金七成，回撤风险高。",
    "KeltnerChannelStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为14/0、14/0、9/0、35/0、21/0。两档演示最低权益约9318、93157，三组10万探针最低约47881。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "KeltnerHPStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为10/0、10/0、9/0、7/0、8/0。两档演示最低权益约10000、100000，三组10万探针最低约58721。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "TripleDenoiseStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为10/0、10/0、9/0、25/0、17/0。两档演示最低权益约9762、97603，三组10万探针最低约27724。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "ParabolicSARStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为122/0、122/0、61/0、50/0、54/0。两档演示最低权益约4715、46921，三组10万探针最低约81693。有场景权益不足初始资金七成，回撤风险高。",
    "VolatilityBreakoutStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为80/0、80/0、53/0、58/0、88/0。两档演示最低权益约10000、100000，三组10万探针最低约73028。",
    "BreakoutMomentumStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为47/0、90/0、59/0、77/0、43/0。两档演示最低权益约9772、97709，三组10万探针最低约62785。有场景权益不足初始资金七成，回撤风险高。",
    "BollingerMeanReversionStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为30/0、30/0、34/0、50/0、38/0。两档演示最低权益约3892、38792，三组10万探针最低约33943。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {
    "AdaptiveTrendStrategy": (
        "ai/adaptive",
        "均线上方动量差",
        "站上趋势均线且MACD主线高于信号线买，跌破均线平。",
    ),
    "ATRTrendStrategy": (
        "ai/atrtrend",
        "多日趋势与ATR抬止损",
        "连续收于均线上且MACD为正买，跌破均线平。每次基础判断后再用收盘减ATR倍数上移止损。",
    ),
    "ConfluenceStrategy": (
        "ai/confluence",
        "五路投票",
        "当日窗口重估的HP尾段、均线斜率、MACD、ADX配合价格及量能投票，高票入低票退。",
    ),
    "CycleBuyStrategy": (
        "ai/cycle_buy",
        "趋势内周期低点",
        "当日窗口重估的HP尾段上行且收盘相对滞后均线偏低买，趋势失效退。",
    ),
    "DonchianStrategy": ("ai/donchian", "前高低通道", "收盘突破此前高点买，跌破此前低点退。"),
    "DualMomentumStrategy": (
        "ai/dualmomentum",
        "绝对动量与均线",
        "收盘高于回看起点和均线买，任一不满足平。无跨资产排名。",
    ),
    "DualThrustStrategy": (
        "ai/dualthrust",
        "最大单日振幅突破",
        "用含当日窗口内最大单根高低差构建开盘上下轨，收盘上破买下破卖。",
    ),
    "KeltnerChannelStrategy": (
        "ai/keltner",
        "指数均线波幅带",
        "收盘突破EMA加ATR倍数买，跌破下轨平。",
    ),
    "KeltnerHPStrategy": (
        "ai/keltner_hp",
        "平滑端点波幅带",
        "滚动HP端点突破EMA加ATR倍数买，跌破下轨平。",
    ),
    "TripleDenoiseStrategy": (
        "ai/multi_denoise",
        "三重趋势确认",
        "滚动HP上行、卡尔曼值高于EMA、EMA上行全满足买，至多一票退。",
    ),
    "ParabolicSARStrategy": ("ai/psar", "抛物转向与分批退出", "收盘高于SAR买，低于SAR平。"),
    "VolatilityBreakoutStrategy": (
        "ai/volbreakout",
        "昨波幅与趋势突破",
        "收盘超开盘加昨日ATR倍数并高于EMA买，跌破开盘下轨或EMA平。",
    ),
    "BreakoutMomentumStrategy": (
        "candidate/bm",
        "量能与前高",
        "短均量达标且突破此前最高价买，仅由基础止损及跟踪机制卖出。",
    ),
    "BollingerMeanReversionStrategy": (
        "candidate/bmr",
        "下轨回归与分批退出",
        "收盘触布林下轨买，回中轨退。",
    ),
}
IMPORTS = """import backtrader as bt
import numpy as np
from math import ceil, floor
"""
STUB = """
class AppConfigManager:
    def get(self,key):
        return {'stock.lot_unit':1,'stock.cash_min_per_trade':1000}[key]
def dbg_trace(*args,**kwargs): pass
dbg_debug=dbg_info=dbg_warning=dbg_error=dbg_trace
"""


class DailyBody(ast.NodeTransformer):
    """Strip the logging-only branches, preserving original decision order."""

    def visit_Expr(self, node):
        if ast.unparse(node).startswith("dbg_"):
            return None
        return self.generic_visit(node)

    def visit_Assign(self, node):
        if ast.unparse(node.targets[0]) in {"log_message", "ori_stop_loss", "ori_trailing_stop"}:
            return None
        return self.generic_visit(node)

    def visit_AugAssign(self, node):
        if ast.unparse(node.target) == "log_message":
            return None
        return self.generic_visit(node)

    def visit_If(self, node):
        self.generic_visit(node)
        if not node.body and not node.orelse:
            return None
        return node

    def visit_Attribute(self, node):
        if ast.unparse(node) == "super().next":
            return ast.parse("self.manage_position", mode="eval").body
        return self.generic_visit(node)


def flatten(moving, cls):
    # Only expose the concrete class to Studio. Resolve inherited defaults from
    # the pinned AST without evaluating any upstream code in the importer.
    cls.bases = moving.bases
    params = next(
        n
        for n in moving.body
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "params"
    )
    defaults = dict(ast.literal_eval(params.value))
    own = next(
        n for n in cls.body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "params"
    )
    for pair in own.value.elts:
        key = ast.literal_eval(pair.elts[0])
        value = pair.elts[1]
        if ast.unparse(value) != f"MovingProfitStrategy.params.{key}":
            defaults[key] = ast.literal_eval(value)
    own.value = ast.parse(repr(tuple(defaults.items())), mode="eval").body
    override = any(isinstance(n, ast.FunctionDef) and n.name == "next" for n in cls.body)
    for n in moving.body:
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) in ("NAME", "params"):
            continue
        if isinstance(n, ast.FunctionDef) and n.name == "next" and override:
            n.name = "manage_position"
        cls.body.append(n)
    DailyBody().visit(cls)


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
    defaults = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in ast.walk(ast.parse(blob(CONFIG)))
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id in ("lot_unit", "cash_min_per_trade")
    }
    if defaults != {"lot_unit": 1, "cash_min_per_trade": 1000}:
        raise ValueError(defaults)
    for name, (module, title, note) in RULES.items():
        path = "strategy/" + module + ".py"
        cls = extract(blob, path, name)
        moving = extract(blob, MOVE, "MovingProfitStrategy")
        paths = ["LICENSE", PARENT, MOVE, CONFIG, "backtest/backtest.py", path]
        nodes = [moving]
        for dep, file in (("HPFilter", "ai/hptrend"), ("KalmanFilter1D", "ai/slopetrend")):
            if any(isinstance(n, ast.Name) and n.id == dep for n in ast.walk(cls)):
                paths.append("strategy/" + file + ".py")
                nodes.append(extract(blob, paths[-1], dep))
        nodes.append(cls)
        files = {file: digest(blob(file)) for file in paths}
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
        original = [extract(blob, PARENT, x) for x in ("BasicStrategy", "BasicExitStrategy")]
        reference = IMPORTS + STUB + ast.unparse(ast.Module(body=original + nodes, type_ignores=[]))
        cls.name = key
        moving.bases = ast.parse("class X(bt.Strategy):pass").body[0].bases
        moving.body.extend(
            ast.parse("""LOT_UNIT=1
MIN_CASH_PER_TRADE=1000
def start(self):
    self.broker.set_slippage_perc(perc=0.001)
def is_trading_date(self,date):
    return True
""").body
        )
        for node in nodes:
            for n in ast.walk(node):
                if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(n):
                    n.body.pop(0)
        flatten(moving, cls)
        logic = IMPORTS + ast.unparse(ast.Module(body=nodes[1:], type_ignores=[]))
        notice = "\n".join(
            "# " + line.rstrip() if line.strip() else "#"
            for line in blob("LICENSE").decode().splitlines()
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
# Author: {author}
# Modified for StockLab 2027-01-01: inline dependencies, omit reporting, use stock defaults and original slippage.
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
