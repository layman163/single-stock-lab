"""Pinned daily AmpyFin functions. Only the isolated runners may execute them."""

import argparse
import ast
import json
import subprocess
from pathlib import Path
from textwrap import indent

from import_user_rules import digest, entry, sha

REPO = "https://github.com/yeonholee50/ampyfin"
COMMIT = "6c324e9ae386ea59bd230ff813cc68661c95dc40"
LICENSE = "MIT_LICENSE.txt"
MIT = "408863c1adf4d1cb1639f7ecd5fa4908c72238120a48502453cfbea603d8c628"
FILES = [
    "strategies/archived_strategies/trading_strategies_v2.py",
    "strategies/archived_strategies/trading_strategies_v2_1.py",
    "strategies/talib_indicators.py",
]
TA = {
    "HT_TRENDLINE",
    "KAMA",
    "MAMA",
    "MIDPRICE",
    "ADX",
    "AROON",
    "BOP",
    "CCI",
    "CMO",
    "MINUS_DI",
    "PLUS_DI",
    "STOCHRSI",
    "TRIX",
    "ULTOSC",
    "AD",
    "ADOSC",
    "OBV",
    "HT_DCPERIOD",
    "HT_DCPHASE",
    "HT_PHASOR",
    "HT_SINE",
    "AVGPRICE",
    "MEDPRICE",
    "BETA",
    "CORREL",
    "LINEARREG",
    "LINEARREG_SLOPE",
    "TSF",
}
SKIP = {
    "conners_rsi",
    "adaptive_momentum",
    "psar",
    "heikin_ashi",
    "fractal_adaptive_moving_average",
    "center_of_gravity",
    "wavelet_decomposition",
    "entropy_flow",
    "topological_data_analysis",
    "wavelet_momentum",
    "zeta_potential",
}


def read(root, path):
    return subprocess.check_output(
        ["git", "-C", str(root), "cat-file", "blob", COMMIT + ":" + path]
    )


def inventory(root, include_excluded=False):
    if sha(root) != COMMIT or digest(read(root, LICENSE)) != MIT:
        raise ValueError("Wrong version or license")
    for path in FILES:
        raw = read(root, path)
        src = raw.decode()
        defs = {f.name: f for f in ast.parse(src).body if isinstance(f, ast.FunctionDef)}
        for name in defs:
            if not name.endswith(("_strategy", "_indicator")) or name == "simulate_strategy":
                continue
            key = name.removesuffix("_indicator").removesuffix("_strategy")
            ta = path == FILES[2]
            if not include_excluded and ((ta and key not in TA) or key in SKIP):
                continue
            names = [name] + (["simulate_strategy"] if ta else [])
            lines = src.splitlines()
            code = "\n\n".join(
                "\n".join(lines[defs[n].lineno - 1 : defs[n].end_lineno]) for n in names
            )
            yield {
                "key": key,
                "ta": ta,
                "path": path,
                "source": digest(raw),
                "name": name,
                "code": code,
            }


# Wait only for mandatory history. No runtime exception is converted into a trade.
START = {
    "momentum": 50,
    "mean_reversion": 20,
    "triple_moving_average": 2,
    "volume_price_trend": 2,
    "dual_thrust": 4,
    "price_channel": 2,
    "ultimate_oscillator": 28,
    "trix": 21,
    "kauffman_efficiency": 21,
    "phase_change": 23,
    "simple_trend_reversal": 3,
}
RULES = {
    "rsi": "简单涨跌均值 RSI14 分级反转",
    "bollinger_bands": "双层标准差通道分级反转",
    "momentum": "十日与五十日均价比打分",
    "mean_reversion": "相对二十日均价的百分比折价",
    "triple_moving_average": "三均线方向与交叉分级调仓",
    "volume_price_trend": "量价趋势线对十五日均线分级",
    "keltner_channel": "真实波幅通道中线内外分层反转",
    "dual_thrust": "开盘价与四日双向区间评分",
    "hull_moving_average": "简单均线组合及其斜率分级",
    "dema": "双指数均线斜率与偏离联合评分",
    "price_channel": "前二十日中轨加减仓与下破清仓",
    "mass_index": "双平滑振幅比阈值穿越",
    "ultimate_oscillator": "七、十四、二十八日买压分段评分",
    "trix": "三重指数变动相对九日信号线的区间评分",
    "williams_vix_fix": "高点回撤对自身均值和上轨分级",
    "dpo": "滞后收盘偏离历史最大幅度归一化",
    "schaff_trend_cycle": "指数差双重区间归一化",
    "volume_weighted_macd": "成交量加权价的指数差交叉",
    "relative_vigor_index": "实体与振幅均值之比穿越信号线",
    "kauffman_efficiency": "二十日方向效率阈值分级",
    "phase_change": "收益与一阶差的相角变化叠加动量",
    "volatility_breakout": "波幅通道突破与放量判别",
    "momentum_divergence": "十四日价格与强弱指标背离反转",
    "bollinger_band_width": "标准差通道内相对位置顺势分级",
    "force_index": "价差乘量平滑后按绝对力度分级",
    "ichimoku_cloud": "区间转换线、基准线与跨度分级",
    "euler_fibonacci_zone": "二十日区间取模分区反转",
    "pairs_trading": "单股日收益标准分分级反转",
    "kalman_filter": "卡尔曼估计偏离百分比",
    "simple_trend_reversal": "连续两日或三日同向后分级反转",
    "HT_TRENDLINE": "收盘相对希尔伯特瞬时趋势线",
    "KAMA": "收盘相对考夫曼自适应均线",
    "MAMA": "收盘相对梅萨自适应均线",
    "ADX": "趋势强度高于25加仓低于20减仓",
    "AROON": "阿隆上下线分别越过70，上线优先",
    "BOP": "开收盘力量正负调仓",
    "CCI": "典型价顺势指标突破正负100",
    "CMO": "钱德动量突破正负50",
    "STOCHRSI": "随机强弱快线低于20买入高于80卖出",
    "AD": "累计资金流向正负分批调仓",
    "ADOSC": "资金流向快慢指数差正负调仓",
    "OBV": "累计能量潮相对零轴调仓",
    "HT_DCPHASE": "希尔伯特主周期相位正负调仓",
    "HT_PHASOR": "希尔伯特同相分量正负调仓",
    "HT_SINE": "希尔伯特正弦线正负调仓",
    "MEDPRICE": "收盘相对当日高低中点",
    "BETA": "五日高低价贝塔值相对一调仓",
    "LINEARREG": "收盘相对线性拟合终点",
    "LINEARREG_SLOPE": "线性回归斜率正负调仓",
}


def reason(key):
    if key in RULES:
        return "reviewed"
    if key in SKIP:
        return "external_dependency_or_expensive_loop"
    if key.startswith("CDL"):
        return "pattern_family"
    if key in ("chande_momentum", "aroon"):
        return "reference_resource_limit"
    if key in ("fractal_market_hypothesis", "levy_distribution"):
        return "no_probe_fills"
    if key in (
        "vortex_indicator",
        "kst",
        "stochastic_momentum",
        "fisher_transform",
        "ehlers_fisher",
        "klinger_oscillator",
        "money_flow_index",
        "on_balance_volume",
        "stochastic_oscillator",
        "regime_switching",
        "information_flow",
        "quantum_oscillator",
    ):
        return "undefined_or_early_signal_review"
    if key in ("elder_ray", "complex_network", "HT_DCPERIOD", "CORREL"):
        return "one_sided_or_sparse"
    if key in ("rainbow_oscillator", "adaptive_channel", "adaptive_momentum_filter"):
        return "window_or_numerical_review"
    return "overlap_or_unselected_signal"


# Reviewed separately. Keep round 15 exports reproducible.
FOLLOWUP = {
    "BBANDS": "二十日布林外轨反转分批调仓",
    "SAR": "零加速抛物线转向位上下调仓",
    "APO": "十二与二十六日简单均价差方向",
    "AROONOSC": "十四日近高近低时距差方向",
    "MACD": "指数差相对信号线的柱值方向",
    "MFI": "量价资金流低于20买高于80卖",
    "MINUS_DI": "负向动向值低于20买高于25卖",
    "PLUS_DI": "正向动向值高于25买低于20卖",
    "MOM": "十日收盘净变化方向",
    "STOCH": "五日随机慢K低于20买高于80卖",
    "ULTOSC": "三窗口买压低于30买高于70卖",
    "WILLR": "十四日威廉值低于负80买高于负20卖",
    "LINEARREG_INTERCEPT": "收盘相对十四日回归起点",
    "VAR": "五日价格方差高于20买低于10卖",
    "CDL3INSIDE": "三内升降确认后分批调仓",
    "CDL3OUTSIDE": "三外升降确认后分批调仓",
    "CDLBELTHOLD": "捉腰带线方向分批调仓",
    "CDLDOJISTAR": "跳空十字星反转分批调仓",
    "CDLENGULFING": "实体吞没方向分批调仓",
    "CDLHARAMI": "孕线反转分批调仓",
    "CDLHIKKAKE": "内包线假突破与确认分批调仓",
    "CDLLONGLINE": "长实体短影线方向分批调仓",
    "CDLSPINNINGTOP": "纺锤线实体方向分批调仓",
    "CDLXSIDEGAP3METHODS": "缺口三法方向分批调仓",
}

# Only mutually non-nested trigger sets in the reviewed candle pairs.
CANDLES = {
    "CDLCLOSINGMARUBOZU": "长实体收盘端短影方向分批调仓",
    "CDLSHORTLINE": "短实体双短影方向分批调仓",
    "CDLTASUKIGAP": "跳空后反色未补缺口方向分批调仓",
}


def selection(followup=False, candles=False):
    if followup and candles:
        raise ValueError("Choose one cohort")
    return CANDLES if candles else FOLLOWUP if followup else RULES


NO_FILLS = {
    "ATR",
    "CDL2CROWS",
    "CDL3BLACKCROWS",
    "CDL3STARSINSOUTH",
    "CDLABANDONEDBABY",
    "CDLADVANCEBLOCK",
    "CDLCONCEALBABYSWALL",
    "CDLCOUNTERATTACK",
    "CDLDARKCLOUDCOVER",
    "CDLEVENINGDOJISTAR",
    "CDLEVENINGSTAR",
    "CDLHANGINGMAN",
    "CDLIDENTICAL3CROWS",
    "CDLINNECK",
    "CDLKICKING",
    "CDLKICKINGBYLENGTH",
    "CDLMATHOLD",
    "CDLONNECK",
    "CDLPIERCING",
    "CDLSHOOTINGSTAR",
    "CDLSTALLEDPATTERN",
    "CDLTHRUSTING",
    "CDLUNIQUE3RIVER",
    "CDLUPSIDEGAP2CROWS",
    "MINUS_DM",
    "NATR",
    "STDDEV",
    "TRANGE",
}

ONE_SIDE = {
    "CDL3LINESTRIKE",
    "CDL3WHITESOLDIERS",
    "CDLBREAKAWAY",
    "CDLDOJI",
    "CDLDRAGONFLYDOJI",
    "CDLGAPSIDESIDEWHITE",
    "CDLGRAVESTONEDOJI",
    "CDLHAMMER",
    "CDLHIKKAKEMOD",
    "CDLHOMINGPIGEON",
    "CDLINVERTEDHAMMER",
    "CDLLADDERBOTTOM",
    "CDLLONGLEGGEDDOJI",
    "CDLMATCHINGLOW",
    "CDLMORNINGDOJISTAR",
    "CDLMORNINGSTAR",
    "CDLRICKSHAWMAN",
    "CDLRISEFALL3METHODS",
    "CDLSEPARATINGLINES",
    "CDLSTICKSANDWICH",
    "CDLTAKURI",
    "CDLTRISTAR",
    "CORREL",
    "HT_DCPERIOD",
    "HT_TRENDMODE",
    "PLUS_DM",
    "SAREXT",
    "information_flow",
    "regime_switching",
}


def probe(recipe):
    k = recipe["key"]
    return (
        k not in RULES
        and k not in SKIP
        and (recipe["ta"] or reason(k) == "undefined_or_early_signal_review")
    )


def disposition(r):
    k = r["key"]
    if k in RULES:
        return "already_published"
    if k in FOLLOWUP:
        return "reviewed"
    if not probe(r):
        return "previously_excluded"
    if k in {"TRIX", "RSI"}:
        return "existing_casefolded_entry"
    if k in NO_FILLS:
        return "no_probe_fills"
    if k in ONE_SIDE:
        return "one_sided"
    if not r["ta"]:
        return "undefined_or_early_signal_review"
    if k in {"ROC", "ROCP", "ROCR", "ROCR100", "PPO", "LINEARREG_ANGLE"}:
        return "equivalent_direction"
    if k in {"CDLTASUKIGAP", "CDLMARUBOZU"}:
        return "sparse"
    return "overlap_or_unselected_signal"


def queue(root, followup=False, candles=False):
    # Decisions apply only to the pinned revision. No downloaded function is called.
    from collections import Counter

    selected = selection(followup, candles)
    records = []
    for recipe in inventory(root, include_excluded=True):
        k = recipe["key"]
        if candles:
            if k in CANDLES:
                status = "reviewed"
            elif k in RULES or k in FOLLOWUP:
                status = "already_published"
            elif k in {"CDLHIGHWAVE", "CDLHARAMICROSS", "CDLMARUBOZU"}:
                status = "nested_triggers"
            else:
                status = disposition(recipe)
        else:
            status = disposition(recipe) if followup else reason(k)
        records.append(
            {
                "function": recipe["name"],
                "path": recipe["path"],
                "sha256": recipe["source"],
                "recipeSha256": digest(recipe["code"].encode()),
                "reason": status,
                "id": entry(REPO, COMMIT, recipe["path"], "Ampy_" + k, "", "MIT", "", "AmpyFin")[
                    "id"
                ]
                if k in selected
                else None,
            }
        )
    return {
        "repository": REPO,
        "commit": COMMIT,
        "licenseSha256": MIT,
        "counts": Counter(x["reason"] for x in records),
        "records": records,
    }


def collect(root, rules=None):
    if rules is None:
        rules = RULES | FOLLOWUP | CANDLES
    notice = indent(read(root, LICENSE).decode().strip(), "# ")
    control = read(root, "control.py")
    if digest(control) != "1d1fb36881c8f0def54683339cd9050a17057c241811699954683e89cb7cc5ee":
        raise ValueError("Wrong sizing source")
    result = []
    for r in inventory(root, include_excluded=True):
        k = r["key"]
        if k not in rules:
            continue
        ta = r["ta"]
        title = rules[k]
        start = START.get(k, 1)
        name = "Ampy_" + k
        source_files = {LICENSE: MIT}
        if ta:
            source_files["control.py"] = digest(control)
            note = "单独使用原买卖函数及 simulate_strategy，每次最多净值10%买入，卖出持股的一半（至少一股），可连续调仓。"
        else:
            note = f"上游归档函数 {r['name']}，保留原强弱分档及返回股数，单次买入以净值10%为基数，允许重复申报。"
        if k.startswith("CDL"):
            note += "原版形态值为正买、为负卖、为零不操作，不另加趋势过滤。"
        if k == "CDLTASUKIGAP":
            note += "合成样本成交稀少，部分情景无完整买卖。 "
        if k == "VAR":
            note += "方差阈值为绝对价格平方，受价格单位影响。"
        if start > 1:
            note += f"历史不足{start}根时等待。"
        note += " 按日线收盘可见前缀判断，下一开盘市价、工作台费用，跳空或费用可拒单。未复现组合排名、实盘账户或其收益。"
        row = entry(REPO, COMMIT, r["path"], name, "AmpyFin · " + title, "MIT", note, "AmpyFin")
        cols = "Open High Low Close Volume"
        if not ta:
            cols = cols.lower()
        fn = r["name"]
        call = f"simulate_strategy({fn}, *args)" if ta else f"{fn}(*args)"
        body = f"""import backtrader as bt
import pandas as pd
import numpy as np
{"import talib as ta" if ta else ""}
{"trade_asset_limit = 0.1" if ta else ""}

{r["code"]}

class {name}(bt.Strategy):
    def __init__(self):
        self.history_rows = []

    def next(self):
        d = self.data
        close = d.close[0]
        self.history_rows.append((d.open[0], d.high[0], d.low[0], close, d.volume[0]))
        if len(self.history_rows) < {start}:
            return
        bars = pd.DataFrame(np.asarray(self.history_rows), columns="{cols}".split())
        args = (d._name, close, bars, self.broker.getcash(), self.position.size, self.broker.getvalue())
        action, qty, *_ = {call}
        if qty and action in ("buy", "strong buy"):
            self.buy(size=int(qty))
        elif qty and action in ("sell", "strong sell"):
            self.sell(size=int(qty))
"""
        row.update(
            author="Yeon Lee",
            sourceSha256=r["source"],
            sourceFiles=source_files,
            fingerprint=digest(ast.dump(ast.parse(r["code"])).encode()),
            code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Adapted for Single Stock Lab: isolated daily history and next-open execution.
{notice}

{body}""",
        )
        result.append(row)
    if len(result) != len(rules):
        raise ValueError("Missing upstream function")
    return {"entries": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--followup", action="store_true")
    group.add_argument("--candles", action="store_true")
    parser.add_argument("--inventory", type=Path)
    a = parser.parse_args()
    if a.inventory:
        a.inventory.write_text(
            json.dumps(queue(a.root, a.followup, a.candles), indent=2), encoding="utf8"
        )
    a.output.write_text(
        json.dumps(collect(a.root, selection(a.followup, a.candles)), ensure_ascii=False)
    )
