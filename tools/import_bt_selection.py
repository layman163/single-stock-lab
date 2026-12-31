"""Static reconstruction of pinned Backtrader libraries. Never import upstream."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

PROJECTS = {
    "krunlp": (
        "AlgoT",
        "47996da9ca8bccfc530bfa0ebaaf42227a91e238",
        "8985ca8447e233f34397a52fe77989c02e27b8145d43bd8c715ae9c7a96056d4",
        "krunlp (Krunl)",
        ["backend/engine.py"],
        ["backend/core/strategies.py"],
        "AlgoT",
    ),
    "QU3B1M": (
        "python-backtesting",
        "6eec21c8b73d1b5b3f0dc5a002a2fab1a3d3352f",
        "0143dcd6fe4876eb4f27dc216ef9df207ea74243ef50c73cc4e013aa58c76c53",
        "Kevin Ledesma",
        [
            "strategies/buy_hold.py",
            "strategies/golden_cross.py",
            "strategies/test_strategy.py",
            "strategies/the_third_candle.py",
        ],
        ["main.py", "strategies/__init__.py"],
        "ThirdCandle",
    ),
    "ohmura39": (
        "BackTrader",
        "5225a577946485a96b02a570c08c770496dd73e0",
        "5898ae761d98073c679eee8aaea2f0c78b6597d1f9f91e42785b1f96c069bfb8",
        "ohmura39",
        ["app.py"],
        [],
        "FiboRange",
    ),
    "ran803": (
        "MACD_EMA-analysis-easy-",
        "d01999a88b63ecd9e89f68d2fd738086f8b7b3a0",
        "fc51a704e133430566aadef004421851ff06f3a0cc58490e1dd787413c14f545",
        "ran803",
        ["strategies/ma_cross.py", "strategies/macd_ema.py"],
        ["main_macd.py"],
        "RanMACD",
    ),
    "KevyQuant": (
        "RsiMacdLongTerm",
        "5a0c537424069116cfc6d1d2f1a37b35296dc53f259837ce5a2c43ba03c2cbf9",
        "7cf7ccc0afa754a86b9dabdb84a4365b8aafc51a56f08a65109c6e85e07bd7aa",
        "KevyQuant",
        ["Backtest/BackTestKrakenRsiMacdSource.py"],
        [],
        "KevyQuant",
    ),
    "xiaxiaxiamagic": (
        "msb",
        "083bdebfeafddee194161819cc7e32296663fbca",
        "61064f8ad4b6a358a48e7da8c78539fbbc639dd363193e175cf39c2b0a4cd2c4",
        "xiaxiaxiamagic",
        ["test.py", "test1.py"],
        [],
        "MSB",
    ),
}
RULES = {
    "HighWinRateStrategy": "EMA九五折上方的弱势下轨反转，RSI转强或触上轨退出",
    "MACrossStrategy": "双EMA交叉，反向交叉或成交价比例风控退出",
    "SupertrendStrategy": "ATR通道递推翻多买，翻空或比例风控退出",
    "KrakenWilderRsiMacdStrategy": "RSI低于30锁存，滞后一日MACD柱转强加50股，反转且达到成本门槛清仓",
    "VolatilityBreakoutStrategy": "前高突破，通道中点、ATR回撤或止盈退出",
    "MACDConfluenceStrategy": "MACD金叉且RSI低于45，死叉或比例风控退出",
    "VolumeShockerStrategy": "放量破前高，缩量或比例风控退出",
    "SqueezeMomentumStrategy": "布林带扩出肯特纳通道且正动量增加，动量连降或比例风控退出",
    "SmartMoneyConceptsStrategy": "回踩并收复向上缺口下沿，按成交价比例退出",
    "TheThirdCandle": "三根蜡烛与随机指标转折，触价或计数超过五时反向形态退出",
    "FibonacciStrategy": "区间23.6%上方逐日买一股，否则低于61.8%卖一股",
    "MacdEmaStrategy": "EMA60上方MACD金叉买100股，死叉或跌破趋势线卖100股",
    "MartingaleStrategy": "低RSI配正MACD柱买入，反向组合退出",
}


def records(owner, root):
    repo, commit, mit, author, paths, refs, framework = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != mit
    ):
        raise ValueError("Wrong revision or license")
    files = {p: digest(blob(p)) for p in ["LICENSE", *refs]}
    for path in paths:
        raw = blob(path)
        tree = ast.parse(raw)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef) or not any(
                ast.unparse(b) == "bt.Strategy" for b in node.bases
            ):
                continue
            name = node.name
            rec = {
                "owner": owner,
                "revision": commit,
                "name": name,
                "path": path,
                "sha256": digest(raw),
                "reason": "reviewed",
                "id": None,
            }
            if name not in RULES or path == "test1.py":
                rec["reason"] = (
                    "external_signals" if name == "CoreStrategy" else "baseline_or_overlap"
                )
                if name == "MeanReversionStrategy":
                    rec["reason"] = "inactive_all_probes"
                yield rec, None, None
                continue
            prefix = "import backtrader as bt\n"
            original = prefix + ast.unparse(node)
            note = RULES[name] + "。"
            if owner == "krunlp":
                note += "取注册表中的独立Backtrader类，非共享向量化内核。现金90%折整股，止盈止损均为收盘判断。"
                if name == "SqueezeMomentumStrategy":
                    note += "保留原SMA动量近似。"
            elif owner == "QU3B1M":
                note += "每笔一股。按信号日开盘定上下限，收盘检查当日高低后发市价单，非盘中保护单。"
            elif owner == "ohmura39":
                note += "按原分支顺序且不限制净持仓，可做空。"
            elif owner == "KevyQuant":
                note += "按原下载调用使用日线，保留均价上方0.24%卖出门槛，原ETH数量映射为股数。"
                constants = {
                    a.targets[0].id: a.value
                    for a in tree.body
                    if isinstance(a, ast.Assign)
                    and isinstance(a.targets[0], ast.Name)
                    and a.targets[0].id in {"BASE_VOLUME", "ROUND_TRIP_FEE_MARGIN"}
                }
                original = (
                    "def save_condition_to_json(data): pass\n"
                    + "".join(f"{k}={ast.literal_eval(v)}\n" for k, v in constants.items())
                    + original
                    + "\nKrakenWilderRsiMacdStrategy.log_strat=lambda *a, **k:None\n"
                )
                for n in ast.walk(node):
                    if (
                        isinstance(n, ast.Tuple)
                        and len(n.elts) == 2
                        and isinstance(n.elts[1], ast.Name)
                        and n.elts[1].id in constants
                    ):
                        n.elts[1] = constants[n.elts[1].id]
                    if (
                        isinstance(n, ast.Expr)
                        and isinstance(n.value, ast.Call)
                        and ast.unparse(n.value.func) == "save_condition_to_json"
                    ):
                        n.value = ast.Constant(None)
            elif owner == "xiaxiaxiamagic":
                note += "原名虽含马丁，但仅按现金10%买小数股，无加倍。原最大盈亏参数未参与决策。"
                original += "\nMartingaleStrategy.stop=lambda self:None\n"
                node.body = [
                    n
                    for n in node.body
                    if not isinstance(n, ast.FunctionDef)
                    or n.name not in {"stop", "save_trade_log_to_csv"}
                ]
            if owner in {"QU3B1M", "ohmura39"}:
                node.body.append(
                    ast.parse(
                        "def start(self):\n    self.setsizer(bt.sizers.FixedSize(stake=1))"
                    ).body[0]
                )
            for f in node.body:
                if isinstance(f, ast.FunctionDef) and f.name in {"log", "log_strat"}:
                    f.body = [ast.Pass()]
            key = framework + "_" + name
            node.name = key
            code = prefix + "\n" + ast.unparse(node) + "\n"
            row = entry(
                "https://github.com/" + owner + "/" + repo,
                commit,
                path,
                key,
                framework + " · " + RULES[name],
                "MIT",
                note + "日线收盘判断，下一开盘市价，按工作台费率比较，不复刻原收益。",
                framework,
            )
            notice = indent(blob("LICENSE").decode().strip(), "# ")
            row.update(
                author=author,
                sourceSha256=rec["sha256"],
                sourceFiles=files,
                fingerprint=digest(code.encode()),
                code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Modified for isolated StockLab execution: bind default sizing, omit external I/O.
{notice}

{code}""",
            )
            rec["id"] = row["id"]
            yield rec, row, original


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
