"""Offline Backtrader adapter. Invoked only by studio.sandbox inside bubblewrap."""

import ast
import contextlib
import ctypes
import json
import logging
import resource
import sys
import traceback
import types


class DiscardLog:
    def write(self, s):
        return len(s)

    def flush(self):
        pass


class Invalid(ValueError):
    pass


def confine():
    if __file__ != "/worker.py" or not sys.flags.isolated or not sys.flags.no_site:
        raise RuntimeError("Only run inside studio.sandbox")
    for kind, limit in (
        (resource.RLIMIT_CPU, 23),
        (resource.RLIMIT_AS, 1250 * 1024**2),
        (resource.RLIMIT_FSIZE, 4 * 1024**2),
        (resource.RLIMIT_NOFILE, 48),
        (resource.RLIMIT_CORE, 0),
    ):
        resource.setrlimit(kind, (limit, limit))
    # Positive syscall allowlist. Install before processing even the syntax tree.
    # No sockets, process creation, exec, namespace operations or signal delivery.
    lib = ctypes.CDLL("libseccomp.so.2")
    void = ctypes.c_void_p
    lib.seccomp_init.restype = void
    ctx = lib.seccomp_init(0x00050001)  # SCMP_ACT_ERRNO(EPERM)
    if not ctx:
        raise RuntimeError("seccomp unavailable")
    calls = """read write close readv writev lseek pread64 getdents64 openat
    fstat fstatfs stat lstat newfstatat statx readlink readlinkat access faccessat
    getcwd fcntl ioctl dup dup2 dup3 getpid getppid gettid getuid getgid geteuid getegid
    brk mmap mprotect mremap munmap madvise futex clock_gettime gettimeofday time
    getrandom getrusage uname sched_getaffinity sysinfo rt_sigaction rt_sigprocmask
    rt_sigreturn sigaltstack exit exit_group"""
    for name in calls.split():
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        if nr >= 0 and lib.seccomp_rule_add(void(ctx), 0x7FFF0000, nr, 0):
            raise RuntimeError("seccomp setup failed")
    if lib.seccomp_load(void(ctx)):
        raise RuntimeError("seccomp load failed")
    lib.seccomp_release(void(ctx))
    sys.path.insert(0, "/deps")


ALLOWED = {
    "backtrader",
    "numpy",
    "pandas",
    "talib",
    "math",
    "datetime",
    "collections",
    "statistics",
    "functools",
    "operator",
    "itertools",
    "typing",
    "logging",
    "random",
    "decimal",
    "enum",
    "stocklab.btkit",
    "stocklab.series",
    "stocklab.custom",
    "__future__",
}
PRELUDE = """import backtrader as bt
import backtrader.indicators as btind
from backtrader import Strategy, Indicator
from backtrader.indicators import EMA, SMA, RSI, MACD, ATR
import numpy as np
import pandas as pd
import talib
import math, datetime, logging
logger = logging.getLogger(__name__)
"""


def literal(node):
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "dict"
        and not node.args
    ):
        return {k.arg: ast.literal_eval(k.value) for k in node.keywords}
    return ast.literal_eval(node)


def fields(cls):
    for node in cls.body:
        if not isinstance(node, ast.Assign) or not any(
            isinstance(t, ast.Name) and t.id == "params" for t in node.targets
        ):
            continue
        v = node.value
        pairs = []
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "dict":
            pairs = [(k.arg, k.value) for k in v.keywords]
        elif isinstance(v, ast.Dict):
            pairs = [(k.value, n) for k, n in zip(v.keys, v.values) if isinstance(k, ast.Constant)]
        elif isinstance(v, (ast.Tuple, ast.List)):
            pairs = [
                (a.elts[0].value, a.elts[1])
                for a in v.elts
                if isinstance(a, (ast.Tuple, ast.List))
                and len(a.elts) == 2
                and isinstance(a.elts[0], ast.Constant)
            ]
        for name, value in pairs:
            if not isinstance(name, str) or name.startswith("_") or not name.isidentifier():
                continue
            try:
                default = literal(value)
            except (TypeError, ValueError):
                continue
            if (
                type(default) in (str, int, float, bool)
                or (
                    type(default) in (list, tuple)
                    and len(default) <= 32
                    and all(type(x) in (int, float, str, bool) for x in default)
                )
            ) and len(str(default)) <= 256:
                yield name, default


def parse(source, filename="strategy.py"):
    try:
        tree = ast.parse(source, filename)
    except SyntaxError as e:
        raise Invalid(f"{filename} 第 {e.lineno} 行 · {e.msg}") from None
    if sum(1 for _ in ast.walk(tree)) > 30000:
        raise Invalid("文件过于复杂，请缩减策略代码。")
    nodes = []
    names = {}
    strategies = {}
    indicators = []
    custom = []
    skipped = []
    strategy_bases = {"Strategy", "SignalStrategy"}
    indicator_bases = {"Indicator"}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                # A single 'import' can mix calculation and launcher dependencies.
                keep = []
                for module in node.names:
                    if module.name in ALLOWED or module.name.startswith("backtrader."):
                        keep.append(module)
                    else:
                        skipped.append(module.name)
                node.names = keep
                if not keep:
                    continue
            elif node.level or not node.module:
                skipped.append("相对导入")
                continue
            elif node.module == "backtrader" or node.module.startswith("backtrader."):
                for item in node.names:
                    if item.name in ("Strategy", "SignalStrategy"):
                        strategy_bases.add(item.asname or item.name)
                    if item.name == "Indicator":
                        indicator_bases.add(item.asname or item.name)
            elif node.module not in ALLOWED:
                skipped.append(node.module)
                continue
            elif node.module == "stocklab.custom":
                for item in node.names:
                    if item.name == "*":
                        raise Invalid("请逐一写明要导入的自定义指标名称。")
                    custom.append(item.name)
            nodes.append(node)
        elif isinstance(node, ast.ClassDef):
            bases = [
                b.attr if isinstance(b, ast.Attribute) else b.id
                for b in node.bases
                if isinstance(b, (ast.Name, ast.Attribute))
            ]
            parents = [p for p in bases if p in strategies]
            if parents or strategy_bases.intersection(bases):
                params = {}
                for p in parents:
                    params.update(strategies[p])
                params.update(fields(node))
                strategies[node.name] = params
            elif indicator_bases.intersection(bases) or any(b in indicators for b in bases):
                indicators.append(node.name)
            nodes.append(node)
        elif isinstance(node, ast.FunctionDef):
            if node.name not in ("main", "runstrat", "run_backtest", "parse_args"):
                nodes.append(node)
                if not node.name.startswith("_"):
                    names[node.name] = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            try:
                literal(node.value)
            except (ValueError, TypeError):
                continue
            nodes.append(node)
    if len(strategies) > 32 or any(len(v) > 64 for v in strategies.values()):
        raise Invalid("单个文件最多识别 32 个策略和每个策略 64 个参数。")
    info = {
        "classes": [{"name": k, "params": v} for k, v in strategies.items()],
        "indicators": indicators,
        "functions": list(names),
        "custom": list(dict.fromkeys(custom)),
        "skipped": list(dict.fromkeys(skipped)),
    }
    return info, ast.Module(nodes, type_ignores=[])


def load_module(name, tree, filename):
    module = types.ModuleType(name)
    sys.modules[name] = module
    # Both the prelude and compiled user definitions execute only after isolation.
    exec(PRELUDE, vars(module))  # noqa: S102 - fixed prelude in isolated worker
    exec(compile(tree, filename, "exec"), vars(module))  # noqa: S102 - worker only
    return module


def parameters(overrides, defaults):
    if not isinstance(overrides, dict) or not overrides.keys() <= defaults.keys():
        raise Invalid("策略参数已变更，请重新识别。")
    for name, value in overrides.items():
        original = defaults[name]
        if isinstance(original, (list, tuple)):
            valid = (
                isinstance(value, list)
                and len(value) <= 32
                and all(type(x) in (int, float, str, bool) for x in value)
            )
            if valid and isinstance(original, tuple):
                overrides[name] = tuple(value)
        else:
            valid = type(value) == type(original) or type(original) is float and type(value) is int
        if not valid:
            raise Invalid(f"参数 {name} 类型不符。")
    return overrides


def run(job, info, tree):
    import backtrader as bt
    import pandas as pd

    entry = job["entry"]
    if not entry and len(info["classes"]) == 1:
        entry = info["classes"][0]["name"]
    choices = {c["name"]: c["params"] for c in info["classes"]}
    if entry not in choices:
        raise Invalid("请选择继承 bt.Strategy 的策略类。")
    settings = parameters(job["params"], choices[entry])
    bundle = types.ModuleType("stocklab.custom")
    sys.modules[bundle.__name__] = bundle
    for name in info["custom"]:
        source = job["modules"].get(name)
        if not source:
            raise Invalid(f"指标库缺少 {name}。请先保存该指标，或将定义放在策略上方。")
        filename = name + ".py"
        spec, defs = parse(source, filename)
        if spec["custom"] or name not in spec["indicators"] + spec["functions"]:
            raise Invalid(f"请检查指标 {name} 的定义，指标之间的依赖请放在同一文件。")
        lib = load_module("custom_" + name, defs, filename)
        setattr(bundle, name, getattr(lib, name))
    mod = load_module("strategy", tree, "strategy.py")
    strategy = getattr(mod, entry)
    if not isinstance(strategy, type) or not issubclass(strategy, bt.Strategy):
        raise Invalid("所选类需要继承 Backtrader 的 Strategy。")

    class Orders(bt.Analyzer):
        def start(self):
            self.fills = []
            self.equity = []
            self.rejected = self.cancelled = self.short = 0

        def next(self):
            self.equity.append(round(self.strategy.broker.getvalue(), 6))
            self.short += int(self.strategy.position.size < 0)

        def notify_order(self, order):
            # Each notification owns only its pending execution bits. A reversal
            # can close the short (Partial) before Margin rejects the long leg.
            # The cumulative totals on the latter would count the cover twice.
            for v in order.executed.iterpending():
                self.fills.append(
                    [
                        by_date[bt.num2date(v.dt).date().isoformat()],
                        v.size,
                        round(v.price, 8),
                        round(v.comm, 8),
                        order.getordername(),
                    ]
                )
                if len(self.fills) > 20000:
                    raise Invalid("成交超过 20,000 笔，请缩短区间。")
            if order.status in (order.Rejected, order.Margin):
                self.rejected += 1
            elif order.status in (order.Expired, order.Canceled):
                self.cancelled += 1

    by_date = {row[0]: i for i, row in enumerate(job["rows"])}
    df = pd.DataFrame(job["rows"], columns=["date", "open", "high", "low", "close", "volume"])
    df.index = pd.to_datetime(df.pop("date"))
    data = bt.feeds.PandasData(dataname=df)
    # Recognize the historical switch used by alpaca-backtrader-api examples.
    if hasattr(mod, "IS_BACKTEST"):
        mod.IS_BACKTEST = True
        mod.IS_LIVE = False
        mod.data0 = data
        mod.symbol = job["symbol"]

    class OpeningPriorityBroker(bt.brokers.BackBroker):
        def check_submitted(self):
            super().check_submitted()
            # BackBroker matches an entire OHLC bar per order. For adjacent,
            # active protective pairs the opening print precedes either wick.
            for i, (stop, target) in enumerate(
                zip(self.pending, list(self.pending)[1:], strict=False)
            ):
                if not (
                    stop.exectype == bt.Order.Stop
                    and target.exectype == bt.Order.Limit
                    and stop.data is target.data
                    and stop.size == target.size
                    and stop.parent is target.parent is None
                    and stop.valid is target.valid is None
                    and stop.active()
                    and target.active()
                    and self._ocos[stop.ref] == self._ocos[target.ref]
                    and len(self._ocol[self._ocos[stop.ref]]) == 2
                    and self.getposition(stop.data).size == -stop.size
                ):
                    continue
                opening = stop.data.open[0]
                loss, profit = stop.created.price, target.created.price
                if (stop.issell() and loss < profit <= opening) or (
                    stop.isbuy() and loss > profit >= opening
                ):
                    self.pending[i], self.pending[i + 1] = target, stop

    engine = bt.Cerebro(stdstats=False, preload=False, runonce=False)
    engine.adddata(data, name=job["symbol"])
    # Only the trusted local stress runner supplies this field; HTTP requests never forward it.
    if job.get("market_slip_bp"):
        class StressBroker(OpeningPriorityBroker):
            def submit(self, order, check=True):
                if order.exectype != bt.Order.Market:
                    raise Invalid("滑点诊断只支持开盘市价单。")
                return super().submit(order, check=check)

        engine.setbroker(StressBroker())
        engine.broker.set_slippage_perc(job["market_slip_bp"]/10000, slip_open=True, slip_match=True)
    else:
        engine.setbroker(OpeningPriorityBroker())
    engine.broker.setcash(job["cash"])
    engine.broker.setcommission(commission=job["fee"])
    engine.addsizer(bt.sizers.FixedSize, stake=job["stake"])
    engine.addstrategy(strategy, **settings)
    engine.addanalyzer(Orders, _name="studio_audit")
    (st,) = engine.run()
    log = st.analyzers.studio_audit
    return {
        "equity": log.equity,
        "fills": log.fills,
        "rejected": log.rejected,
        "cancelled": log.cancelled,
        "shortBars": log.short,
    }


def main():
    confine()
    job = json.load(sys.stdin)
    logging.disable(logging.CRITICAL)
    try:
        info, tree = parse(job["code"])
        if job["action"] == "inspect":
            return info
        with contextlib.redirect_stdout(DiscardLog()), contextlib.redirect_stderr(DiscardLog()):
            return run(job, info, tree)
    except Invalid as exc:
        return {"error": str(exc)}
    except Exception as exc:  # noqa: BLE001 - report strategy errors with line numbers
        loc = ""
        for frame in traceback.extract_tb(exc.__traceback__):
            if "/" not in frame.filename and frame.filename.endswith(".py"):
                loc = f"{frame.filename} 第 {frame.lineno} 行 · "
        tip = "请检查指标周期和参数。"
        if isinstance(exc, IndexError):
            tip = "初始化时不可读取尚未到达的 K 线，请将价格读取移至 next()，并检查历史长度。"
        elif isinstance(exc, (ImportError, NameError)):
            tip = "请补齐所需指标或常量，并使用支持的依赖。"
        return {"error": f"{loc}{type(exc).__name__}: {str(exc)[:220]}。{tip}"}


if __name__ == "__main__":
    print(json.dumps(main(), allow_nan=False))
