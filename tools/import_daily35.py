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

E, Q = "enesozs", "4realinsane300"
PROJECTS = {
    E: (
        "Quant-Strategy-Research-Platform",
        "eb73920f54009b55947ecd50c3912a823232fbeb",
        "63ec538bff065ded770692d2b0d14c9970c9b29d155ac1e06cfdbe3c45da9468",
        "Enes Taha Ozsoy",
        "MIT",
        "Ozsoy",
    ),
    Q: (
        "quant-strategies-playbook",
        "eac8e05b11e05d162dc55dfb67da5ee932bef9bb",
        "69cac9c2ef642afe94fbe2e10c32fe205faa02b818d39f4734f2d09ef1689d8a",
        "ludoonchart",
        "MIT",
        "QSP",
    ),
}
FILES = {E: ("LICENSE", "backtester.py"), Q: ("LICENSE", "qsp/core.py")}
COSTS = {
    E: "原版多头或空仓，收盘收益，次日持仓变动扣10基点。",
    Q: "空头可能产生负权益。原版多空权重按次日收盘收益，目标变化当日计费，默认零费率。",
}
DISCLOSURES = {
    "adx": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为35/17、18/179、12/173、49/70、31/59。两档演示最低权益约9682、96317，三组10万探针最低约59159。部分场景拒单多于成交，结果受执行限制影响大。",
    "atr_long": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为50/23、17/336、9/176、50/133、28/86。两档演示最低权益约9608、99842，三组10万探针最低约73942。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "keltner": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为34/18、15/269、6/164、51/73、15/145。两档演示最低权益约9696、99842，三组10万探针最低约59003。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "cci": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为33/8、36/106、24/9、36/199、12/265。两档演示最低权益约2993、34899，三组10万探针最低约13034。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金三成。",
    "stochastic": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为18/7、24/23、17/7、57/59、21/261。两档演示最低权益约2244、21243，三组10万探针最低约12415。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金三成。",
    "multi_timeframe_trend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为22/4、17/164、14/28、49/29、29/44。两档演示最低权益约10000、96317，三组10万探针最低约47503。部分场景拒单多于成交，结果受执行限制影响大。",
    "regime_filtered_trend": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为16/4、18/114、17/19、45/42、26/13。两档演示最低权益约9898、96317，三组10万探针最低约46777。部分场景拒单多于成交，结果受执行限制影响大。",
    "volatility_targeted_momentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为416/0、486/0、298/0、301/0、272/0。两档演示最低权益约9052、90451，三组10万探针最低约44961。换手频繁，成本敏感。",
    "ts_momentum": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为298/4、308/160、406/62、505/9、483/28。两档演示最低权益约7573、37023，三组10万探针最低约78787。换手频繁，成本敏感。",
    "donchian_breakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为391/6、387/340、332/154、229/5、239/61。两档演示最低权益约10000、100000，三组10万探针最低约22805。换手频繁，成本敏感。有场景权益不足初始资金三成。",
    "zscore_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为218/3、261/23、224/6、278/41、207/171。两档演示最低权益约2484、22664，三组10万探针最低约10913。换手频繁，成本敏感。有场景权益不足初始资金三成。",
    "rsi_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为253/2、393/4、264/0、184/206、150/189。两档演示最低权益约544、5094，三组10万探针最低约6239。部分场景拒单多于成交，结果受执行限制影响大。换手频繁，成本敏感。有场景权益不足初始资金三成。",
    "atr_breakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为441/36、417/392、349/213、383/174、302/171。两档演示最低权益约9696、99842，三组10万探针最低约60046。换手频繁，成本敏感。",
    "ou_reversion": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为55/2、57/22、44/9、156/11、308/8。两档演示最低权益约3727、57633，三组10万探针最低约65699。换手频繁，成本敏感。",
    "s08_media_pessimism_reversal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为73/17、27/101、3/4、6/18、0/5。两档演示最低权益约4415、91137，三组10万探针最低约76362。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s10_attention_decay": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为1/3、2/11、28/17、27/27、19/13。两档演示最低权益约8035、78205，三组10万探针最低约35747。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s14_monday_reversal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为98/35、18/75、40/48、22/64、16/66。两档演示最低权益约6948、93977，三组10万探针最低约79218。部分场景拒单多于成交，结果受执行限制影响大。",
    "s27_amihud_premium": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为3/0、3/0、15/34、17/54、3/134。两档演示最低权益约6925、69132，三组10万探针最低约61119。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s28_odd_lot_proxy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、27/17、55/37、14/247。两档演示最低权益约10000、100000，三组10万探针最低约13807。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金三成。",
    "s30_vol_weighted_rsi": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、6/0、3/3、0/10。两档演示最低权益约10000、100000，三组10万探针最低约84723。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s31_mfi_divergence": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为29/2、27/27、15/12、0/21、0/0。两档演示最低权益约7102、84866，三组10万探针最低约90521。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s32_range_compression": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为2/0、3/8、3/1、2/3、4/19。两档演示最低权益约7606、68186，三组10万探针最低约40257。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "s34_parkinson_regime": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为165/11、70/352、93/88、81/33、50/160。两档演示最低权益约1567、95670，三组10万探针最低约4958。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金三成。",
    "s38_round_number": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为104/19、95/274、107/123、87/95、84/60。两档演示最低权益约8178、75161，三组10万探针最低约39297。部分场景拒单多于成交，结果受执行限制影响大。",
    "s39_payday_effect": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为111/27、75/154、71/91、41/134、90/65。两档演示最低权益约7173、80567，三组10万探针最低约41653。部分场景拒单多于成交，结果受执行限制影响大。",
}


def oz(path, title, note, step):
    return E, "strategies/" + path + ".py", title, note, step


def play(path, title, note, step):
    return Q, "qsp/" + path + ".py", title, note, step


TR = """
s.vols.append(max(h-l,abs(h-C[-2]),abs(l-C[-2])) if i else h-l)
"""
Z = """
if i<19:
    return 0
a=C[-20:]
std=np.std(a,ddof=1)
if not std:
    return 0
z=(c-np.mean(a))/std
"""
VOL = """
if not i:
    return 0
s.vols.append(c/C[-2]-1)
if i<20:
    return 0
vol=np.std(s.vols[-20:],ddof=1)*np.sqrt(252)
"""
L = "LolStar123"
PROJECTS[L] = (
    "markets-backtesting",
    "c2096e8ef7a4b7b5d7ae53152152a13b316a9492",
    "3404e599675935610e036552b1472162e78165a05f2ef0b7529e1c9d0588e6ad",
    "LolStar123",
    "MIT",
    "QuantiHack",
)
FILES[L] = ("LICENSE",)
COSTS[L] = "将原版单一SPY输入替换为所选标的，原版按收盘收益，目标变化当日扣1基点。"


def alt(title, note, step):
    return L, "quantihack_alt_data_50.py", title, note, step


MR = """
if not s.active and buy:
    s.active=True
elif s.active and sell:
    s.active=False
return int(s.active)
"""


def rsi(n):
    return f"""
if not i:
    return 0
s.up=s.up*(1-1/{n})+max(0,c-C[-2])
s.down=s.down*(1-1/{n})+max(0,C[-2]-c)
r=100-100/(1+s.up/s.down) if i>={n} and s.down else float("nan")
"""


RULES = {
    "s08_media_pessimism_reversal": alt(
        "长均线上连跌反弹",
        "高于200日均价并连跌至少四日买入，首个上涨日退出。",
        """
s.flow=s.flow+1 if i and c<C[-2] else 0
buy=i>=199 and s.flow>=4 and c>np.mean(C[-200:])
sell=i and c>C[-2]
"""
        + MR,
    ),
    "s10_attention_decay": alt(
        "放量跳涨后暂停",
        "单日涨超1%且量超过20日均量2.5倍，随后三根空仓，其余满仓。",
        """
s.vols.append(v)
w=int(i>=s.until)
if i>=19 and v>2.5*np.mean(s.vols[-20:]) and c/C[-2]-1>.01:
    s.until=i+4
return w
""",
    ),
    "s14_monday_reversal": alt(
        "周五下跌后的周一目标",
        "最近可见周五收益低于负0.2%时只在周一给多头目标，实际下单在下一交易日执行。",
        """
if i and day.weekday()==4:
    s.prev=c/C[-2]-1
return int(day.weekday()==0 and s.prev<-.002)
""",
    ),
    "s27_amihud_premium": alt(
        "成交金额冲击溢价",
        "21日绝对收益与成交金额之比均值的252日标准分高于1.5入场，低于零退出。",
        """
if not i:
    return 0
s.vols.append(abs(c/C[-2]-1)/(c*v) if v else float('nan'))
if i<21:
    return 0
s.slow.append(np.mean(s.vols[-21:])*1e6)
if len(s.slow)<252:
    return 0
a=s.slow[-252:]
std=np.std(a,ddof=1)
z=(a[-1]-np.mean(a))/std if std else float('nan')
buy=z>1.5
sell=z<0
"""
        + MR,
    ),
    "s28_odd_lot_proxy": alt(
        "缩量弱势回升",
        "成交量低于20日均量一半且五日强弱低于40买入，强弱超过60退出。",
        """
s.vols.append(v)
"""
        + rsi(5)
        + """
buy=i>=19 and v<.5*np.mean(s.vols[-20:]) and r<40
sell=r>60
"""
        + MR,
    ),
    "s30_vol_weighted_rsi": alt(
        "放量超卖与长趋势",
        "二日强弱低于10，高于200日均价且量超20日均量1.3倍时买入，站上五日均线退出。",
        """
s.vols.append(v)
"""
        + rsi(2)
        + """
buy=i>=199 and r<10 and c>np.mean(C[-200:]) and v>1.3*np.mean(s.vols[-20:])
sell=i>=4 and c>np.mean(C[-5:])
"""
        + MR,
    ),
    "s31_mfi_divergence": alt(
        "趋势内低点与资金流背离",
        "收盘为20日低点、14日资金流指数高于30且高于200日均线时入场，升破五日均线退出。",
        """
tp=(h+l+c)/3
s.vols.append(tp*v if tp>s.prev else -tp*v if tp<s.prev else 0)
s.prev=tp
a=s.vols[-14:]
neg=-sum(min(t,0) for t in a)
pos=sum(max(t,0) for t in a)
buy=i>=199 and c==min(C[-20:]) and neg and 100-100/(1+pos/neg)>30 and c>np.mean(C[-200:])
sell=i>=4 and c>np.mean(C[-5:])
"""
        + MR,
    ),
    "s32_range_compression": alt(
        "长趋势内振幅收缩",
        "五日与65日高低区间之比小于0.3且收盘高于200日均线入场，比值大于0.6退出。",
        """
if i<64:
    return 0
width=max(H[-65:])-min(L[-65:])
ratio=(max(H[-5:])-min(L[-5:]))/width if width else float('nan')
buy=i>=199 and ratio<.3 and c>np.mean(C[-200:])
sell=ratio>.6
"""
        + MR,
    ),
    "s34_parkinson_regime": alt(
        "高低价波动切换",
        "高低波动相对收盘波动超过1.2时按42日动量，其他时间按独立持续更新的二日强弱15入70出。",
        rsi(2)
        + """
s.active=(s.active or r<15) and not r>70
s.vols.append(c/C[-2]-1)
if i>=21:
    sd=np.std(s.vols[-21:],ddof=1)
    pk=np.mean(np.log(np.array(H[-21:])/L[-21:]))/np.sqrt(4*np.log(2))
    if sd>0 and pk/sd>1.2:
        return int(i>=42 and c>C[-43])
return int(s.active)
""",
    ),
    "s38_round_number": alt(
        "回避整数关口",
        "距离最近十元整数倍不足股价0.5%时空仓，其他时间持有，对报价单位敏感。",
        """
return int(abs(c-round(c/10)*10)/c>=.005)
""",
    ),
    "s39_payday_effect": alt(
        "月初五日目标",
        "每月数据中前五个交易观察日给多头目标，月中开始的首月按样本起点计。",
        """
key=day.year*12+day.month
s.flow=s.flow+1 if s.until==key else 1
s.until=key
return int(s.flow<=5)
""",
    ),
    "adx": oz(
        "adx",
        "ADX 与正向动量确认",
        "收盘高于50日均线，14日指数平滑ADX至少25且正DI占优时持有，否则空仓。",
        """
a=h-H[-2] if i else 0
b=L[-2]-l if i else 0
s.up=(s.up*13+(a if a>max(0,b) else 0))/14
s.down=(s.down*13+(b if b>max(0,a) else 0))/14
if i>=13 and s.up+s.down:
    dx=100*abs(s.up-s.down)/(s.up+s.down)
    s.atr=(13*s.atr+dx)/14 if s.valid else dx
    s.valid+=1
return int(i>=49 and s.valid>=14 and c>np.mean(C[-50:]) and s.atr>=25 and s.up>s.down)
""",
    ),
    "atr_long": oz(
        "atr_breakout",
        "前期均价加振幅突破",
        "高于昨日20日均价加14日简单平均真实振幅入场，低于昨日均价退出。",
        TR
        + """
if i<20:
    return 0
m=np.mean(C[-21:-1])
enter=c>m+np.mean(s.vols[-15:-1])
leave=c<m
""",
    ),
    "keltner": oz(
        "keltner",
        "前日指数通道突破",
        "前日20日指数均价加两倍14日平滑真实振幅为入场线，跌破前日中线退出。",
        """
if i>=20:
    s.active=(s.active or c>s.prev+2*s.atr) and c>=s.prev
s.prev=(19*s.prev+2*c)/21 if i else c
s.atr=(13*s.atr+max(h-l,abs(h-C[-2]),abs(l-C[-2])))/14 if i else h-l
return int(s.active)
""",
    ),
    "cci": oz(
        "cci",
        "典型价逆向回归中线",
        "20日CCI低于负100入场，回到零或以上退出，零偏差时保持。",
        """
s.vols.append((h+l+c)/3)
if i<19:
    return 0
a=np.array(s.vols[-20:])
d=a-a.mean()
mad=np.mean(abs(d))
if not mad:
    return int(s.active)
cci=d[-1]/(.015*mad)
enter=cci< -100
leave=cci>=0
""",
    ),
    "stochastic": oz(
        "stochastic",
        "区间低位至高位持有",
        "14日原始随机值低于20买入，高于80退出，区间无振幅时保持。",
        """
if i<13:
    return 0
a,b=min(L[-14:]),max(H[-14:])
if a==b:
    return int(s.active)
k=100*(c-a)/(b-a)
enter=k<20
leave=k>80
""",
    ),
    "multi_timeframe_trend": oz(
        "multi_timeframe_trend",
        "日周收盘双重趋势",
        "收盘高于50日均价，最近已结束的周五周期收盘高于20周均价时持有。",
        """
friday=day.toordinal()+(4-day.weekday())%7
if i and friday!=s.until:
    s.slow.append(C[-2])
    missing=(friday-s.until)//7-1
    if missing:
        s.slow.extend([float('nan')]*min(20,missing))
s.until=friday
a=s.slow[-19:]+[c] if day.weekday()==4 else s.slow[-20:]
return int(i>=49 and len(a)==20 and a[-1]>np.mean(a) and c>np.mean(C[-50:]))
""",
    ),
    "regime_filtered_trend": oz(
        "regime_filtered_trend",
        "低波动长均线过滤",
        "收盘高于100日均价且20日年化波动不超过35%时持有。",
        VOL
        + """
return int(i>=99 and c>np.mean(C[-100:]) and vol<=.35)
""",
    ),
    "volatility_targeted_momentum": oz(
        "volatility_targeted_momentum",
        "波动定额动量",
        "60日收益为正才持有，按15%目标波动除以20日年化波动，最多满仓，零波动空仓。",
        VOL
        + """
return min(1,.15/vol) if i>=60 and c>C[-61] and vol>0 else 0
""",
    ),
    "ts_momentum": play(
        "trend",
        "跳过最近月的年度动量",
        "按21日前收盘相对252日前收盘的变化方向持多或空。",
        """
return np.sign(C[-22]/C[-253]-1) if i>=252 else 0
""",
    ),
    "donchian_breakout": play(
        "trend",
        "双向收盘通道优先反手",
        "突破前55根收盘极值可直接反手，反向穿越前20根收盘极值时平仓。",
        """
if i<55:
    return 0
a=C[-56:-1]
if s.side<=0 and c>max(a):
    s.side=1
elif s.side>=0 and c<min(a):
    s.side=-1
elif (s.side>0 and c<min(a[-20:])) or (s.side<0 and c>max(a[-20:])):
    s.side=0
return s.side
""",
    ),
    "zscore_reversion": play(
        "mean_reversion",
        "偏离入场与窄带清仓",
        "空仓时20日标准分超过正负2反向入场，仅绝对值低于0.5平仓，不直接反手。",
        Z
        + """
if not s.side and abs(z)>2:
    s.side=1 if z<0 else -1
elif abs(z)<.5:
    s.side=0
return s.side
""",
    ),
    "rsi_reversion": play(
        "mean_reversion",
        "双向强弱反转与中线退出",
        "14日Wilder强弱值低于30多、高于70空，可直接反手，否则回到50平仓。",
        """
if i<14:
    return 0
if i==14:
    a=np.diff(C)
    s.up=np.maximum(a,0).mean()
    s.down=np.maximum(-a,0).mean()
else:
    s.up=(13*s.up+max(c-C[-2],0))/14
    s.down=(13*s.down+max(C[-2]-c,0))/14
r=100 if not s.down else 100-100/(1+s.up/s.down)
if r<30:
    s.side=1
elif r>70:
    s.side=-1
elif (s.side>0 and r>=50) or (s.side<0 and r<=50):
    s.side=0
return s.side
""",
    ),
    "atr_breakout": play(
        "regime",
        "振幅通道双向反手",
        "突破昨日20日均价上下两倍20日平均真实振幅可直接反手，否则穿过当日中线退出。",
        TR
        + """
if i<20:
    return 0
m=np.mean(C[-21:-1])
w=2*np.mean(s.vols[-21:-1])
now=np.mean(C[-20:])
if c>m+w:
    s.side=1
elif c<m-w:
    s.side=-1
elif (s.side>0 and c<now) or (s.side<0 and c>now):
    s.side=0
return s.side
""",
    ),
    "ou_reversion": play(
        "mean_reversion",
        "滚动均衡价与半衰期调权",
        "120日对数价格拟合均衡价，半衰期不超过30且偏离超半个均衡标准差时反向调权，上限1。",
        """
if i<120:
    return 0
x=np.log(C[-120:])
dx=np.diff(x)
a,b=np.linalg.lstsq(np.column_stack([np.ones_like(x[:-1]),x[:-1]]),dx,rcond=None)[0]
theta=-b
if theta<=0 or np.log(2)/theta>30:
    return 0
m=-a/b
resid=dx+theta*(x[:-1]-m)
sd=np.std(resid,ddof=1)/np.sqrt(max(1e-12,2*theta-theta**2))
dev=(x[-1]-m)/sd if sd>0 else 0
return -np.clip(dev,-1,1) if abs(dev)>.5 else 0
""",
    ),
}
RISK = "标准化研究回放。按收盘权益与目标权重逐日折整股，次开市价、单边0.05%，不模拟滑点、借券和强平。原成本及收益不可直接比较。满仓可能因跳空或费用拒单，实际仓位可能持续偏离目标，不代表可投资业绩。"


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
            RISK + COSTS[owner] + note + DISCLOSURES.get(name, ""),
            framework,
        )
        logic = "import numpy as np\n" + signal(name, step)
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
