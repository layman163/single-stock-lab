"""Extract reviewed single-feed classes and sizing defaults from pinned MIT blobs."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_user_rules import digest, entry, sha

SOLO = "KingOfNight"
IVAN = "IvanVenkov712"
PROJECTS = {
    SOLO: (
        "solo-quant",
        "251cf665c49c1b21f2efa70363518411636e6710",
        "2533cb27e65d85ec726b9c4a1b1f14f195729feacdfa21220b325ead73a3fe4f",
        "em-backtrader/backtests/",
    ),
    IVAN: (
        "Hypothiq",
        "fe424b4ca9b1389631f0288f966654c2a743b632",
        "a508b04c03965ba59f6790724c0d87fbba136bbd08c8107fefda00c3a52ebf9d",
        "backend/src/precoded_strategies/single_asset/",
    ),
}
FRAME = "em-backtrader/framework.py"
API = [
    "backend/src/" + s + ".py"
    for s in ("dto/backtest_request", "services/registry", "services/backtest_service")
]
RULES = {
    "DeepGridStrategy": (
        "deep_grid",
        "空仓跟高与后进先出补仓",
        "空仓更新高点，每跌8%按一万元折整股补一档，最多十档，需有101%现金覆盖。每涨8%卖最近一档。",
    ),
    "QuantumVolatilityStrategy": (
        "quantum_volatility",
        "上轨突破与真实波幅定量",
        "收盘上穿布林上轨买入，跌破中轨清仓。股数取净值2%除以两倍ATR与净值95%折股的较小整数。",
    ),
    "MomentumStrategy": (
        "momentum",
        "二十日收益双向阈值持仓",
        "二十日收益超过2%开多，低于负2%退出。",
    ),
    "MeanReversionStrategy": (
        "mean_reversion",
        "低强弱下轨反转与双出口",
        "跌破下轨且RSI低于30买入，高于中轨或RSI超过50退出。默认不启用趋势过滤。",
    ),
    "CrudeOilStrategy": (
        "crude_oil",
        "双指数交叉与强弱否决",
        "原油主题的单序列规则。EMA10上穿30且RSI低于70买入，下穿且RSI高于30退出。原RSI在连续无跌幅时可能除零。",
    ),
    "BollingerBreakout": (
        None,
        "带宽分位收缩后的扩张突破",
        "先确认持续收缩，再在有效期内要求扩张突破。收盘亏损达5%、失守中轨或连续收窄退出；亏损阈值只按收盘检查。",
    ),
    "MeanReversion": (
        None,
        "均线折价买入与回归清仓",
        "收盘低于20日均价的95%开仓，回到均价或更高时一次清仓。",
    ),
}
EXCLUDE = {
    "DividendValueStrategy": "fundamentals",
    "OrbIntradayStrategy": "intraday",
    "TestStrategy": "simple_average",
    "DonchianBreakout": "existing_channel",
    "SimpleBollingerBandsBreakout": "existing_band",
    "BuyAndHold": "baseline",
    "MACrossOver": "existing_cross",
    "RSIStrategy": "existing_rsi",
}


def read(root, commit, path):
    return subprocess.check_output(
        ["git", "-C", str(root), "cat-file", "blob", commit + ":" + path]
    )


def select(src, keys):
    return "\n\n".join(
        ast.get_source_segment(src, n)
        for n in ast.parse(src).body
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in keys
    )


def recipes(root, owner):
    repo, commit, mit, base = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if sha(root) != commit or digest(blob("LICENSE")) != mit:
        raise ValueError("Revision or MIT notice changed")
    paths = subprocess.check_output(
        ["git", "-C", str(root), "ls-tree", "-r", "--name-only", commit, "--", base], text=True
    ).splitlines()
    for path in paths:
        if not path.endswith(".py"):
            continue
        raw = blob(path)
        for cls in ast.parse(raw).body:
            if not isinstance(cls, ast.ClassDef) or not any(
                ast.unparse(b) == "bt.Strategy" for b in cls.bases
            ):
                continue
            name = cls.name
            rec = {
                "owner": owner,
                "commit": commit,
                "path": path,
                "sha256": digest(raw),
                "name": name,
                "id": None,
            }
            if name not in RULES:
                yield dict(rec, reason=EXCLUDE[name]), None, None
                continue
            helper, title, note = RULES[name]
            key = ("Solo_" if helper else "Hypothiq_") + name
            files = {"LICENSE": mit}
            prefix = "import backtrader as bt\nimport backtrader.indicators as btind\nfrom collections import deque\nimport math\n"
            if helper:
                lib = "em-backtrader/strategies/" + helper + ".py"
                files.update({k: digest(blob(k)) for k in [FRAME, lib]})
                source = blob(lib).decode()
                assigns = {
                    n.targets[0].id: n
                    for n in ast.parse(source).body
                    if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                }
                params = assigns["PARAMS"].value
                defaults = {
                    ast.literal_eval(k): ast.literal_eval(
                        next(a.value for a in v.keywords if a.arg == "default")
                    )
                    for k, v in zip(params.keys, params.values, strict=True)
                }
                funcs = {
                    n.name for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                } - {"wilder_atr", "true_range", "bollinger_bands"}
                prefix += select(source, funcs) + "\n"
                original = (
                    prefix
                    + "\n"
                    + select(blob(FRAME).decode(), {"Param", "strategy", "_camel_to_kebab"})
                    + "\n"
                    + ast.unparse(assigns["NAME"])
                    + "\n"
                    + ast.unparse(assigns["PARAMS"])
                    + "\n"
                    + ast.unparse(cls)
                )
                cls.decorator_list = []
                cls.body.insert(0, ast.parse("params = " + repr(defaults)).body[0])
                if helper not in {"deep_grid", "quantum_volatility"}:
                    note += "按现金95%及收盘价折算，保留小数股，卖出全部持仓。"
                sizing = "bt.sizers.PercentSizer(percents=95)"
            else:
                for k in API:
                    files[k] = digest(blob(k))
                prefix += select(raw.decode(), {"quantile"}) + "\n"
                original = prefix + ast.unparse(cls)
                note += "采用服务端默认 FixedSize 一股，无滑点，不采用独立示例的执行参数。"
                sizing = "bt.sizers.FixedSize(stake=1)"
            if any(isinstance(f, ast.FunctionDef) and f.name == "start" for f in cls.body):
                raise ValueError("Unexpected lifecycle hook")
            cls.body.append(
                ast.parse("def start(self):\n    self.setsizer(" + sizing + ")").body[0]
            )
            cls.name = key
            for f in cls.body:
                if isinstance(f, ast.FunctionDef) and f.name == "log":
                    f.body = [ast.Pass()]
            body = prefix + "\n" + ast.unparse(cls) + "\n"
            row = entry(
                "https://github.com/" + owner + "/" + repo,
                commit,
                path,
                key,
                repo + " · " + title,
                "MIT",
                note + "日线收盘判断，下一开盘市价执行。按工作台资金和费用比较，未复现上游收益。",
                repo,
            )
            notice = indent(blob("LICENSE").decode().strip(), "# ")
            row.update(
                author=owner,
                sourceFiles=files,
                sourceSha256=digest(raw),
                fingerprint=digest(body.encode()),
                code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Modified for StockLab: inline helpers and default sizing, omit launcher and logs.
{notice}

{body}""",
            )
            yield dict(rec, id=row["id"], reason="reviewed"), row, original


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {"entries": [r for _, r, _ in recipes(root, owner) if r]},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        p.add_argument(owner, type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--inventory", type=Path, required=True)
    args = p.parse_args()
    items = [x for owner in PROJECTS for x in recipes(getattr(args, owner), owner)]
    records = [x[0] for x in items]
    args.inventory.write_text(
        json.dumps({"records": records, "counts": Counter(x["reason"] for x in records)}, indent=2)
    )
    args.output.write_text(
        json.dumps({"entries": [r for _, r, _ in items if r]}, ensure_ascii=False)
    )
