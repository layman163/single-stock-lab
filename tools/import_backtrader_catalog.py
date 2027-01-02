#!/usr/bin/env python3
"""Build a provenance-preserving catalog from Backtrader's official sample tree.

The source is parsed, never imported by this generator. Every runnable entry is
tested through the application's existing Bubblewrap + seccomp strategy worker.
No upstream launchers, feeds, live broker setup or API credentials are executed.
"""
# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/web"))
REPO = "https://github.com/mementum/backtrader"
SCOPE = ("samples/**/*.py", "backtrader/strategies/*.py")
LABELS = {
    "analyzer-annualreturn": "年度收益 · 多空策略",
    "bracket": "括号订单",
    "btfd": "BTFD 下跌后买入",
    "calmar": "Calmar 指标示例",
    "cheat-on-open": "开盘提前下单示例",
    "commission-schemes": "均线交叉 · 佣金示例",
    "credit-interest": "融资利息示例",
    "data-pandas": "Pandas 自定义行情",
    "daysteps": "日内逐步行情",
    "gold-vs-sp500": "黄金与标普 500",
    "kselrsi": "Kaufman 效率与 RSI 信号",
    "lineplotter": "指标绘制示例",
    "lrsi": "Laguerre RSI 示例",
    "macd-settings": "MACD 与风控",
    "memory-savings": "内存节省示例",
    "multi-copy": "多行情复制策略",
    "multi-example": "多分支信号",
    "multidata-strategy": "多数据策略",
    "multitrades": "多笔交易示例",
    "observer-benchmark": "基准观察器",
    "observers": "观察器交易策略",
    "oco": "OCO 互斥订单",
    "optimization": "参数优化示例",
    "order-close": "收盘订单示例",
    "order-execution": "订单执行类型",
    "order-history": "历史订单示例",
    "order_target": "目标仓位订单",
    "partial-plot": "分段绘图示例",
    "pinkfish-challenge": "Pinkfish 策略挑战",
    "pivot-point": "枢轴点策略",
    "plot-same-axis": "共同坐标轴示例",
    "psar": "抛物线 SAR",
    "pyfolio2": "Pyfolio 回测策略",
    "pyfoliotest": "Pyfolio 回测策略",
    "renko": "Renko 砖形图",
    "rollover": "期货换月示例",
    "sigsmacross": "双均线信号",
    "sizertest": "均线交易 · 仓位示例",
    "slippage": "滑点设置示例",
    "stop-trading": "止损与移动止损",
    "stoptrail": "移动止损订单",
    "strategy-selection": "策略选择",
    "talib": "TA-Lib 指标示例",
    "timers": "定时交易示例",
    "tradingcalendar": "交易日历示例",
    "volumefilling": "成交量撮合示例",
    "weekdays-filler": "交易日补齐示例",
    "writer-test": "Writer 输出 · 多空策略",
    "strategies": "内置均线交叉",
}
GROUP_EXCLUDE = {
    "bidask-to-ohlc": "依赖逐笔买卖报价转 OHLC；编辑器只提供日线 OHLCV。",
    "data-bid-ask": "依赖买一卖一行情字段。",
    "data-multitimeframe": "需要同时加载不同周期的多份行情。",
    "data-pandas": "示例依赖自定义 Optix 数据列。",
    "data-replay": "需要 Cerebro 的行情 replay 数据流程。",
    "daysteps": "依赖盘中行情分步重放与定时流程。",
    "future-spot": "需要期货与现货两份数据和期货撮合口径。",
    "gold-vs-sp500": "需要黄金与标普 500 两份同步数据。",
    "ib-cash-bid-ask": "Interactive Brokers 实盘报价示例，不导入交易接口。",
    "ibtest": "Interactive Brokers 实盘接入示例，不导入交易接口。",
    "mixing-timeframes": "需要多周期数据。",
    "multi-copy": "依赖多数据源及复制逻辑。",
    "multidata-strategy": "需要至少两个行情源；不改变原策略逻辑。",
    "oandatest": "OANDA 实盘接入示例，不导入交易接口。",
    "pivot-point": "使用重采样的第二行情。",
    "renko": "原脚本依赖 Renko 数据过滤器，当前日线编辑器不执行该启动配置。",
    "rollover": "依赖连续期货合约换月数据。",
    "tradingcalendar": "依赖交易日历与重采样的多周期数据配置。",
    "vctest": "Visual Chart 实盘连接示例，不导入交易接口。",
    "weekdays-filler": "依赖自定义数据过滤及多份日历对齐行情。",
    "cheat-on-open": "依赖 cheat-on-open 撮合设置；不改变编辑器的正常成交约定。",
    "credit-interest": "依赖自定义融资利息及信贷费用模型。",
    "slippage": "依赖启动器中的独立滑点撮合设置，当前编辑器未迁移这些设置。",
    "volumefilling": "依赖启动器自定义成交量撮合器，当前编辑器未提供该接口。",
}
SPECIAL_EXCLUDE = {
    ("samples/psar/psar-intraday.py", "St"): "依赖盘中和日线双行情。",
    ("samples/order-close/close-minute.py", "St"): "依赖分钟线收盘撮合。",
    ("samples/timers/scheduled-min.py", "St"): "依赖分钟级定时器。",
    ("samples/stop-trading/stop-loss-approaches.py", "ManualStopOrStopTrailCheat"):
        "依赖作弊成交设置；不改变工作台默认撮合。",
    ("samples/order-history/order-history.py", "St"): "依赖启动器注入历史订单，类本身没有独立交易规则。",
}
WARNINGS = {
    "commission-schemes": "只移植交易类；原始佣金方案由编辑器费率替代。",
    "sizertest": "示例附带的独立 Sizer 不会自动迁移；使用编辑器默认股数。",
    "order_target": "原始资金、Sizer 和调仓参数以编辑器当前配置为准。",
    "observer-benchmark": "原始观察器设置不随策略迁移。",
    "observers": "原始观察器设置不随策略迁移。",
    "analyzer-annualreturn": "原始分析器配置不随策略迁移。",
    "writer-test": "仅交易策略；原始 Writer 输出不迁移。",
    "optimization": "参数可手动调整；未迁移原始参数优化循环。",
    "pyfolio2": "仅回测策略类；原始 Pyfolio 分析器不迁移。",
    "pyfoliotest": "仅回测策略类；原始 Pyfolio 分析器不迁移。",
}
GENERAL = "仅复用源码中的策略逻辑；原始行情、Sizer、佣金、分析器及启动器设置不自动迁移。"
DEFAULT = dict(source="demo", years=0, cash=100_000, fee=0.05, stake=1)
BASES = {"Strategy", "SignalStrategy"}


def base_name(node):
    return node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""


def names_of(node):
    if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
        return [node.name]
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
    return [t.id for t in targets if isinstance(t, ast.Name)]


def strategy_classes(tree):
    bases = set(BASES)
    found = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("backtrader"):
            bases.update(i.asname or i.name for i in node.names if i.name in BASES)
        if isinstance(node, ast.ClassDef) and bases.intersection(base_name(b) for b in node.bases):
            bases.add(node.name)
            found.append(node.name)
    return found


def seed_baseline(row):
    pins = {
        "65994c8ec9858be3": "fcbaa45805491dcb0c8942f0e2147791404caaa8a2bdc311840475371e33af87",
        "f1ffbb68272528fb": "68345aa96f80e3d2bd9e0aaa1760011640dd001366082ce80e0faf9be4d90f55",
    }
    uid = row["id"]
    if uid not in pins:
        return
    code = row["code"]
    if hashlib.sha256(code.encode()).hexdigest() != pins[uid]:
        raise ValueError("random sample changed, review RNG binding")
    prefix = f"baseline-v1:{uid}:"
    row["code"] = code.replace("random.randint(", "self._rng.randint(").replace(
        "    def next(self):\n",
        "    def next(self):\n"
        "        if len(self) == 1:\n"
        f"            seed = '{prefix}' + self.data._name + ':' + self.data.datetime.date(0).isoformat()\n"
        "            self._rng = random.Random(seed)\n")
    row["note"] += f" 随机基线，仅展示订单行为，不代表投资信号。固定种子 {prefix}标的:窗口首个交易日，历史无种子结果不可复现。"
    row["title"] += " · 随机基线"
    row["baselineSeedPrefix"] = prefix
    row["previousAdapterSha256"] = pins[uid]


def selected_source(tree, entry, source, relative, commit):
    # Preserve definitions used by the selected class (including inheritance and helper indicators).
    # Strip the launcher, command line, data downloads and arbitrary top-level expressions.
    defs = {name: node for node in tree.body for name in names_of(node)}
    needed = {entry}
    chosen = set()
    while needed:
        name = needed.pop()
        node = defs.get(name)
        if node is None or node in chosen:
            continue
        chosen.add(node)
        needed.update(n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load))
    loads = {n.id for node in chosen for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    imports = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            keep = [x for x in node.names if (x.asname or x.name.split(".")[0]) in loads]
            if keep:
                imports.append(ast.Import(names=keep))
        elif isinstance(node, ast.ImportFrom):
            keep = node.names if node.module == "__future__" else [
                x for x in node.names if x.name == "*" or (x.asname or x.name) in loads
            ]
            if keep:
                imports.append(ast.ImportFrom(module=node.module, names=keep, level=node.level))
    code = ast.unparse(ast.fix_missing_locations(ast.Module(
        body=imports+[n for n in tree.body if n in chosen], type_ignores=[]
    )))
    notices = [line.strip("# ") for line in source.splitlines()[:60] if re.search("copyright", line, re.I)]
    header = [
        "# SPDX-License-Identifier: GPL-3.0-or-later",
        *["# " + line for line in notices],
        "# Source: " + REPO + "/blob/" + commit + "/" + relative,
        "# Adaptation: extract classes/needed helpers; no original launcher or data download.",
        "# Original code is licensed under GPL-3.0-or-later; see LICENSE.",
        "",
    ]
    return "\n".join(header) + "\n" + code.strip() + "\n"


def inventory(upstream, commit):
    files = sorted((upstream / "samples").rglob("*.py")) + sorted((upstream / "backtrader/strategies").glob("*.py"))
    records = []
    syntax = []
    for path in files:
        relative = path.relative_to(upstream).as_posix()
        source = path.read_text(encoding="utf-8-sig")
        try:
            tree = ast.parse(source, relative)
        except SyntaxError as exc:
            syntax.append({"path": relative, "reason": str(exc)[:240]})
            continue
        group = path.parent.name
        for entry in strategy_classes(tree):
            ident = hashlib.sha256((relative + ":" + entry).encode()).hexdigest()[:16]
            title = f"{LABELS.get(group, group)} · {entry}"
            if path.stem != group and group in {"observers", "psar", "sigsmacross", "talib", "order-close", "timers"}:
                title += f" / {path.stem}"
            reason = SPECIAL_EXCLUDE.get((relative, entry)) or GROUP_EXCLUDE.get(group)
            row = dict(id=ident, title=title, entry=entry, path=relative,
                       sourceUrl=f"{REPO}/blob/{commit}/{relative}", license="GPL-3.0-or-later",
                       note=WARNINGS.get(group, GENERAL), status="excluded" if reason else "pending",
                       reason=reason or "")
            if not reason:
                row["code"] = selected_source(tree, entry, source, relative, commit)
                seed_baseline(row)
                if relative == "samples/observers/observers-default-drawdown.py":
                    # The two drawdown lines only log an external observer; remove
                    # diagnostics, not the original entry/exit decisions.
                    row["code"] = "\n".join(
                        line for line in row["code"].splitlines()
                        if not (line.strip().startswith("self.log(") and "self.stats.drawdown" in line)
                    ) + "\n"
                    row["note"] += " 仅移除依赖未安装观察器的两条日志，交易规则不变。"
                elif relative == "samples/pyfolio2/pyfoliotest.py":
                    # SignalStrategy's metaclass already calls the custom next;
                    # another super().next() would recurse. Keep signals and diagnostics.
                    row["code"] = row["code"].replace("super(self.__class__, self).start()", "super(St, self).start()")
                    row["code"] = "\n".join(line for line in row["code"].splitlines()
                                             if line.strip() != "super(self.__class__, self).next()") + "\n"
                    row["note"] += " 移除导致 SignalStrategy 递归的重复父类 next 调用；信号声明不变。"
                elif relative == "samples/order_target/order_target.py":
                    row["testParams"] = {"use_target_percent": True}
                    row["note"] += " 启用原示例已有的目标百分比选项；可改为目标数量或目标金额。"
            records.append(row)
    if len({r["id"] for r in records}) != len(records):
        raise RuntimeError("Catalog IDs must be unique")
    return records, len(files), syntax


def validate(row):
    if row["status"] == "excluded":
        return row
    import studio
    try:
        if len(row["code"].encode()) > 128*1024:
            raise ValueError("编辑器单份源码上限 128 KiB。")
        info = studio.handle({"action": "inspect", "code": row["code"]})
        if row["entry"] not in {c["name"] for c in info["classes"]}:
            raise ValueError("编辑器未识别目标策略类。")
        result = studio.handle(dict(DEFAULT, action="run", code=row["code"], entry=row["entry"], params=row.get("testParams", {})))
        row["fills"] = len(result["fills"])
        row["rejected"] = result["rejected"]
        row["shortBars"] = result["shortBars"]
        row["bars"] = len(result["rows"])
        row["params"] = dict(next(c["params"] for c in info["classes"] if c["name"] == row["entry"]), **row.get("testParams", {}))
        row["status"] = "validated" if row["fills"] else "no_trades"
        row["reason"] = "隔离回测通过。" if row["fills"] else "隔离回测通过，本次合成样本没有成交；不代表实盘无交易。"
        if result["rejected"]:
            warning = f" 合成回测中出现 {result['rejected']} 次拒单或保证金不足。"
            if not row["note"].endswith(warning):
                row["note"] += warning
    except (studio.StudioError, ValueError) as exc:
        row["status"] = "excluded"
        row["reason"] = str(exc)[:300]
        row.pop("code", None)
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("--output", type=Path, default=ROOT/"tools/web/static/opensource-strategies.json")
    p.add_argument("--bubblewrap", type=Path, help="Use a local copy of the official Bubblewrap binary.")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--inventory-only", action="store_true", help="Enumerate only; no runnable entries are published.")
    args = p.parse_args()
    up = args.upstream.resolve()
    commit = subprocess.check_output(["git","-C",str(up),"rev-parse","HEAD"], text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise SystemExit("Invalid Git commit")
    license_candidates = [up/"LICENSE", up/"LICENSE.txt", up/"COPYING"]
    if not any(x.is_file() and "GNU GENERAL PUBLIC LICENSE" in x.read_text(encoding="utf-8").upper() for x in license_candidates):
        raise SystemExit("GPL license file not found in upstream checkout")
    rows, files, syntax = inventory(up, commit)
    if args.inventory_only:
        for row in rows:
            if row["status"] == "pending":
                row["status"] = "excluded"
                row["reason"] = "尚未通过隔离回测验证。"
                row.pop("code", None)
    else:
        import studio
        if args.bubblewrap:
            studio.BWRAP = args.bubblewrap.resolve()
        if not studio.available():
            raise SystemExit("No safe studio runtime: Bubblewrap and all studio dependencies are required.")
        if "--disable-userns" not in subprocess.check_output([str(studio.BWRAP),"--help"], text=True):
            raise SystemExit("Bubblewrap does not support --disable-userns; no unsafe fallback.")
        # Fail closed if the original sandbox configuration is broken.
        smoke = studio.handle(dict(DEFAULT, action="run", code="import backtrader as bt\nclass Smoke(bt.Strategy):\n    def next(self):\n        if len(self)==1: self.buy()\n", entry="Smoke"))
        if not smoke["fills"]:
            raise SystemExit("Original sandbox smoke test produced no fills.")
        result = []
        with ThreadPoolExecutor(max_workers=max(1,min(args.workers,4))) as pool:
            for i, row in enumerate(pool.map(validate, rows),1):
                print(f"[{i}/{len(rows)}] {row['status']}: {row['path']}::{row['entry']} {row.get('fills','')} {row['reason'][:100]}", flush=True)
                result.append(row)
        rows = result
    counts = Counter(r["status"] for r in rows)
    data = dict(schema=1, source=dict(repository=REPO, commit=commit, license="GPL-3.0-or-later"),
                scannedFiles=files, skippedSyntax=syntax, summary=dict(total=len(rows), validated=counts["validated"],
                noTrades=counts["no_trades"], excluded=counts["excluded"]), verification=dict(DEFAULT), entries=rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(data["summary"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
