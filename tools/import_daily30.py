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
    "ijmh2": (
        "too-good-to-be-true-backtester",
        "e3270000dbe53a38fd205808d838d3dd63d9f07f",
        "eb2b98774c4f164baa7e3d0fcdafc223c1c582fcfbaf20892e2c8ef5a3b76b54",
        "Ivan Moyo",
        "MIT",
        "TGTBT",
    ),
    "wrgdevs": (
        "algorithmic-trading-backtester",
        "f3d0c8e733b0da114c3c858892fdf11eb8e14fad",
        "aa97f7c910902394a8595f4af776e546c3d4fafd2433c9f0a8f6ecab104f563f",
        "wrgdevs",
        "MIT",
        "WRG",
    ),
}

FILES = {
    "ijmh2": (
        "LICENSE",
        "tgtbt/__init__.py",
        "tgtbt/strategies/base.py",
        "tgtbt/costs.py",
        "tgtbt/data.py",
        "tgtbt/engine.py",
    ),
    "wrgdevs": ("LICENSE", "src/strategies/base.py", "src/backtester/portfolio.py"),
}
RULES = {
    "TrendVolTarget": (
        "ijmh2",
        "tgtbt/strategies/trend.py",
        "趋势门控波动预算",
        "高于200日均线才持仓，按含今日的20次收益样本波动率定权，目标年化15%，上限100%。原版按收盘收益、单边换手5基点。",
        """
if i<199 or c<=sum(C[-200:])/200:
    return 0
r=[C[j]/C[j-1]-1 for j in range(i-19,i+1)]
avg=sum(r)/20
vol=(sum((x-avg)**2 for x in r)/19)**.5*252**.5
return min(1,.15/vol) if vol else 1
""",
    ),
    "RegimeSwitchingStrategy": (
        "wrgdevs",
        "src/strategies/regime.py",
        "自基准趋势与正动量",
        "上游单列输入，标的兼作基准。高于200日均线且63日动量为正才满仓，单列排名自然入围。原版收盘按分数股调仓，佣金10基点、滑点5基点。合成趋势、周期、冲击行情分别拒单10、57、75次，冲击行情仅3笔成交，样本稀疏。",
        """
return int(i>=199 and c>sum(C[-200:])/200 and c>C[-64])
""",
    ),
}

RISK = "标准化研究回放。按收盘权益与目标权重逐日折整股，次开市价、单边0.05%，不模拟滑点。原成本及收益不可直接比较。满仓可能因跳空或费用拒单，实际仓位可能持续偏离目标，不代表可投资业绩。"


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
            RISK + note,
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
        self.order_target_size(target=int(self.broker.getvalue()*w/c))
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
