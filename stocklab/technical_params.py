"""Shared parameters for daily and intraday technical signals."""

from decimal import Decimal


def field(label, default, low=2, high=500, unit="根", step=1):
    return {"label": label, "default": default, "min": low, "max": high, "step": step, "unit": unit}


SCHEMA = {
    "cross": {"fast": field("短期均线", 20), "slow": field("长期均线", 60)},
    "ma200": {"period": field("均线周期", 200)},
    "macd": {
        "fast": field("快线周期", 12),
        "slow": field("慢线周期", 26),
        "signal": field("信号线周期", 9),
    },
    "channel": {"entry": field("突破买入周期", 55), "exit": field("跌破卖出周期", 20)},
    "rsi": {
        "period": field("RSI 周期", 14),
        "buy": field("买入阈值", 30, 0, 100, ""),
        "sell": field("卖出阈值", 50, 0, 100, ""),
    },
    "band": {
        "period": field("中轨均线周期", 20),
        "multiplier": field("标准差倍数", 2, 0.1, 10, "倍", 0.1),
    },
    "pullback": {
        "long": field("长期均线", 200),
        "short": field("短期均线", 5),
        "rsi_period": field("RSI 周期", 2),
        "buy": field("RSI 买入阈值", 10, 0, 100, ""),
    },
    "supertrend": {
        "period": field("ATR 周期", 10),
        "multiplier": field("波动幅度倍数", 3, 0.1, 10, "倍", 0.1),
    },
    "adx": {
        "period": field("方向指数周期", 14),
        "threshold": field("ADX 强度下限", 25, 0, 100, ""),
    },
    "stochastic": {
        "period": field("最高最低价窗口", 14),
        "smooth": field("%D 平滑周期", 3, 2, 100),
        "buy": field("超卖阈值", 20, 0, 100, ""),
        "sell": field("超买阈值", 80, 0, 100, ""),
    },
    "cci": {
        "period": field("典型价格窗口", 20),
        "buy": field("买入阈值", -100, -500, 500, ""),
        "sell": field("卖出阈值", 0, -500, 500, ""),
    },
    "mfi": {
        "period": field("资金流量周期", 14),
        "buy": field("买入阈值", 20, 0, 100, ""),
        "sell": field("卖出阈值", 80, 0, 100, ""),
    },
    "cmf": {
        "period": field("资金流量窗口", 20),
        "threshold": field("双向阈值", 5, 0, 99, "%"),
    },
    "chandelier": {
        "entry": field("突破回看周期", 20),
        "period": field("高点与 ATR 周期", 22),
        "multiplier": field("退出波幅倍数", 3, 0.1, 10, "倍", 0.1),
    },
    "kama": {
        "period": field("效率比周期", 10),
        "fast": field("快速平滑周期", 2),
        "slow": field("慢速平滑周期", 30),
    },
}

PARAMETER_ORDER = {
    "cross": ("fast", "slow"),
    "kama": ("fast", "slow"),
    "macd": ("fast", "slow"),
    **{name: ("buy", "sell") for name in ("rsi", "stochastic", "cci", "mfi")},
    "pullback": ("short", "long"),
}


def validate(name, spec, value):
    low, high, step = spec["min"], spec["max"], spec["step"]
    # Type identity rejects booleans. Bounds also reject infinities and NaNs.
    if step == 1:
        valid = type(value) is int and low <= value <= high
        requirement = f"{low} 至 {high} 之间的整数"
    else:
        valid = (
            type(value) in (int, float)
            and low <= value <= high
            and Decimal(str(value)) % Decimal(str(step)) == 0
        )
        requirement = f"{low} 至 {high} 之间的数，步长为 {step}"
    if not valid:
        raise ValueError(f"{name} 的{spec['label']}须为 {requirement}。")
    return value


def resolve(name, overrides):
    """Apply defaults and check ranges and ordered threshold pairs."""
    if name not in SCHEMA:
        raise ValueError(f"不支持的技术信号 {name}。")
    schema = SCHEMA[name]
    if not isinstance(overrides, dict) or overrides.keys() - schema.keys():
        raise ValueError(f"{name} 包含不支持的策略参数。")
    values = {
        key: validate(name, spec, overrides.get(key, spec["default"]))
        for key, spec in schema.items()
    }
    if name in PARAMETER_ORDER:
        a, b = PARAMETER_ORDER[name]
        if values[a] >= values[b]:
            raise ValueError(f"{name} 的{schema[a]['label']}须小于{schema[b]['label']}。")
    return values
