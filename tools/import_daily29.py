"""Build reviewed daily direction position ports from immutable source objects."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

PROJECTS = {
    "xozai": (
        "quant_app",
        "6d7296b03304d607889858bba73a549a3612cd0a",
        "b86d52690984763413944e125b492117b056d3fd2a225d45667f1e0cbadda2eb",
        "xozai",
        "MIT",
        "QuantApp",
    ),
    "quantbirrd": (
        "stratpy",
        "d83f6e8749855662b85c3e9a34bdf4f5c16d4275",
        "6ffc806a6a5d024833e3291464fe108a9720a18314fcd529327de682c5cf1e00",
        "quantbirrd",
        "MIT",
        "StratPy",
    ),
    "bredy00": (
        "falsify",
        "6143820fb9a3e7c44c3fd87c5d44cad68c6cf527",
        "c78ee323400a6469674f375924730b70b8384528792db0131993e79ee4032fd6",
        "bredy00",
        "MIT",
        "Falsify",
    ),
}
FILES = {
    "xozai": ("LICENSE", "engine/risk.py", "engine/backtest.py", "app.py"),
    "quantbirrd": (
        "LICENSE",
        "src/stratpy/utils.py",
        "src/stratpy/indicators.py",
        "src/stratpy/backtest.py",
    ),
    "bredy00": (
        "LICENSE",
        *(
            f"falsify/{f}.py"
            for f in (
                "core/types",
                "core/conventions",
                "strategies/base",
                "features",
                "costs",
                "core/event",
                "core/vectorized",
            )
        ),
    ),
}
COSTS = {
    "xozai": "原版按收盘收益扣0.05%佣金和0.1%滑点，平台不模拟这项滑点。",
    "quantbirrd": "原版按收盘收益，未计费用。",
    "bredy00": "原版按次开权重计算开盘间收益，默认费用为零，首个锚点不计收益。",
}
ATR = """
if not i:
    s.atr=h-l
else:
    tr=max(h-l,abs(h-C[-2]),abs(l-C[-2]))
    s.atr+=(tr-s.atr)*2/15
return int(s.active)
"""
RULES = {
    "trend_join": (
        "xozai",
        "strategies/trend_join.py",
        "跳空趋势确认",
        "前收高于200日均线，向上跳空且收盘突破前高，成交量超过5万且收盘高于3。收盘低于前收减前日ATR14退出，不挂盘中保护单。",
        """
if i:
    if s.active:
        s.active=c>=C[-2]-s.atr
    elif i>=200:
        s.active=c>H[-2] and C[-2]>sum(C[-201:-1])/200 and o>C[-2] and v>50000 and c>3
"""
        + ATR,
    ),
    "donchian": (
        "xozai",
        "strategies/donchian.py",
        "日周双通道确认",
        "突破前20日高点并超过上一交易日可见的20个完整周高点。收盘低于前收减两倍前日ATR14退出，不挂盘中保护单。",
        """
# Pandas W-SUN labels are visible only at or after Sunday. The strategy
# then shifts the reindexed level by one observed trading bar.
week=(day.toordinal()-1)//7
if not i:
    s.week=week
    s.weekhigh=h
    s.weeks=[]
    s.level=None
if s.active:
    s.active=c>=C[-2]-2*s.atr
elif s.level is not None:
    s.active=c>max(H[-21:-1]) and c>s.level
if week!=s.week:
    if week==s.week+1:
        s.weeks.append(s.weekhigh)
    else:
        s.weeks=[]
    s.week=week
    s.weekhigh=h
s.weekhigh=max(s.weekhigh,h)
known=s.weeks+[s.weekhigh] if day.weekday()==6 else s.weeks
s.level=max(known[-20:]) if len(known)>=20 else None
"""
        + ATR,
    ),
    "spy_factor_signal": (
        "xozai",
        "strategies/factor.py",
        "长短动量中位门槛",
        "单标的分支。昨日252日与21日收益之差高于截至昨日的63日中位数时持多，否则空仓。",
        """
target=s.side
if i>=252:
    s.vols.append((c/C[-253]-1)-(c/C[-22]-1))
    if len(s.vols)>=63:
        s.side=int(s.vols[-1]>sorted(s.vols[-63:])[31])
return target
""",
    ),
    "BollingerBreakout": (
        "quantbirrd",
        "src/stratpy/strategies.py",
        "双轨突破锁存",
        "收盘严格突破20日均值上下两倍样本标准差时做多或做空，区间内保持方向，直至反向突破。",
        """
if i>=19:
    avg=sum(C[-20:])/20
    width=2*(sum((x-avg)**2 for x in C[-20:])/19)**.5
    if c>avg+width:
        s.side=1
    elif c<avg-width:
        s.side=-1
return s.side
""",
    ),
    "TimeSeriesMomentum": (
        "bredy00",
        "falsify/strategies/momentum.py",
        "固定月度持有动量",
        "从第254根起每21根采样昨日相对252日前的收益方向，持有到下一采样，不叠加波动率缩放。",
        """
if i>=253 and (i-253)%21==0:
    s.side=int(C[-2]>C[-254])-int(C[-2]<C[-254])
return s.side
""",
    ),
}


def risk_notice(owner):
    direction = "空仓或多一股" if owner == "xozai" else "多一股、空仓或空一股，不模拟借券和强平"
    return (
        COSTS[owner]
        + "标准化研究回放按方向映射为"
        + direction
        + "，次开市价、每边0.05%。原成本及收益不可直接比较，拒单可能使实际持仓持续偏离目标，不代表可投资业绩。"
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
    for name, (source_owner, path, title, note, step) in RULES.items():
        if source_owner != owner:
            continue
        raw = blob(path)
        files = {file: digest(blob(file)) for file in (*FILES[owner], path)}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            risk_notice(owner) + note,
            framework,
        )
        logic = signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        row.update(
            author=author,
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}
# Modified for StockLab: {name}, daily streaming, next-open integer orders
{notice}

{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        self.order_target_size(target=w)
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
            },
            row,
            logic,
        )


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
