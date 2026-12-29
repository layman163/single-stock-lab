"""Web strategy form definitions and server-side validation of per-rule overrides."""

from decimal import Decimal

import bar_rules
from minute_store import PeriodError


PERIODIC = bar_rules.PERIODIC | {"core"}


def _field(label, default, low=2, high=500, unit="根", step=1):
    return dict(label=label, default=default, min=low, max=high, step=step, unit=unit)


def _trend():
    return {"samples": _field("趋势均线周期", 10, 2, 60, "期")}


def _volatility():
    return {
        "vol_window": _field("波动率回看窗口", 63, 2, 252),
        "target": _field("目标年化波动率", 20, 1, 100, "%"),
        "cap": _field("仓位上限", 100, 1, 100, "%"),
    }


# Field order is also the input order in the editor. Scheduling is resolved
# separately because defaults depend on the timeframe and legacy request fields.
SCHEMA = {
    "hold": {"allocation": _field("初始投入比例", 100, 1, 100, "%")},
    "w50": {"weight": _field("目标仓位", 50, 1, 100, "%")},
    "w75": {"weight": _field("目标仓位", 75, 1, 100, "%")},
    "w90": {"weight": _field("目标仓位", 90, 1, 100, "%")},
    "stage": {"steps": _field("分批投入次数", 12, 1, 60, "次")},
    "core": {"core_weight": _field("长期持仓比例", 50, 1, 99, "%"), **_trend()},
    "month": _trend(),
    "market": _trend(),
    "mom": {"steps": _field("动量回看周期", 12, 1, 60, "期")},
    "vol": _volatility(),
    "trendvol": {**_trend(), **_volatility()},
    "cross": {"fast": _field("短期均线", 20), "slow": _field("长期均线", 60)},
    "ma200": {"period": _field("均线周期", 200)},
    "macd": {
        "fast": _field("快线周期", 12),
        "slow": _field("慢线周期", 26),
        "signal": _field("信号线周期", 9),
    },
    "channel": {"entry": _field("突破买入周期", 55), "exit": _field("跌破卖出周期", 20)},
    "rsi": {
        "period": _field("RSI 周期", 14),
        "buy": _field("买入阈值", 30, 0, 100, ""),
        "sell": _field("卖出阈值", 50, 0, 100, ""),
    },
    "band": {
        "period": _field("中轨均线周期", 20),
        "multiplier": _field("标准差倍数", 2, 0.1, 10, "倍", 0.1),
    },
    "pullback": {
        "long": _field("长期均线", 200),
        "short": _field("短期均线", 5),
        "rsi_period": _field("RSI 周期", 2),
        "buy": _field("RSI 买入阈值", 10, 0, 100, ""),
    },
}

_ORDER = {
    "cross": ("fast", "slow"),
    "macd": ("fast", "slow"),
    "rsi": ("buy", "sell"),
    "pullback": ("short", "long"),
}


def _validate(name, spec, value):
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
        raise PeriodError(f"{name} 的{spec['label']}须为 {requirement}。")
    return value


def _resolve_one(name, overrides, default_interval):
    if not isinstance(overrides, dict):
        raise PeriodError(f"{name} 的策略参数格式无效。")
    schema = SCHEMA[name]
    extra = overrides.keys() - schema.keys()
    if name in PERIODIC:
        extra -= {"mode", "interval"}
    if extra:
        raise PeriodError(f"{name} 包含不支持的策略参数。")
    p = {
        key: _validate(name, spec, overrides.get(key, spec["default"]))
        for key, spec in schema.items()
    }
    if name in _ORDER:
        a, b = _ORDER[name]
        if p[a] >= p[b]:
            raise PeriodError(f"{name} 的{schema[a]['label']}须小于{schema[b]['label']}。")
    if name in PERIODIC:
        mode = overrides.get("mode", "bars" if default_interval else "calendar")
        if mode not in ("bars", "calendar"):
            raise PeriodError(f"{name} 的检查周期须选择按 K 线根数或按自然月末。")
        p["mode"] = mode
        if mode == "bars":
            default = default_interval or bar_rules.DEFAULT_INTERVAL
            p["interval"] = _validate(
                name, _field("检查间隔", default, 1, 252), overrides.get("interval", default)
            )
        elif "interval" in overrides:
            raise PeriodError(f"{name} 按自然月末时无需填写检查间隔。")
    return p


def resolve(body, names):
    """Return fresh, complete parameter mappings for the selected strategy IDs."""
    default_interval = bar_rules.plan(body)
    overrides = body.get("strategy_params", {})
    if not isinstance(overrides, dict):
        raise PeriodError("策略参数格式无效，请按策略分别设置参数。")
    names = tuple(names)
    if any(not isinstance(name, str) or name not in SCHEMA for name in names):
        raise PeriodError("包含未支持的策略。")
    if overrides.keys() - set(names):
        raise PeriodError("参数中包含未知或未选中的策略。")
    return {name: _resolve_one(name, overrides.get(name, {}), default_interval) for name in names}
