"""Rebuild pinned upstream records previously held for similar signals."""

import argparse
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import import_daily39 as stock
import import_daily42 as old
import import_daily44 as liang
import import_daily46 as daily
import import_daily47 as recent

X, L, Q = stock.X, liang.OWNER, daily.Q
BUILDERS = {X: stock, L: liang, Q: daily}
HISTORY = {X: old, L: liang, Q: recent}
PROJECTS = {k: (*b.PROJECTS[k][:-1], b.PROJECTS[k][-1] + "Records") for k, b in BUILDERS.items()}
DISCLOSURES = {
    "XVWAPReversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为140/2、123/23、157/33、80/36、94/78。两档演示最低权益约4973、54376，三组10万探针最低约46622。部分场景拒单频繁，现金约束显著影响回放。有场景权益不足初始资金七成，回撤风险高。",
    "XWedgePattern": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为33/3、32/11、0/0、0/0、9/0。两档演示最低权益约10000、100000，三组10万探针最低约100000。部分样本成交稀疏。",
    "Latr": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/3、2/11、8/2、3/1、6/4。两档演示最低权益约8035、78205，三组10万探针最低约33772。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Lannual_std": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/3、2/11、60/8、282/26、351/11。两档演示最低权益约8035、78205，三组10万探针最低约21653。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
    "Qmomentum_skip": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为22/3、22/51、16/6、9/172、24/76。两档演示最低权益约3238、31374，三组10万探针最低约24500。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qrsi_trend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为32/17、18/298、6/197、61/47、40/73。两档演示最低权益约9808、99415，三组10万探针最低约54335。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qaroon": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为48/30、43/245、12/173、52/50、40/91。两档演示最低权益约8438、97662，三组10万探针最低约27160。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "Qibs_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为141/22、134/213、115/95、101/34、74/177。两档演示最低权益约501、36461，三组10万探针最低约4212。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}
RULES = {}


def add(owner, name, path, title, note, body):
    RULES[name] = (owner, path, title, note, body)


add(
    X,
    "XVWAPReversion",
    "src/strategies/trend/trend_complete.py",
    "量加权中枢偏离回归",
    "20日典型价量加权均值上下两倍未加权典型价样本标准差，收盘越界逆向。仅日线代理。",
    """s.vols.append(v)
s.slow.append((h+l+c)/3)
if i<19 or not sum(s.vols[-20:]):return 0
x=s.slow[-20:]
m=np.average(x,weights=s.vols[-20:])
d=2*np.std(x,ddof=1)
return 1 if c<m-d else -1 if c>m+d else 0""",
)
add(
    X,
    "XWedgePattern",
    "src/strategies/pattern/pattern_strategies.py",
    "滞后收窄后的突破",
    "30日前结束的30日高低幅度不足10%，收盘突破此前30日高低才顺向。",
    """if i<59 or (max(H[-60:-30])-min(L[-60:-30]))/min(L[-60:-30])>=0.1:return 0
return 1 if c>max(H[-31:-1]) else -1 if c<min(L[-31:-1]) else 0""",
)
add(
    L,
    "Latr",
    "src/strategies.py",
    "真实波幅异常减半",
    "14日真实波幅均值超过自身100日均值的1.5倍时减半，按价格振幅和缺口判断。",
    """if not i:s.tr=[];s.hist=[]
s.tr.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
if i<13:return 1
a=sum(s.tr[-14:])/14
s.hist.append(a)
return .5 if len(s.hist)>=100 and a>1.5*sum(s.hist[-100:])/100 else 1""",
)
add(
    Q,
    "Qmomentum_skip",
    "strategies/more.py",
    "跳过近月的正动量",
    "仅比较20日前和120日前收盘，前者高时持有。",
    """return int(i>=120 and C[-21]>C[-121])""",
)
add(
    Q,
    "Qrsi_trend",
    "strategies/more.py",
    "强弱顺势锁存",
    "指数加权涨跌幅强弱超过55买入，低于45离场，平均跌幅为零时按原版不触发。",
    """if i==0:return 0
d=c-C[-2]
u=max(d,0)
b=max(-d,0)
s.flow=u if i==1 else (1-1/14)*s.flow+u/14
s.decay=b if i==1 else (1-1/14)*s.decay+b/14
r=100-100/(1+s.flow/s.decay) if s.decay else float('nan')
enter=r>55
leave=r<45""",
)
add(
    Q,
    "Qaroon",
    "strategies/more.py",
    "近期高点领先",
    "26根内最高价首次出现位置得分高于70且晚于最低价首次位置时持有。",
    """if i<25:return 0
a=np.argmax(H[-26:])
return int(4*a>70 and a>np.argmin(L[-26:]))""",
)
add(
    L,
    "Lannual_std",
    "src/strategies.py",
    "年化波动降仓",
    "20日收益年化样本波动超过30%时减半。",
    """if i<19:return 1
x=[C[j]/C[j-1]-1 if j else 0 for j in range(i-19,i+1)]
return .5 if np.std(x,ddof=1)*252**.5>.30 else 1""",
)
add(
    Q,
    "Qibs_reversion",
    "strategies/more.py",
    "日内区间位置反转",
    "收盘在当日区间下20%入，高于70%出，零振幅维持。",
    """vpos=(c-l)/(h-l) if h>l else float('nan')
enter=vpos<.2
leave=vpos>.7""",
)


def records(owner, root):
    builder = BUILDERS[owner]
    for n, item in RULES.items():
        if item[0] != owner:
            continue
        source = recent if n == "Qibs_reversion" else old if owner == X else builder
        for r, row, logic in builder.records(
            owner, root, projects=source.PROJECTS, rules={n: item}, disclosures=DISCLOSURES
        ):
            row["framework"] = PROJECTS[owner][-1]
            name = r["name"][1:]
            if owner == X:
                row["sourceClass"] = name
            else:
                row["sourceFunction"] = name + ("_strategy" if owner == L else "")
            row["note"] += "按上游真实记录收录，可能与其他策略相似。"
            yield r, row, logic


def importer(owner):
    prior = HISTORY[owner].importer(owner)
    return SimpleNamespace(
        REPO=prior.REPO,
        COMMIT=prior.COMMIT,
        collect=lambda root: {
            "entries": prior.collect(root)["entries"] + [row for _, row, _ in records(owner, root)]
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
