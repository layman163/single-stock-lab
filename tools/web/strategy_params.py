"""Web strategy form definitions and server-side validation of per-rule overrides."""

import re

from stocklab import technical_params
from stocklab.technical_params import PARAMETER_ORDER, field as _field

import bar_rules
from intraday_presets import INTRADAY_CLASSICS
from minute_store import LABELS, PeriodError


PERIODIC = bar_rules.PERIODIC | {"core"}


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
    **technical_params.SCHEMA,
}

# Reserve the original four browser slots for existing user configurations.
# These daily snapshots and the intraday presets are independent of edits
# to standalone signals and do not change the offline CLI registry.
CLASSICS = {
    "combo5": dict(
        name="双均线与MACD", method="any",
        members=[
            dict(rule="cross", params=dict(fast=20, slow=60)),
            dict(rule="macd", params=dict(fast=8, slow=17, signal=9)),
        ],
    ),
    "combo6": dict(
        name="底仓与通道突破", method="weighted",
        members=[
            dict(rule="hold", weight=60, params=dict(allocation=100)),
            dict(rule="ma200", weight=20, params=dict(period=200)),
            dict(rule="channel", weight=20, params=dict(entry=20, exit=10)),
        ],
    ),
    "combo7": dict(
        name="均线或RSI(2)", method="any",
        members=[
            dict(rule="ma200", params=dict(period=200)),
            dict(rule="rsi", params=dict(period=2, buy=10, sell=70)),
        ],
    ),
    "combo8": dict(
        name="趋势与超跌", method="any",
        members=[
            dict(rule="band", params=dict(period=20, multiplier=2)),
            dict(rule="rsi", params=dict(period=5, buy=30, sell=50)),
            dict(rule="ma200", params=dict(period=200)),
        ],
    ),
    "combo9": dict(
        name="量价趋势三选二", method="vote", threshold=2,
        members=[
            dict(rule="ma200", params=dict(period=200)),
            dict(rule="adx", params=dict(period=14, threshold=30)),
            dict(rule="cmf", params=dict(period=60, threshold=0)),
        ],
    ),
    "combo10": dict(
        name="九成底仓加趋势", method="weighted",
        members=[
            dict(rule="hold", weight=90, params=dict(allocation=100)),
            dict(rule="ma200", weight=10, params=dict(period=200)),
        ],
    ),
}
COMBOS = ("combo1", "combo2", "combo3", "combo4", *CLASSICS)
DIRECTIONAL = frozenset(SCHEMA).difference(PERIODIC, {"hold"}) | {"month", "market", "mom"}
COMBINATION = {
    "ids": COMBOS,
    "classics": CLASSICS,
    "intraday_classics": INTRADAY_CLASSICS,
    "members": list(SCHEMA),
    "directional": [key for key in SCHEMA if key in DIRECTIONAL],
    "max_members": 6,
    "methods": {"all": "全部满足", "any": "任一满足", "vote": "投票表决", "weighted": "加权仓位"},
}
_NAME = re.compile(r"[一-鿿A-Za-z0-9][一-鿿A-Za-z0-9 _·()（）-]{0,15}")


DEFAULT_RULES = ["hold", "w75", "ma200", "vol"]


def select_rules(rules):
    if rules == ["all"]:
        return tuple(SCHEMA)
    if (
        not isinstance(rules, list)
        or not rules
        or len(rules) > len(SCHEMA) + len(COMBOS)
        or any(not isinstance(k, str) or (k not in SCHEMA and k not in COMBOS) for k in rules)
        or len(set(rules)) != len(rules)
    ):
        raise PeriodError("请至少选择一条有效策略，且不能重复。")
    return tuple(rules) if "hold" in rules else ("hold", *rules)


def components(params):
    """Give each component its own history window, even when rule IDs repeat across combos."""
    for key, p in params.items():
        if key in COMBOS:
            for member in p["members"]:
                yield key + "." + member["rule"], member["rule"], member["params"]
        else:
            yield key, key, p


def leaves(params):
    for _, key, p in components(params):
        yield key, p


def _validate(name, spec, value):
    try:
        return technical_params.validate(name, spec, value)
    except ValueError as exc:
        raise PeriodError(str(exc)) from None


def _resolve_one(name, overrides, default_interval):
    if not isinstance(overrides, dict):
        raise PeriodError(f"{name} 的策略参数格式无效。")
    if name in technical_params.SCHEMA:
        try:
            return technical_params.resolve(name, overrides)
        except ValueError as exc:
            raise PeriodError(str(exc)) from None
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


def _resolve_combo(p, interval):
    if not isinstance(p, dict):
        raise PeriodError("组合配置无效。")
    name, method, members = p.get("name"), p.get("method"), p.get("members")
    if not isinstance(name, str) or not _NAME.fullmatch(name) or name != name.strip():
        raise PeriodError("组合名称须为 1 至 16 个字符，以中文、字母或数字开头。")
    if not isinstance(method, str) or method not in COMBINATION["methods"]:
        raise PeriodError("请选择有效的组合方式。")
    limit = COMBINATION["max_members"]
    if not isinstance(members, list) or not 2 <= len(members) <= limit:
        raise PeriodError(f"每个组合需要 2 至 {limit} 个成员。")
    config = dict(name=name, method=method, members=[])
    if method == "vote":
        config["threshold"] = _validate(
            name, _field("通过票数", 2, 1, len(members)), p.get("threshold")
        )
    if p.keys() - config.keys():
        raise PeriodError(f"{name} 包含未知的组合配置。")
    seen = set()
    for member in members:
        if not isinstance(member, dict):
            raise PeriodError("组合成员格式无效。")
        key = member.get("rule")
        if not isinstance(key, str) or key not in SCHEMA or key in seen:
            raise PeriodError(f"{name} 的成员须是不同的单项策略，不能嵌套组合。")
        seen.add(key)
        if method != "weighted" and key not in DIRECTIONAL:
            raise PeriodError(f"{name} 中的仓位类策略只能用于加权仓位。")
        entry = dict(rule=key, params=_resolve_one(key, member.get("params", {}), interval))
        if method == "weighted":
            entry["weight"] = _validate(name, _field("成员权重", 1, 1, 100), member.get("weight"))
        if member.keys() - entry.keys():
            raise PeriodError(f"{name} 包含未知的成员配置。")
        config["members"].append(entry)
    return config


def resolve(body, names):
    """Return fresh, complete parameter mappings for the selected strategy IDs."""
    timeframe = body.get("timeframe", "1Day")
    if not isinstance(timeframe, str) or timeframe not in LABELS:
        raise PeriodError("K 线周期无效，请重新选择。")
    classics = INTRADAY_CLASSICS.get(timeframe, CLASSICS)
    default_interval = bar_rules.plan(body)
    overrides = body.get("strategy_params", {})
    if not isinstance(overrides, dict):
        raise PeriodError("策略参数格式无效，请按策略分别设置参数。")
    names = tuple(names)
    if any(
        not isinstance(name, str) or (name not in SCHEMA and name not in COMBOS) for name in names
    ):
        raise PeriodError("包含未支持的策略。")
    if overrides.keys() - set(names):
        raise PeriodError("参数中包含未知或未选中的策略。")
    resolved = {
        name: _resolve_combo(overrides.get(name, classics.get(name)), default_interval)
        if name in COMBOS
        else _resolve_one(name, overrides.get(name, {}), default_interval)
        for name in names
    }
    titles = [p["name"] for key, p in resolved.items() if key in COMBOS]
    if len(set(titles)) != len(titles):
        raise PeriodError("对比的组合请使用不同的名称。")
    if len({p["mode"] for key, p in leaves(resolved) if key == "market"}) > 1:
        raise PeriodError("同一任务中的基准趋势须统一使用按 K 线根数或按自然月末。")
    return resolved
