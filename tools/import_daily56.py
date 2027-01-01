"""Read only pinned Python class cells. Never import or execute a notebook here."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

A, B, C = "adolinska", "vamshikrishna-1234", "Stoymirov"
APACHE = "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4"
D = "ytliu74"
PROJECTS = {
    A: (
        "Stock-market-analysis",
        "98d1883bcedd91c121f9a0217c1b217cd380cb1e",
        APACHE,
        "Amelia Dolinska",
        "Apache-2.0",
        "Dolinska",
    ),
    B: (
        "Algorithmic_Trading_Vamshi_Krishna",
        "25929ea25d3bdfa42e38a63a7d3ebdf4ddd92f62",
        APACHE,
        "Vamshi Krishna Emmadi",
        "Apache-2.0",
        "Emmadi",
    ),
    C: (
        "Raven_internship_task_2025",
        "20531dbdf8de073482cbc710235238634830cb4b",
        "91202476eb99eb403a6b3653fbbb162ac80fd94f88f196d915dfc05785dc5dbf",
        "Dimitar Stoymirov",
        "MIT",
        "RavenDaily",
    ),
}
PROJECTS[D] = (
    "Strategy_Optimizer",
    "8c5bcd68a9c021fd0d5a7a468718c76488a9cbcd",
    "2daa49fd706809f87dc8fb5da228e90af39742b1ed81e77fe7019378ad7659af",
    "CancerHenry / ytliu74",
    "MIT",
    "LiuDaily",
)
FILES = {
    D: "MyStrategies.py",
    A: "TA.ipynb",
    B: "Backtesting_Quant_strategy_Vamshi.ipynb",
    C: "02.Momentum strategy.ipynb",
}
RULES = {
    "SculpingMACD": (
        D,
        None,
        "零轴分区与柱体衰减",
        "金叉买。零轴上入场等死叉，零轴下入场时若仍在零轴下则柱体收缩即退，否则等死叉。原信号状态在发单时更新，跳空拒单可能使状态偏离实际持仓。",
    ),
    "MaRsiStrategy": (
        A,
        23,
        "极端强弱与均线方向",
        "RSI在任一极端时按短长均线顺序做多或做空。RSI过中线或趋势反向平仓。",
    ),
    "MacdRsiStrategy": (
        A,
        26,
        "动量差与逆向极值",
        "MACD主线高于信号且RSI超卖做多，反向且超买做空，主线与信号顺序反转退出。",
    ),
    "Sar_ichi": (
        B,
        10,
        "抛物线与均线双锁存",
        "SAR低于收盘后遇均线金叉锁存，收盘低于SAR时买。相反条件解锁后收盘高于SAR卖。变量虽名MACD，实际是简单均线交叉，未用一目云。",
    ),
    "MomentumStrategyWithSMApositionSizing": (
        C,
        53,
        "动量确认与回撤缩量",
        "日线20与50日均线交叉并获20日动量确认。按权益10%除收盘，依ATR、动量超额、相对前20日均量及账户回撤调节。",
    ),
}
COMMON = "标准化研究回放，原成本及收益不可直接比较。单股日线收盘计算、次开市价，未设额外滑点，平台默认单边0.05%。跳空可拒单，不代表可投资业绩。"
RISKS = {
    D: "筛查时2星，原佣金0。日线原类默认参数，原现金90%向下取整股。费用影响后续股数。",
    A: "筛查时1星。每次一股，双向，无借券与强平模拟，资金利用率可能很低。原佣金0，按实际成交核算，不采用类内累计收益。单边上涨窗口RSI可能出现零分母。",
    B: "筛查时0星。原佣金0.01%，买入现金除收盘乘85%，卖出持仓全量，保留小数股。末根停止时委托无下一开盘，不能视作已平仓。",
    C: "筛查时0星。使用原日线实例参数，非小时版。原佣金0，保留小数股。费用会改变后续股数，小数股未必可实盘成交。",
}
DISCLOSURES = {
    "MaRsiStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为445/0、445/0、430/0、258/0、172/0。两档演示最低权益约9999、99999，三组10万探针最低约99991。换手频繁，成本敏感。",
    "MacdRsiStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为72/0、72/0、30/0、2/0、7/0。两档演示最低权益约9931、99931，三组10万探针最低约99989。部分样本成交稀疏。",
    "Sar_ichi": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为8/0、8/0、9/0、39/0、27/0。两档演示最低权益约9949、99490，三组10万探针最低约5060。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MomentumStrategyWithSMApositionSizing": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为10/0、10/0、7/0、29/0、15/0。两档演示最低权益约9939、99388，三组10万探针最低约72089。部分样本成交稀疏。",
    "SculpingMACD": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为86/0、86/0、41/0、37/0、39/0。两档演示最低权益约7403、73945，三组10万探针最低约81372。",
}


def cell_class(raw, index, name):
    cell = json.loads(raw)["cells"][index]
    if cell["cell_type"] != "code":
        raise ValueError("Not code")
    src = "".join(cell["source"])
    (cls,) = ast.parse(src).body
    if (
        not isinstance(cls, ast.ClassDef)
        or cls.name != name
        or ast.unparse(cls.bases[0]) != "bt.Strategy"
    ):
        raise ValueError("Unexpected class")
    lines = raw.decode().splitlines()
    (start,) = [i for i, t in enumerate(lines, 1) if f"class {name}(bt.Strategy):" in t]
    for offset, line in enumerate(src.splitlines()[cls.lineno - 1 : cls.end_lineno]):
        if json.loads(lines[start - 1 + offset].strip().removesuffix(",")).rstrip("\r\n") != line:
            raise ValueError("Source alignment")
    return cls, [start, start + cls.end_lineno - cls.lineno], digest(src.encode())


def adapt(cls, owner, params):
    for n in ast.walk(cls):
        if isinstance(n, ast.Call) and ast.unparse(n) in ("self.buy()", "self.sell()"):
            size = "int(self.broker.getcash()/self.data.close[0]*0.9)" if owner == D else "1"
            if owner == B:
                size = (
                    "self.broker.getcash()/self.data.close[0]*0.85"
                    if n.func.attr == "buy"
                    else "self.position.size"
                )
            n.keywords.append(ast.keyword(arg="size", value=ast.parse(size, mode="eval").body))
        if owner == D and isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "params":
            if ast.unparse(n.value.values[-1]) != "bt.ind.EMA":
                raise ValueError("Unexpected average")
            n.value.keys.pop()
            n.value.values.pop()
        if owner == D and isinstance(n, ast.keyword) and n.arg == "movav":
            n.value = ast.parse("bt.ind.EMA", mode="eval").body
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "params" and params:
            defaults = dict(ast.literal_eval(n.value))
            if defaults.keys() != params.keys():
                raise ValueError("Daily params")
            n.value = ast.parse(repr(tuple(params.items())), mode="eval").body
        if (
            isinstance(n, ast.Expr)
            and isinstance(n.value, ast.Call)
            and ast.unparse(n.value.func) == "print"
        ):
            n.value = ast.Constant(None)
    return ast.unparse(cls)


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]
    path = FILES[owner]
    raw = read(root, commit, path)
    lic = read(root, commit, "LICENSE")
    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(lic) != license_hash
    ):
        raise ValueError("Wrong revision or license")
    params = {}
    if owner == C:
        params = ast.literal_eval(
            ast.parse("".join(json.loads(raw)["cells"][79]["source"])).body[0].value
        )
    for name, (origin, index, title, note) in RULES.items():
        if origin != owner:
            continue
        files = {path: digest(raw), "LICENSE": digest(lic)}
        if owner == D:
            (cls,) = [
                x for x in ast.parse(raw).body if isinstance(x, ast.ClassDef) and x.name == name
            ]
            lines = [cls.lineno, cls.end_lineno]
            for extra in ("Sculping_MACD/main.py", "trade_analyzer.py"):
                files[extra] = digest(read(root, commit, extra))
        else:
            cls, lines, cell_hash = cell_class(raw, index, name)
        key = framework + "_" + name
        location = (
            f"原笔记本单元{index}（从0计），" if index is not None else ""
        ) + f"源文件第{lines[0]}–{lines[1]}行。"
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            COMMON + RISKS[owner] + location + note + DISCLOSURES.get(name, ""),
            framework,
        )
        reference = "import backtrader as bt\n" + ast.unparse(cls)
        cls.name = key
        logic = "import backtrader as bt\n" + adapt(cls, owner, params)
        notice = (
            "# Apache-2.0, no warranty. See docs/licenses/Apache-2.0.txt and https://www.apache.org/licenses/LICENSE-2.0"
            if license_id == "Apache-2.0"
            else "\n".join(
                "# " + line.rstrip() if line.strip() else "#" for line in lic.decode().splitlines()
            )
        )
        row.update(
            author=author,
            sourceFunction=name,
            sourceLines=lines,
            **({"sourceCell": index, "cellSha256": cell_hash} if index is not None else {}),
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}#L{lines[0]}-L{lines[1]}
# Author: {author}
# Modified for StockLab 2027-01-01: isolate class, inline daily sizing and parameters, omit console output.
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
                "sha256": digest(raw),
                "reason": "reviewed",
                "id": row["id"],
                "params": params,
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
