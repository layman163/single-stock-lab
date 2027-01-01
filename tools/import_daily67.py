"""Build pinned event and daily target entries from four reviewed source trees."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import import_daily35 as oz
import import_daily43 as ming
import import_daily65 as vip
from import_daily35 import E, Q
from import_daily43 import OWNER as M
from import_daily65 import BASE, V, vector

PREVIOUS = {M: ming, E: oz, Q: oz, V: vip}
PROJECTS = {
    k: (*mod.PROJECTS[k][:-1], mod.PROJECTS[k][-1] + "Final") for k, mod in PREVIOUS.items()
}
FILES = {**oz.FILES, **ming.FILES, V: ("LICENSE", BASE + "engine.py", BASE + "metrics.py")}
COSTS = {**oz.COSTS, V: "原版前一日0/1目标乘收盘收益，默认零换手费，无整股或拒单。"}
DISCLOSURES = {
    "MMACross": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、40/0、17/0、39/0、31/0。两档演示最低权益约10000、95827，三组10万探针最低约91093。1万演示未成交，低资金可能不足一手。部分样本成交稀疏。",
    "MRSI": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、11/0、7/0、20/0、10/0。两档演示最低权益约10000、81260，三组10万探针最低约75442。1万演示未成交，低资金可能不足一手。部分样本成交稀疏。",
    "MBollinger": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、7/0、4/0、5/0。两档演示最低权益约10000、100000，三组10万探针最低约87292。1万演示未成交，低资金可能不足一手。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "MMomentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、20/0、11/0、39/0、23/0。两档演示最低权益约10000、96245，三组10万探针最低约66344。1万演示未成交，低资金可能不足一手。部分样本成交稀疏。有场景权益不足初始资金七成，回撤风险高。",
    "MDualThrust": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、90/0、45/0、46/0、51/0。两档演示最低权益约10000、100000，三组10万探针最低约90690。1万演示未成交，低资金可能不足一手。部分样本成交稀疏。",
    "MTurtle": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、12/0、13/0、37/0、27/0。两档演示最低权益约10000、97960，三组10万探针最低约84968。1万演示未成交，低资金可能不足一手。部分样本成交稀疏。",
    "MParabolicSAR": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、124/0、75/0、54/0、64/0。两档演示最低权益约10000、81318，三组10万探针最低约91618。1万演示未成交，低资金可能不足一手。部分样本成交稀疏。",
    "MMoneyFlowIndex": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、14/0、41/0、13/0。两档演示最低权益约10000、100000，三组10万探针最低约80517。1万演示未成交，低资金可能不足一手。10万演示无成交，仅探针有成交。部分样本成交稀疏。",
    "Egenerate_ema_signals": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为23/16、17/221、7/187、54/29、35/51。两档演示最低权益约10000、99415，三组10万探针最低约18408。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Egenerate_macd_signals": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为102/25、100/219、45/229、29/229、38/214。两档演示最低权益约5277、51246，三组10万探针最低约82921。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Egenerate_moving_average_signals": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为17/3、17/159、12/73、50/31、29/50。两档演示最低权益约8970、95510，三组10万探针最低约9717。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Egenerate_momentum_signals": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为28/8、15/137、10/24、47/36、37/62。两档演示最低权益约8707、96317，三组10万探针最低约18608。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Egenerate_bollinger_signals": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/3、15/85、16/1、44/96、12/190。两档演示最低权益约2548、31215，三组10万探针最低约15419。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Egenerate_donchian_signals": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/3、15/148、12/76、20/27、14/24。两档演示最低权益约10000、96317，三组10万探针最低约49357。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Egenerate_rsi_signals": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为14/4、14/72、14/5、18/203、12/165。两档演示最低权益约2968、35413，三组10万探针最低约21308。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qma_crossover": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为229/1、345/213、385/2、470/96、477/88。两档演示最低权益约676、14715，三组10万探针最低约11331。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Qmacd_trend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为443/21、511/405、339/361、387/291、389/350。两档演示最低权益约1601、24527，三组10万探针最低约61547。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Vmoving_average_crossover": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为24/10、14/290、8/162、52/25、40/55。两档演示最低权益约9634、96653，三组10万探针最低约7786。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {}


def event(name, title, note, body):
    RULES["M" + name] = (M, ming.BASE + "strategies.py", title, note, body)


event(
    "MACross",
    "均线交叉",
    "5日与20日均线交叉时发出事件。",
    """if i<19:return 0
p=s.prev
s.prev=np.mean(C[-5:])-np.mean(C[-20:])
return 1 if p<=0<s.prev else -1 if p>=0>s.prev else 0""",
)
event(
    "RSI",
    "相对强弱回穿",
    "首根涨跌为零，原版无损失时RSI为0。上穿30买入，下穿70卖出。",
    """d=c-C[-2] if i else 0
s.up=s.up*(1-1/14)+max(0,d)/14
s.down=s.down*(1-1/14)+max(0,-d)/14
p=s.prev
s.prev=100-100/(1+s.up/s.down) if s.down else 0
if i<14:return 0
return 1 if p<=30<s.prev else -1 if p>=70>s.prev else 0""",
)
event(
    "Bollinger",
    "布林带回穿",
    "前后收盘都与当根20日样本标准差两倍通道比较。",
    """if i<20:return 0
a=np.mean(C[-20:])
d=2*np.std(C[-20:],ddof=1)
return 1 if C[-2]<=a-d<c else -1 if C[-2]>=a+d>c else 0""",
)
event(
    "Momentum",
    "二十日动量",
    "20日涨跌超过正负5%发出事件。",
    """if i<20:return 0
x=c/C[-21]-1
return 1 if x>0.05 else -1 if x< -0.05 else 0""",
)
event(
    "DualThrust",
    "前收双轨",
    "以前收加减前四根区间的一半，收盘越界发出事件。",
    """if i<4:return 0
a=C[-5:-1]
d=max(max(H[-5:-1])-min(a),max(a)-min(L[-5:-1]))*0.5
return 1 if c>C[-2]+d else -1 if c<C[-2]-d else 0""",
)
event(
    "Turtle",
    "海龟通道",
    "突破前20日高或前10日低切换内部方向，原账户只做多，不按ATR调整股数。",
    """if i<20:return 0
if s.side<=0 and c>max(H[-21:-1]):
    s.side=1
    return 1
if s.side>=0 and c<min(L[-11:-1]):
    s.side=-1
    return -1
return 0""",
)
event(
    "ParabolicSAR",
    "抛物线转向",
    "初始上行，极值更新加速，方向反转发事件。无盘中保护单。",
    """if not i:
    s.prev,s.top,s.flow,s.side=c,h,0.02,1
    return 0
s.prev+=s.flow*(s.top-s.prev)
if (s.side==1 and l<s.prev) or (s.side==-1 and h>s.prev):
    s.side=-s.side
    s.prev,s.top,s.flow=s.top,h if s.side==1 else l,0.02
    return s.side
extreme=h if s.side==1 else l
if (extreme-s.top)*s.side>0:
    s.top=extreme
    s.flow=min(s.flow+0.02,0.2)
return 0""",
)
event(
    "MoneyFlowIndex",
    "资金流回穿",
    "典型价乘成交量，14日资金流上穿20后等待下穿80，负流为零时依原式取0。",
    """a=(h+l+c)/3
s.vols.append(a*v if a>s.prev else 0)
s.slow.append(a*v if a<s.prev else 0)
s.prev=a
d=sum(s.slow[-14:])
p=s.flow
s.flow=100-100/(1+sum(s.vols[-14:])/d) if d else 0
if i<14:return 0
if not s.active and p<=20<s.flow:
    s.active=True
    return 1
if s.active and p>=80>s.flow:
    s.active=False
    return -1
return 0""",
)


def weight(path, title, note, step):
    RULES["Egenerate_" + path + "_signals"] = oz.oz(path, title, note, step)


ema = """s.fast=c if not i else 2/13*c+(1-2/13)*s.fast
s.longma=c if not i else 2/27*c+(1-2/27)*s.longma
d=s.fast-s.longma
"""
macd = (
    ema
    + """s.flow=0.2*d+0.8*s.flow
"""
)
weight("ema", "指数均线", "12日指数均线高于26日线持有。", ema + "return int(d>0)")
weight("macd", "指数差趋势", "12与26日均线差高于9日信号线持有。", macd + "return int(d>s.flow)")
weight(
    "moving_average",
    "双均线",
    "20日均线高于50日均线持有。",
    "return int(i>=49 and np.mean(C[-20:])>np.mean(C[-50:]))",
)
weight("momentum", "六十日动量", "60日收益大于零时持有。", "return int(i>=60 and c/C[-61]-1>0)")
weight(
    "bollinger",
    "下轨回归",
    "收盘低于20日下轨买入，达到中轨卖出。",
    """if i<19:return 0
a=np.mean(C[-20:])
enter=c<a-2*np.std(C[-20:],ddof=1)
leave=c>=a""",
)
weight(
    "donchian",
    "通道突破",
    "突破前50日高点入场，跌破前20日低点卖出。",
    """enter=i>=50 and c>max(H[-51:-1])
leave=i>=20 and c<min(L[-21:-1])""",
)
weight(
    "rsi",
    "强弱回归",
    "首个实际价差初始化14日递推，低于30持有，高于55退出。",
    """if not i:return 0
d=c-C[-2]
s.up=max(0,d) if i==1 else s.up*(1-1/14)+max(0,d)/14
s.down=max(0,-d) if i==1 else s.down*(1-1/14)+max(0,-d)/14
if i<14:return 0
x=100-100/(1+s.up/s.down) if s.down else 100 if s.up else float('nan')
enter=x<30
leave=x>55""",
)
RULES["Vmoving_average_crossover"] = (
    V,
    BASE + "signals.py",
    "双均线持有",
    "10日均线超过30日均线持有。",
    "return int(i>=29 and np.mean(C[-10:])>np.mean(C[-30:]))",
)
RULES["Qma_crossover"] = oz.play(
    "trend",
    "均线多空",
    "50日均线高于200日线做多，否则做空，预热期空仓。",
    "return 0 if i<199 else 1 if np.mean(C[-50:])>np.mean(C[-200:]) else -1",
)
RULES["Qmacd_trend"] = oz.play(
    "trend",
    "指数差多空",
    "前26根空仓，此后按12与26日指数差减9日信号线的符号定向。",
    macd + "return 0 if i<26 else int(np.sign(d-s.flow))",
)


def records(owner, root):
    opts = {"projects": PROJECTS, "rules": RULES, "disclosures": DISCLOSURES}
    if owner == M:
        fn = ming.prior.records
        opts.update(files_by_owner=ming.FILES, books=ming.BOOK, costs=ming.COSTS)
    else:
        fn = vector.records
        opts.update(files_by_owner=FILES, daily_owners=(E, Q, V), costs=COSTS)
    for rec, row, logic in fn(owner, root, **opts):
        if owner == M:
            row["sourceClass"] = rec["name"][1:] + "Strategy"
        rec["lines"] = row["sourceLines"]
        yield rec, row, logic


def importer(owner):
    old = PREVIOUS[owner].importer(owner)
    return SimpleNamespace(
        REPO=old.REPO,
        COMMIT=old.COMMIT,
        collect=lambda root: {
            "entries": old.collect(root)["entries"] + [row for _, row, _ in records(owner, root)]
        },
    )


def build(roots):
    items = []
    for owner in PROJECTS:
        old = PREVIOUS[owner].importer(owner).collect(roots[owner])["entries"]
        seen = {(r["sourceUrl"], tuple(r.get("sourceLines", []))) for r in old}
        # Round 35 had one function per Ozsoy file and no line locators.
        old_paths = {r["path"] for r in old}
        for rec, row, _ in records(owner, roots[owner]):
            key = row["sourceUrl"], tuple(row["sourceLines"])
            if (
                key in seen
                or (owner == E and rec["path"] in old_paths)
                or (owner == Q and rec["name"][1:] in oz.RULES)
            ):
                raise ValueError("Duplicate source entry")
            seen.add(key)
            items.append((rec, row))
    if len(items) != len(RULES):
        raise ValueError("Incomplete source set")
    return {"entries": [row for _, row in items]}, {
        "records": [rec for rec, _ in items],
        "counts": {"reviewed": len(items)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        parser.add_argument(owner, type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True)
    for name, obj in zip(("candidates", "inventory"), build(vars(args)), strict=True):
        (args.output / (name + ".json")).write_text(json.dumps(obj, ensure_ascii=False, indent=2))
