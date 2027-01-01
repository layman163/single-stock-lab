"""Single-stock strategy editor. Only the isolated worker may load strategy code."""

import csv
import json
import math
import subprocess
import sys
import sysconfig
import tempfile
from datetime import date
from pathlib import Path

import marketdata

from stocklab.demo import generate
from stocklab.market import iso, read_market

HERE = Path(__file__).resolve().parent
BWRAP = Path("/usr/bin/bwrap")
LIBS = Path(sysconfig.get_path("purelib"))
PACKAGES = (
    "backtrader",
    "numpy",
    "numpy.libs",
    "pandas",
    "pandas.libs",
    "talib",
    "ta_lib.libs",
    "dateutil",
    "six.py",
    "tzdata",
    "pytz",
)
# Individual files, never the repository, credential helpers or HTTP clients.
SIGNAL_FILES = (
    "btkit",
    "technical",
    "technical_params",
    "extra_signals",
    "market",
    "rules",
    "indicators",
    "series",
)
MAX_OUTPUT = 4 * 1024 * 1024


class StudioError(ValueError):
    pass


class WorkerUnavailable(StudioError):
    """Transient isolation failure. Leave a V2 task pending."""


_remote = None

def configure_remote(broker):
    global _remote
    _remote = broker


def local_available():
    return (
        sys.platform == "linux"
        and BWRAP.is_file()
        and all((LIBS / name).is_dir() for name in ("backtrader", "pandas", "numpy", "talib"))
    )


def available():
    return _remote.available() if _remote is not None else local_available()


def sandbox(payload):
    if not available():
        raise StudioError("Studio unavailable: isolated Linux/Bubblewrap worker is not ready.")
    if _remote is not None:
        from remote_studio import BrokerError
        try:
            return _remote.submit(payload)
        except BrokerError as exc:
            raise StudioError(str(exc)) from None
    return local_sandbox(payload)


def local_sandbox(payload):
    if not local_available():
        raise StudioError("策略编辑器需要 Linux、Bubblewrap 和 studio 依赖。未启动任何策略。")
    # Mount only the interpreter, runtime libraries, explicitly supported packages
    # and the shared calculation modules. No repository, home, token, sockets or /proc.
    cmd = [
        str(BWRAP),
        "--unshare-user",
        "--unshare-all",
        "--disable-userns",
        "--new-session",
        "--die-with-parent",
        "--clearenv",
        "--cap-drop",
        "ALL",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--setenv",
        "OPENBLAS_NUM_THREADS",
        "1",
        "--setenv",
        "OMP_NUM_THREADS",
        "1",
        "--setenv",
        "MKL_NUM_THREADS",
        "1",
        "--setenv",
        "NUMEXPR_NUM_THREADS",
        "1",
        "--ro-bind",
        "/usr/lib",
        "/usr/lib",
        "--symlink",
        "usr/lib",
        "/lib",
        "--ro-bind",
        "/usr/lib64",
        "/usr/lib64",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--ro-bind",
        str(Path(sys.executable).resolve()),
        "/py/bin/python3",
        "--ro-bind",
        str(Path(sys.base_prefix) / "lib"),
        "/py/lib",
        "--ro-bind",
        str(HERE / "studio_worker.py"),
        "/worker.py",
    ]
    for module in SIGNAL_FILES:
        source = HERE.parents[1] / "stocklab" / (module + ".py")
        cmd.extend(["--ro-bind", str(source), "/deps/stocklab/" + source.name])
    for name in PACKAGES:
        if (LIBS / name).exists():
            cmd.extend(["--ro-bind", str(LIBS / name), "/deps/" + name])
    cmd.extend(["--remount-ro", "/", "/py/bin/python3", "-I", "-B", "-S", "/worker.py"])
    is_run = payload["action"] == "run"
    # The worker's file size limit bounds stdout even for native writes.
    try:
        with tempfile.TemporaryFile() as output:
            proc = subprocess.run(
                cmd,
                input=json.dumps(payload, allow_nan=False).encode(),
                env={},
                cwd="/",
                stdout=output,
                stderr=subprocess.DEVNULL,
                timeout=32 if is_run else 6,
                check=False,
            )
            output.seek(0)
            raw = output.read(MAX_OUTPUT + 1)
    except subprocess.TimeoutExpired:
        raise StudioError("运行超时。请检查循环、缩短区间或减少指标计算。") from None
    except OSError:
        raise StudioError("无法创建隔离环境，已停止运行。") from None
    if proc.returncode or not raw:
        raise StudioError("隔离进程未正常结束，请检查运行环境、时间和内存限制。")
    if len(raw) > MAX_OUTPUT:
        raise StudioError("策略输出过多，请缩短回测区间。")
    try:
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TypeError
        json.dumps(result, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise StudioError("策略输出格式错误，请检查代码。") from None
    if "error" in result:
        raise StudioError(str(result["error"])[:600])
    return result


def number(value, low, high, name):
    if type(value) not in (float, int) or not low <= value <= high:
        raise StudioError(f"{name}须在 {low} 到 {high} 之间。")
    return value


def history(request):
    origin = request.get("source", "ticker")
    years = request.get("years", 3)
    if type(years) is not int or years not in (0, 1, 3, 5):
        raise StudioError("请选择有效的年数。")
    start, end = request.get("start"), request.get("end")
    if (start or end) and (
        not isinstance(start, str) or not isinstance(end, str) or iso(start) >= iso(end)
    ):
        raise StudioError("请选择有效的起止日期。")
    extra = {"currency": "USD", "provider": "合成示例", "notes": []}
    fractional_splits = {}
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "sample" / "DEMO.csv"
        if origin == "demo":
            generate(file.parent)
        else:
            if origin == "ticker":
                opts = {"start": start, "end": end} if start else {"years": years}
                args, quote, _ = marketdata.load({"ticker": request.get("ticker"), **opts})
                raw = args["prices"]
                fractional_splits = args.get("_factors", {})
                start, end = args["start"], args["end"]
                extra = {key: quote[key] for key in ("currency", "provider", "notes")}
                extra["cached"] = quote.get("cached", False)
            elif origin == "csv":
                raw = request.get("prices")
                extra.update(currency="", provider="自选 CSV")
            else:
                raise StudioError("请选择行情来源。")
            if not isinstance(raw, str) or not raw.strip() or len(raw.encode()) > 5 * 1024**2:
                raise StudioError("请提供有效的行情 CSV，文件上限为 5 MiB。")
            file.parent.mkdir()
            file.write_text(raw, encoding="utf8")
        try:
            symbol, bars = read_market(file)
        except (csv.Error, ValueError, ArithmeticError):
            raise StudioError("行情错误，请使用单股 CSV 模板并检查日期和价格。") from None
    if origin != "ticker" and not start and years:
        end = bars[-1].day
        day = date.fromisoformat(end)
        try:
            start = day.replace(year=day.year - years).isoformat()
        except ValueError:
            start = day.replace(year=day.year - years, day=28).isoformat()
    if start:
        bars = [bar for bar in bars if start <= bar.day <= end]
    if not 2 <= len(bars) <= 10000:
        raise StudioError("回测区间须含 2 至 10,000 根日线。")
    # Normalize share units to the last bar of this interval, never the future.
    rows = []
    factor = 1
    for bar in reversed(bars):
        rows.append(
            [
                bar.day,
                bar.op / factor,
                bar.high / factor,
                bar.low / factor,
                bar.close / factor,
                bar.volume * factor * float(fractional_splits.get(bar.day, 1)),
            ]
        )
        factor *= bar.split
    if factor != 1:
        extra["notes"].append("已按区间内拆股折算历史价格与成交量。")
    if any(b.dividend for b in bars):
        extra["notes"] = [n for n in extra["notes"] if "到账" not in n]
        extra["notes"].append("区间内有现金分红，策略与对照均仅计算价格收益。")
    return symbol, rows[::-1], extra


def handle(req, *, execute=None):
    execute = sandbox if execute is None else execute
    action = req.get("action")
    code = req.get("code")
    if action not in ("inspect", "run"):
        raise StudioError("不支持的编辑器操作。")
    if not isinstance(code, str) or not code.strip() or len(code.encode()) > 128 * 1024:
        raise StudioError("请粘贴 Python 策略，代码上限为 128 KiB。")
    payload = {"action": action, "code": code}
    if action == "inspect":
        result = execute(payload)
        if not isinstance(result.get("classes"), list):
            raise StudioError("无法读取策略结构。")
        return result
    params = req.get("params", {})
    modules = req.get("modules", {})
    entry = req.get("entry", "")
    if (
        not isinstance(params, dict)
        or len(params) > 64
        or not isinstance(modules, dict)
        or len(modules) > 32
        or not isinstance(entry, str)
        or len(entry) > 128
        or not all(isinstance(v, str) for v in modules.values())
        or len(json.dumps([params, modules], ensure_ascii=False).encode()) > 256 * 1024
    ):
        raise StudioError("参数或指标库超出限制。")
    cash = number(req.get("cash", 100000), 1, 1_000_000_000, "初始资金")
    fee = number(req.get("fee", 0.05), 0, 10, "单边费率") / 100
    stake = number(req.get("stake", 1), 1, 1_000_000_000, "默认股数")
    if type(stake) is not int:
        raise StudioError("默认股数须为整数。")
    symbol, rows, extra = history(req)
    result = execute(
        dict(
            payload,
            entry=entry,
            params=params,
            modules=modules,
            cash=cash,
            fee=fee,
            stake=stake,
            symbol=symbol,
            rows=rows,
        )
    )
    # Only return bounded data to the browser. Never trust a worker-supplied
    # filename, identifier, URL or fragment of markup.
    values = result.get("equity")
    fills = result.get("fills")

    def finite(n):
        return type(n) in (int, float) and -1e24 < n < 1e24

    if (
        not isinstance(values, list)
        or len(values) != len(rows)
        or not all(map(finite, values))
        or not isinstance(fills, list)
        or len(fills) > 20000
        or not all(
            isinstance(f, list)
            and len(f) == 5
            and type(f[0]) is int
            and 0 <= f[0] < len(rows)
            and all(map(finite, f[1:4]))
            and isinstance(f[4], str)
            and len(f[4]) <= 32
            for f in fills
        )
        or not all(
            type(result.get(k)) is int and 0 <= result[k] <= 1000000
            for k in ("rejected", "cancelled", "shortBars")
        )
    ):
        raise StudioError("回测结果不完整或超出范围。")
    price = rows[1][1]
    units = math.floor(cash / (price * (1 + fee)))
    balance = cash - price * units * (1 + fee)
    base = [cash] + [balance + units * r[4] for r in rows[1:]]
    return dict(
        extra,
        symbol=symbol,
        rows=rows,
        equity=values,
        baseline=base,
        fills=fills,
        rejected=result["rejected"],
        cancelled=result["cancelled"],
        shortBars=result["shortBars"],
        engine="Backtrader 1.9.78.123",
    )
