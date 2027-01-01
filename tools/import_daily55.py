"""Build reviewed daily single-stock exposure ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily53 as prior
from import_daily53 import CONFIG, PARENT, STUB, A, DailyBody, extract
from import_daily_bt import read
from import_user_rules import digest, entry

B, C, D = "nexus4812", "10-academy-w-9", "akshayhim"
PROJECTS = {
    A: (*prior.PROJECTS[A][:-1], "TradeBotResearch"),
    B: (
        "backtrader-sandbox",
        "4790d4c7b0ef49ac7897a9ce67d6dc9c275a05bc",
        "815351a353c7172ecb57268dc2d35dd63cfdbb0f0d9371eeb12b20290550a93c",
        "nexus4812",
        "MIT",
        "NexusDaily",
    ),
    C: (
        "crypto-trading-backtesting",
        "a1338f6b77278fa960735e65c4de13963ab04a61",
        "86c9cde0d7d60595e07bdb0379660ce34c7a7de0ff3d505a257853bccbf3b980",
        "10-academy-w-9",
        "MIT",
        "AcademyDaily",
    ),
    D: (
        "Algorithmic-Trading-Backtester",
        "34be451b52d036853700d25b4b648ebbd5d31c9e",
        "aaa6ba93917af1d927eacf30e7520e9a346737379c78bd3ff49014aba43657ba",
        "Akshay Himatsingka",
        "MIT",
        "HimDaily",
    ),
}
RISK = "标准化研究回放，原成本及收益不可直接比较。筛查时0星，实验类单股日线，无模型。买入按可用现金比例除当日收盘，保留原小数股，不保证可实盘下单。收盘判断、次开市价全退，无盘中保护。原不利滑点0.1%裁至日高低，单边佣金原0.1%、平台默认0.05%，影响后续股数。跳空可能拒单，不代表可投资业绩。"
DISCLOSURES = {
    "PriceVolumeStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为26/0、26/0、13/0、39/0、29/0。两档演示最低权益约9943、99432，三组10万探针最低约97097。",
    "VolumeSpikeStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、20/0、20/0、20/0。两档演示最低权益约10000、100000，三组10万探针最低约91046。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
    "MovingAverageCrossoverEn": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为40/0、40/0、17/0、39/0、31/0。两档演示最低权益约9492、94916，三组10万探针最低约93545。",
    "BreakoutMomentumEn": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为18/0、18/0、11/0、37/0、23/0。两档演示最低权益约9952、99524，三组10万探针最低约95720。",
    "CombinedRSIMAStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为9/0、9/0、6/0、3/0、3/0。两档演示最低权益约9954、99954，三组10万探针最低约99924。部分样本成交稀疏。",
    "RSIStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为53/0、53/0、62/0、64/0、46/0。两档演示最低权益约9951、99951，三组10万探针最低约99866。",
    "StochasticOscillatorStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为11/0、11/0、10/0、40/0、28/0。两档演示最低权益约9895、99895，三组10万探针最低约99813。",
    "MultiSignalStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为5/0、5/0、17/1、51/0、25/0。两档演示最低权益约6876、68763，三组10万探针最低约35973。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
}
OTHER = "标准化研究回放，原成本及收益不可直接比较。日线收盘判断，次开市价，未设滑点。平台默认单边0.05%，可能因跳空拒单，不代表可投资业绩。"
RISKS = {
    A: RISK,
    B: OTHER
    + "筛查时0星，原佣金0.1%。每次一股，资金利用率可能极低。RSI在单边上涨窗口可能因零分母失败。",
    C: OTHER
    + "筛查时4星，原ETH/USD日线逻辑转单股，原佣金0.1%。每次一股，资金利用率可能极低。平幅窗口可能因零分母失败。",
    D: OTHER
    + "筛查时0星，原佣金0.01%，近满仓小数股，费用改变后续仓位，跳空易拒单。RSI在单边上涨窗口可能因零分母失败。",
}
EXTRA = {
    "CombinedRSIMAStrategy": (
        B,
        "strategies/combined_rsi_ma_strategy.py",
        "顺势超卖与逆势超买",
        "短均线高于长均线且RSI超卖入，短均线低于长均线且RSI超买才退，可能长期持有。",
    ),
    "RSIStrategy": (
        B,
        "strategies/rsi_strategy.py",
        "超卖后固定双界",
        "原CLI导入的默认类，非网页选项。RSI超卖买，以信号日收盘为锚，收盘涨跌达5%退出，无盘中保护。",
    ),
    "StochasticOscillatorStrategy": (
        C,
        "scripts/backtest_runner.py",
        "慢K向外穿越",
        "平滑慢K向下穿越20买，向上穿越80卖。",
    ),
    "MultiSignalStrategy": (
        D,
        "strategies/multi_signal_strategy.py",
        "一票进三票退",
        "均线多头、RSI超卖或跌破布林下轨任一成立买，现金除收盘乘99%。反向三票全满足或收盘跌破信号价87%平。原两条独立平仓分支保留，若同时触发可能超卖成空头，无借券与强平模拟。",
    ),
}
FILES = {
    A: [PARENT, CONFIG, "backtest/backtest.py"],
    B: ["strategies/base_strategy.py", "strategies/__init__.py", "streamlit.py", "backtest.py"],
    C: ["scripts/data_ingestion.py"],
    D: ["backtest.py", "data_loader.py"],
}
RULES = {
    **{n: item[1:] for n, item in EXTRA.items()},
    "PriceVolumeStrategy": (
        "volumn",
        "放量顺势阴阳线",
        "短均线高于长均线且放量收阳买10%，短均线低于长均线且放量收阴退。",
    ),
    "VolumeSpikeStrategy": (
        "volumn",
        "倍量阴阳线切换",
        "超过含当天均量两倍时，阳线买10%，阴线退。",
    ),
    "MovingAverageCrossoverEn": (
        "experiment",
        "金叉与收盘高水位",
        "均线金叉买20%，短均线低于长均线或收盘跌破跟踪止损退。原止盈先上移，默认无法触发。",
    ),
    "BreakoutMomentumEn": (
        "experiment",
        "前高突破与阶梯跟踪",
        "突破此前20日高点买5%，再涨超10%才上调止损，收盘破止损退出。原止盈先上移，默认无法触发。",
    ),
}
IMPORTS = "import backtrader as bt\n"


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
    if owner == A:
        defaults = {
            n.targets[0].id: ast.literal_eval(n.value)
            for n in ast.walk(ast.parse(blob(CONFIG)))
            if isinstance(n, ast.Assign)
            and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in ("lot_unit", "cash_min_per_trade")
        }
    if owner == A and defaults != {"lot_unit": 1, "cash_min_per_trade": 1000}:
        raise ValueError(defaults)
    for name, (module, title, note) in RULES.items():
        if EXTRA.get(name, (A,))[0] != owner:
            continue
        path = "strategy/experiment/" + module + ".py" if owner == A else module
        cls = extract(blob, path, name)
        paths = ["LICENSE", *FILES[owner], path]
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
            RISKS[owner] + lines + note + DISCLOSURES.get(name, ""),
            framework,
        )
        if owner == A:
            reference = (
                IMPORTS
                + STUB
                + "dbg_log=dbg_trace\n"
                + ast.unparse(extract(blob, PARENT, "BasicStrategy"))
                + "\nExitStrategy=BasicStrategy\n"
                + ast.unparse(cls)
            )
            cls.name = key
            cls.bases = ast.parse("class X(bt.Strategy):pass").body[0].bases
            cls.body.extend(
                ast.parse("def start(self): self.broker.set_slippage_perc(perc=0.001)").body
            )
            DailyBody().visit(cls)
        else:
            reference = IMPORTS
            if name == "CombinedRSIMAStrategy":
                reference += (
                    "from abc import abstractmethod\n"
                    + ast.unparse(extract(blob, FILES[B][0], "BaseStrategy"))
                    + "\n"
                )
                cls_source = ast.unparse(cls)
                cls.bases = ast.parse("class X(bt.Strategy):pass").body[0].bases
                init = next(
                    n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
                )
                assert ast.unparse(init.body[0]) == "super().__init__(self.params)"
                init.body.pop(0)
            else:
                cls_source = ast.unparse(cls)
            reference += cls_source
            cls.name = key
            cls.body = [n for n in cls.body if getattr(n, "name", "") != "get_optimization_params"]
            if owner == D:
                buys = [
                    n
                    for n in ast.walk(cls)
                    if isinstance(n, ast.Call) and ast.unparse(n) == "self.buy()"
                ]
                assert len(buys) == 1
                buys[0].keywords.append(
                    ast.keyword(
                        arg="size",
                        value=ast.parse(
                            "self.broker.getcash()/self.data.close[0]*0.99", mode="eval"
                        ).body,
                    )
                )
            else:
                for n in ast.walk(cls):
                    if isinstance(n, ast.Call) and ast.unparse(n) in ("self.buy()", "self.sell()"):
                        n.keywords.append(ast.keyword(arg="size", value=ast.Constant(1)))
        logic = IMPORTS + ast.unparse(cls)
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
# Modified for StockLab 2027-01-01: omit reporting, inline original sizing and preserve execution settings.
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
        collect=lambda root: {
            "entries": (prior.importer(owner).collect(root)["entries"] if owner == A else [])
            + [r for _, r, _ in records(owner, root)]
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
