"""Static reconstruction of four pinned Backtrader libraries. Never import upstream."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry, sha

BIT = "leejh3224"
BENCH = "primitvd"
GRID = "WasabiWang"
FIN = "jerdaw"
PROJECTS = {
    BIT: (
        "bitrush",
        "f24dd1d04ed6b6bfe9501eb7b10248db0c3a3ff9",
        "08fb255f33cc297355d7f997450aeb95c791ee323570fae050aa2706d5905840",
        "이준형(Gompro)",
        "backtest/strategies/",
        "Bitrush",
    ),
    BENCH: (
        "financial_benchmarking_simulation_strategies",
        "7c0b6c483d6fcb5fd2733bb2eea4e503816fbea2",
        "e5f4bfdbaa06633c08616a2e4a361c620ac11b8b815af39a15c9269d404c9b31",
        "David",
        "",
        "Benchmarking",
    ),
    GRID: (
        "dsl-quant-trading-hybrid",
        "aaa18e6e98790ce7b85278d1c69037138c07c46e",
        "ea82686d3609fb40d503c29f0e05ef97a3c5d30fd9b0f0f9b5a6a535bb74670d",
        "WasabiWang",
        "strategies/",
        "Wasabi",
    ),
    FIN: (
        "finbot",
        "4dfde2287a01574971f17367e7763a26c605719e",
        "1f93024acb67a32938d9f05939de6ce0b2a07a04e05a74c8b94e04b811bcd6fd",
        "Jeremy Dawson",
        "finbot/services/backtesting/strategies/",
        "Finbot",
    ),
}
COMMISSION = "backtest/commission.py"
DASHBOARD = "finbot/dashboard/pages/2_backtesting.py"
DIP = {"fast_ma": 20, "med_ma": 50, "slow_ma": 200}
HELPERS = {
    "Kvo": "KlingerVolumeOscillator",
    "SRSI": "StochRSI",
    "RsiBollingerBands": "StochRSI",
    "RsiMacd": "StochRSI",
    "DcBreakout": "DonchianChannel",
    "CRSI": "ConnorsRSI",
}
RULES = {
    "Aroon": "阿隆振荡值达到70开多，低于零退出",
    "Cci": "七日CCI达到100开多，跌破60退出",
    "DcBreakout": "上穿前四日最高开多，下穿前两日最低退出",
    "Kvo": "带符号成交量快慢EMA差穿越信号线",
    "KcBreakout": "收盘达到45日均线加两倍ATR买入，跌至下轨或最高收盘减三倍ATR退出",
    "CRSI": "价格强弱、连续涨跌强弱与原尺度价格排名的均值达到60开多，不高于30退出",
    "SRSI": "随机强弱双向穿越0.7开多，下穿0.3退出",
    "Rsi2": "EMA200上方两日RSI低于5买，EMA200下方RSI高于95卖",
    "RsiBollingerBands": "七日随机强弱至少0.7且上穿布林上轨买，不高于0.3退出",
    "RsiMacd": "空仓随机强弱至少0.8或MACD上穿零轴调仓，强弱不高于0.3持仓退出或下穿零轴退出",
    "UltimateOscillator": "终极振荡值达到60开多，不高于30退出",
    "tryBollingerReversal": "低于下轨逐日买一股，高于上轨逐日卖一股",
    "tryDonchianChannel": "上穿前20日高点买一股，下穿前20日低点卖一股",
    "trySuperTrend": "递推ATR通道方向翻转时单股买卖，初始方向向上",
    "tryPSAR": "前后抛物转向值相对当日收盘切换时单股买卖",
    "GridHighWinRateStrategy": "下轨外首买100股，较上次成交跌逾3%补100股，收盘高于平均买价5%清仓",
    "ResonanceStrategy": "EMA200过滤、正值上升的MACD主线与上轨突破，跌破趋势线或收盘回撤超两倍ATR退出",
    "DipBuySMA": "慢中快三均线严格空头排列按现金买整股，否则计数超过63时卖持仓的5%取整",
}


def disposition(name):
    if name in RULES:
        return "reviewed"
    if name in {"Turtle", "VolatilityBreakout", "tryPivot", "tryDualThrust"}:
        return "order_or_history_boundary"
    if name in {
        "tryML",
        "tryfamafrench3",
        "tryfamafrench5",
        "TrendVolatilityStrategy",
        "RSDynamicProfitStrategy",
    }:
        return "external_inputs"
    if name in {
        "tryADX",
        "tryATR",
        "tryCCI",
        "tryEMA",
        "tryMACD",
        "tryMFI",
        "tryROC",
        "trySMA",
        "tryStochasticOscillator",
        "tryTRIX",
        "tryVORTEX",
        "tryWMA",
        "tryWilliams",
    }:
        return "missing_params"
    if name in {"tryVWAP", "tryVMAB", "tryBollingerBands", "DipBuyStdev"}:
        return "timeframe_or_signal_review"
    if name in {
        "DualMomentum",
        "MACDDual",
        "Rebalance",
        "NoRebalance",
        "RegimeAdaptive",
        "RiskParity",
        "SMACrossoverDouble",
        "SMACrossoverTriple",
        "SmaRebalMix",
    }:
        return "portfolio"
    return "baseline_or_overlap"


def records(owner, root):
    repo, commit, mit, author, folder, framework = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if sha(root) != commit or digest(blob("LICENSE")) != mit:
        raise ValueError("Wrong revision or license")
    paths = subprocess.check_output(
        ["git", "-C", str(root), "ls-tree", "-r", "--name-only", commit, "--", folder or "."],
        text=True,
    ).splitlines()
    for path in paths:
        if not path.endswith(".py"):
            continue
        raw = blob(path)
        for node in ast.parse(raw).body:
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
                "reason": disposition(name),
                "id": None,
            }
            if name not in RULES:
                yield rec, None, None
                continue
            files = {"LICENSE": mit}

            def dep(rel, files=files):
                data = blob(rel)
                files[rel] = digest(data)
                return data.decode()

            prefix = "import backtrader as bt\n"
            if name in HELPERS:
                prefix += dep("backtest/indicators/" + HELPERS[name] + ".py") + "\n"
            original = prefix + ast.unparse(node)
            note = RULES[name] + "。"
            if owner == BIT:
                original = dep(COMMISSION) + "\n" + original
                dep("backtest/run.py")
                # StockLab's default broker rounds percentage requests to whole shares.
                # Use the exact stock-like value delta and CommInfoFractional.getsize locally.
                node.body.append(
                    ast.parse("""def order_target_percent(self, target):
    if not target and self.position:
        return self.close()
    held = self.broker.getvalue(datas=[self.data])
    delta = target * self.broker.getvalue() - held
    price = self.data.close[0]
    if abs(delta) >= 5000:
        if delta > 0:
            return self.buy(size=delta / price, price=price)
        return self.sell(size=-delta / price, price=price)
""").body[0]
                )
                note += "保留原权益比例和小数股，目标差额不足5000无委托，部分规则另有严格现金门槛。低资金可能无成交。原示例配置2%滑点但未开启开盘滑点，次日开盘市价单不触发；原0.5%佣金改按工作台费率。"
            elif owner == BENCH:
                node.body.append(
                    ast.parse(
                        "def start(self):\n    self.setsizer(bt.sizers.FixedSize(stake=1))"
                    ).body[0]
                )
                note += "按原单独策略默认每笔一股，不限制净持仓，可出现空头。"
            elif owner == GRID:
                note += "仅使用独立Backtrader类，不运行另设滑点的DSL资金池。"
                if name == "ResonanceStrategy":
                    note += "现金2%除以两倍ATR取整，最少100股。止损仅在收盘判断。"
                original = "import logging\nlogger=logging.getLogger('reference')\n" + original
            else:
                dep(DASHBOARD)
                dep("finbot/services/backtesting/backtest_runner.py")
                dep(folder + "research_wrapper.py")
                init = next(
                    f for f in node.body if isinstance(f, ast.FunctionDef) and f.name == "__init__"
                )
                if [a.arg for a in init.args.args[1:]] != list(DIP):
                    raise ValueError("Constructor changed")
                init.args.args = init.args.args[:1]
                init.body[:0] = ast.parse("\n".join(f"{k}=self.p.{k}" for k in DIP)).body
                node.body.insert(0, ast.parse("params=" + repr(DIP)).body[0])
                note += "使用面板周期20、50、200，不附加出入金；费用或跳空可拒单。"
            for f in node.body:
                if isinstance(f, ast.FunctionDef) and f.name == "log":
                    f.body = [ast.Pass()]
            for expr in ast.walk(node):
                if isinstance(expr, ast.Expr) and ast.unparse(expr).startswith("logger."):
                    expr.value = ast.Constant(None)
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
# Modified for isolated StockLab execution: bind default sizing, omit UI and logs.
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
