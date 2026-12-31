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
    "anson940315": (
        "naive-trading-strategy-backtester",
        "fd1e0ccc701fde0740e221d39d41574d5bc8cec9",
        "2687c041ebf1023a7b3d58bc6ea6c59a0f6079aaa130aedc7f9662001fbc2542",
        "Anson",
        ["src/trading_backtester/strategies.py"],
        ["src/trading_backtester/config.py", "src/trading_backtester/backtest.py"],
        "Anson",
    ),
    "samrendra-singh": (
        "Cross-PlatformBacktestingApplication",
        "ea7ddf5c580b11960a1cd1b902529d7d660a7dcb",
        "0fbebae5b9721a3c821893ce9cf1a507e4c0a66ecb770ff39e61f106fecabcf5",
        "solo-source",
        ["src/backtester/strategies.py"],
        ["src/backtester/engine.py"],
        "SoloSource",
    ),
    "Debashis7307": (
        "adaptive-regime-trader",
        "6deb3a79067f0a804a9350830ea9a971466b7bed",
        "74657667102448ab2146462a4169e52757505da2f660f859d73b48c3c73742e0",
        "Debashis7307",
        ["strategies/regime_strategy.py"],
        ["config.py", "main.py"],
        "Regime",
    ),
    "texmaxcode": (
        "OptionsLab",
        "9177c7740231e4f222f0fab8b5bb4449c473ebed",
        "c1189b0407251125be23dba51edbb0b9a3654729b8fe340dba97ea1bc7f714ed",
        "Max Gorbatenko",
        [
            "strategies/covered_call.py",
            "strategies/protective_put.py",
            "strategies/single_leg_options.py",
            "strategies/sma_crossover.py",
            "strategies/sma_rsi.py",
        ],
        ["api/services/run_backtest.py"],
        "OptionsLab",
    ),
    "cpucorecore": (
        "backtrader",
        "0639c94fb31d35d7bef7d9467b019d047f4c84d5",
        "406e21dd1e632b5ec7fdecd45f0c532460530309d3b9df826885a3c173c59258",
        "cpucorecore",
        ["strategies/Sma3.py", "strategies/Sma3x.py", "strategies/SmaCross.py"],
        ["main.py"],
        "Sma3",
    ),
    "iamnamja": (
        "MrTrader",
        "e20f2d07a7b3fe547646b994d8167148a77ab2a9",
        "d5082f7a32371be5d140b3ca1e66deb9346e9627ed28cbaca47c3edda6b99308",
        "iamnamja",
        ["app/backtest/backtest.py"],
        ["app/backtest/data_loader.py"],
        "MrTrader",
    ),
    "Just0sAnd1s": (
        "Algo-Trader-mvp",
        "02d4ddf939376169df60edd4836aa8b3a0b6a95a",
        "88db5d2466216374b645a9fa734b2eddc645b1205ad074681e49e6587a4bd1b0",
        "Just0sAnd1s",
        ["src/backtest.py"],
        [],
        "JustMACD",
    ),
}
RULES = {
    "BollingerRsiStrategy": "下轨叠加RSI超卖加仓，上轨超买连续信号第1、4、7…次减仓",
    "SmaCrossStrategy": "长短均线严格上穿逐次加仓，严格下穿按持股比例减仓",
    "MacdCrossStrategy": "MACD严格上穿信号线逐次加仓，严格下穿按持股比例减仓",
    "TimedExitSma": "均线上穿买一股，下穿或距下单满20根退出",
    "RegimeStrategy": "EMA上方强势突破20日高，收盘下破递推ATR线退出",
    "SmaRsiStrategy": "均线上穿且RSI低于70买100股，下穿且RSI高于30清仓",
    "Sma3": "三均线严格多头排列买一股，快线低于慢线卖出",
    "MrTraderStrategy": "EMA200与季度动量过滤，双EMA金叉或RSI回升，ATR及跟踪退出",
    "MAStrategy": "简单平均RSI低于30且MACD金叉买，超过70且死叉退出",
}


def constants(raw, names):
    values = {
        a.targets[0].id: a.value
        for a in ast.parse(raw).body
        if isinstance(a, ast.Assign)
        and isinstance(a.targets[0], ast.Name)
        and a.targets[0].id in names
    }
    if set(values) != names:
        raise ValueError("Missing settings")
    return values


def render(values):
    return "".join(f"{k}={ast.literal_eval(v)!r}\n" for k, v in values.items())


def reason(name):
    if name in RULES:
        return "reviewed"
    if name in {"SmaCross", "AtrPositionSizing", "SmaWithTrailing"}:
        return "protective_orders_or_baseline"
    if name in {
        "CoveredCallStrategy",
        "ProtectivePutStrategy",
        "SingleLegOptionsStrategy",
        "MultiTimeframeSma",
    }:
        return "options_or_timeframe"
    return "baseline_or_overlap"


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
        for node in tree.body:
            if not isinstance(node, ast.ClassDef) or not any(
                ast.unparse(b) in {"bt.Strategy", "BaseStrategy"} for b in node.bases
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
            rec["reason"] = reason(name)
            if name not in RULES:
                yield rec, None, None
                continue
            prefix = "import backtrader as bt\n"
            original = prefix + ast.unparse(node)
            note = RULES[name] + "。"
            if framework == "Anson":
                base = next(
                    n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "BaseStrategy"
                )
                size = next(
                    n
                    for n in ast.parse(blob(refs[1])).body
                    if isinstance(n, ast.ClassDef) and n.name == "FixedCashSizer"
                )
                values = constants(blob(refs[0]), {"BUY_CASH", "SELL_POSITION_PCT"})
                prefix += render(values) + ast.unparse(size) + "\n" + ast.unparse(base) + "\n"
                original = prefix + ast.unparse(node)
                node.body = [
                    n
                    for n in node.body
                    if not isinstance(n, ast.FunctionDef) or n.name != "get_latest_signal_from_df"
                ]
                node.body.append(
                    ast.parse("def start(self):\n    self.setsizer(FixedCashSizer())").body[0]
                )
                note += (
                    "每次买入使用可用现金与10000的较小值折整股，卖出持仓10%向下取整，可余不足十股。"
                )
            if framework == "Regime":
                values = constants(
                    blob(refs[0]), {"EMA_PERIOD", "ATR_PERIOD", "RSI_PERIOD", "BREAKOUT_PERIOD"}
                )
                original = render(values) + original
                for n in ast.walk(node):
                    if (
                        isinstance(n, ast.Tuple)
                        and len(n.elts) == 2
                        and isinstance(n.elts[1], ast.Name)
                    ):
                        n.elts[1] = values[n.elts[1].id]
                note += "现金95%折整股。原版只在成交后清除委托标记，拒单后可能不再交易。"
            if framework == "MrTrader":
                note += "风险预算净值2%，上限现金90%，以信号日收盘设ATR止损止盈，至少持有三根，按收盘检查。"
                next(
                    f for f in node.body if isinstance(f, ast.FunctionDef) and f.name == "log"
                ).body = [ast.Pass()]
            if framework in {"SoloSource", "Sma3", "JustMACD"}:
                node.body.append(
                    ast.parse(
                        "def start(self):\n    self.setsizer(bt.sizers.FixedSize(stake=1))"
                    ).body[0]
                )
            if framework == "Sma3":
                original += "\nSma3.notify_fund=lambda *a,**k:None\n"
                node.body = [
                    n
                    for n in node.body
                    if not isinstance(n, ast.FunctionDef) or n.name != "notify_fund"
                ]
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
