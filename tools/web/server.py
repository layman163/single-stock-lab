"""Loopback-only adapter for the installed Single Stock Lab CLI."""

import argparse
import csv
import io
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
from pathlib import Path
from threading import BoundedSemaphore

from stocklab import __version__
from stocklab.demo import generate
from stocklab.indicators import INDICATORS, talib_modules
from stocklab.market import FIELDS, iso, read_market
from stocklab.research import SCENARIOS

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketdata
import market_view
import alpaca_local
import keystore
import intraday
import combinations
import minute_store
import strategy_params
import monitor_service
import technical
import studio
import evaluation
import oss_catalog
import strategy_hub

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
STATIC = HERE / "static"
RUNS = PROJECT / "runs" / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/studio": ("studio.html", "text/html"),
    "/strategies": ("hub.html", "text/html"),
    "/dependencies.js": ("dependencies.js","application/javascript"),
    "/hub.js": ("hub.js", "application/javascript"),
    "/hub.css": ("hub.css", "text/css"),
    "/evaluation": ("evaluation.html", "text/html"),
    "/evaluation.js": ("evaluation.js", "application/javascript"),
    "/evaluation.css": ("evaluation.css", "text/css"),
    "/studio.js": ("studio.js", "application/javascript"),
    "/studio.css": ("studio.css", "text/css"),
    "/opensource-strategies.json": ("opensource-strategies.json", "application/json"),
    "/representative-stocks.json": ("representative-stocks.json", "application/json"),
    "/representative-stocks.js": ("representative-stocks.js", "application/javascript"),
    "/representative-stocks.css": ("representative-stocks.css", "text/css"),
    **{
        "/editor/" + name: ("vendor/codemirror/" + name,
                            "text/css" if name.endswith(".css") else "application/javascript")
        for name in ("codemirror.css", "codemirror.js", "python.js", "show-hint.js", "show-hint.css")
    },
    "/index.html": ("index.html", "text/html"),
    "/watch.js": ("watch.js", "application/javascript"),
    "/watch.css": ("watch.css", "text/css"),
    "/app.js": ("app.js", "application/javascript"),
    "/parameters.js": ("parameters.js", "application/javascript"),
    "/combinations.js": ("combinations.js", "application/javascript"),
    "/combinations.css": ("combinations.css", "text/css"),
    "/chart.js": ("chart.js", "application/javascript"),
    "/signals.js": ("signals.js", "application/javascript"),
    "/features.js": ("features.js", "application/javascript"),
    "/features.css": ("features.css", "text/css"),
    "/echarts.min.js": ("vendor/echarts/echarts.min.js", "application/javascript"),
    "/simple-statistics.min.js": (
        "vendor/simple-statistics/simple-statistics.min.js",
        "application/javascript",
    ),
    "/style.css": ("style.css", "text/css"),
}
REPORTS = {"daily.csv": "text/csv", "fills.csv": "text/csv", "summary.json": "application/json"}
RUN_ID = r"[0-9]{8}-[0-9]{6}-[0-9a-f]{24}"
MAX_BODY = 16 * 1024 * 1024
MAX_FILE = 5 * 1024 * 1024
SLOTS = BoundedSemaphore(2)
OBSERVATION_SLOTS = BoundedSemaphore(3)


class Invalid(ValueError):
    """A user-facing validation message."""


def write_csv(path, content, label="行情"):
    if not isinstance(content, str) or not content.strip():
        raise Invalid(f"请提供 UTF-8 编码的{label} CSV 文件。")
    data = content.encode("utf-8")
    if len(data) > MAX_FILE:
        raise Invalid(f"{label}文件不能超过 5 MiB。")
    if len(data.splitlines()) > 30_001:
        raise Invalid(f"{label}文件最多可包含 30,000 行日线数据。")
    path.write_bytes(data)


def explain(message):
    """Translate known engine errors without echoing any submitted file content."""
    prefix = ""
    if match := re.match(r"CSV row ([0-9]+): (.*)", message):
        prefix = f"CSV 第 {match[1]} 行，"
        message = match[2]
    if message.startswith("CSV header must be"):
        return "CSV 表头或列顺序有误，请按以下顺序填写 " + ",".join(FIELDS)
    reasons = {
        "at least two sessions are required": "请提供至少两个交易日的行情。",
        "invalid symbol": "证券代码须以大写英文字母开头，最长 15 位，可含数字、点和短横线。",
        "missing field, extra field or mixed symbols": "列数有误或包含不同的股票代码。",
        "dates must be unique and increasing": "日期须按升序排列且不能重复。",
        "inconsistent OHLC": "开盘价与收盘价必须位于最低价和最高价之间，所有价格须大于零。",
        "non-finite price or dividend": "价格和股息必须是有效数字。",
        "invalid volume, split or dividend": "成交量和股息不能为负，拆股比例须为正整数。",
        "a dividend needs a valid payment date on or after the ex-date": "有股息时请填写不早于除息日的支付日，无股息时请留空。",
        "invalid total-return level": "含息价格异常，请核对拆股比例、股息和收盘价。",
        "choose a distinct benchmark": "请使用与回测股票不同的基准代码。",
        "benchmark missing a session": "基准行情缺少交易日，请核对两份 CSV 的日期范围。",
        "start and end must be two increasing session dates from the CSV": "起止日都须是行情中的交易日，且开始日须早于结束日。",
    }
    return prefix + reasons.get(message, "请检查 CSV 表头、数值和日期格式（YYYY-MM-DD）。")


def validate(body):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "data" / "DEMO.csv"
        if "prices" not in body:
            raise Invalid("请提供行情文件。")
        if body["prices"] is None:
            generate(path.parent)
        else:
            path.parent.mkdir()
            write_csv(path, body["prices"])
        try:
            symbol, bars = read_market(path)
        except (ValueError, csv.Error, ArithmeticError) as exc:
            raise Invalid(explain(str(exc))) from exc
    dates = [bar.day for bar in bars]
    return dict(symbol=symbol, start=dates[0], end=dates[-1], sessions=len(dates), dates=dates)


def settings(body):
    capital = body.get("capital", 10_000)
    if type(capital) is not int or not 1 <= capital <= 1_000_000_000:
        raise Invalid("初始本金须为 1 到 1,000,000,000 之间的整数。")
    scenario = body.get("scenario", "base")
    if not isinstance(scenario, str) or scenario not in (*SCENARIOS, "sip"):
        raise Invalid("请选择有效的交易情景。")
    if scenario == "sip":
        if body.get("timeframe", "1Day") == "1Day" or not isinstance(body.get("ticker"), str):
            raise Invalid("SIP 延迟情景只支持美股分时行情。")
        try:
            _, currency = marketdata.normalize(body["ticker"])
        except marketdata.QuoteError as exc:
            raise Invalid(str(exc)) from exc
        if currency != "USD":
            raise Invalid("SIP 延迟情景只支持美股分时行情。")
    try:
        rules = strategy_params.select_rules(body.get("rules", strategy_params.DEFAULT_RULES))
        params = strategy_params.resolve(body, rules)
    except minute_store.PeriodError as exc:
        raise Invalid(str(exc)) from None
    indicators = body.get("indicators", "builtin")
    if indicators not in INDICATORS:
        raise Invalid("请选择内置或 TA-Lib 指标。")
    if indicators == "talib":
        try:
            talib_modules()
        except (RuntimeError, ValueError) as exc:
            raise Invalid("TA-Lib 不可用，请安装 research 依赖并重启服务，或改用内置指标。") from exc
    return dict(capital=capital, scenario=scenario, strategy_params=params, indicators=indicators)


def write_inputs(body, folder, config):
    prices, benchmark = body.get("prices"), body.get("benchmark")
    config["demo"] = prices is None
    if prices is None:
        if benchmark is not None:
            raise Invalid("自定义基准须与自定义行情同时使用。")
    else:
        write_csv(folder / "prices.csv", prices)
        if benchmark is not None:
            write_csv(folder / "benchmark.csv", benchmark, "基准")
        elif marketdata.daily_benchmark(body):
            raise Invalid("基准趋势策略需要单独的基准 CSV，请添加基准或取消该策略。")
    for name in ("start", "end"):
        value = body.get(name)
        if value is not None and value != "":
            try:
                config[name] = iso(value)
            except (ValueError, TypeError):
                raise Invalid("日期格式应为 YYYY-MM-DD。") from None


def read_result(folder, run_id):
    meta = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    curves = {rule: [] for rule in meta["results"]}
    dates, fills = [], []
    with (folder / "daily.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            curve = curves[row["rule"]]
            if len(curve) == len(dates):
                dates.append(row["day"])
            curve.append(int(row["equity"]) / 100)
    with (folder / "fills.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            fills.append(
                dict(
                    rule=row["rule"],
                    day=row["day"],
                    signal=row["signal"],
                    units=int(row["units"]),
                    price=float(row["price"]),
                    fee=int(row["fee"]) / 100,
                    net=int(row["net"]) / 100,
                    leg=row["leg"],
                )
            )
    combinations.annotate_fills(folder, fills)
    if meta["scenario"] == "sip":
        with (folder / "execution.csv").open(encoding="utf-8-sig", newline="") as stream:
            arrivals = {row["bar_start"]: row["sip_available"] for row in csv.DictReader(stream)}
        for fill in fills:
            fill["available"] = arrivals[fill["signal"]]
    fills.sort(key=lambda row: row["day"])
    return dict(meta=meta, dates=dates, curves=curves, id=run_id, fills=fills)


def run(body, *, library=None):
    config = settings(body)
    if body.get("offline") and (
        library is None or not body.get("ticker") or body.get("timeframe", "1Day") != "1Day"
        or marketdata.daily_benchmark(dict(body, strategy_params=config["strategy_params"]))
    ):
        raise Invalid("本地快照仅支持单只股票日线，请取消需要基准的策略。")
    # Validate before fetching quotes. Publish a complete report atomically.
    quote = None
    timeframe = body.get("timeframe", "1Day")
    minute_mode = timeframe != "1Day"
    body = dict(body, strategy_params=config["strategy_params"])
    if minute_mode and "ticker" not in body:
        raise Invalid("示例和 CSV 为日线，请切换到股票代码使用盘中周期。")
    if "ticker" in body:
        if body.get("prices") is not None or body.get("benchmark") is not None:
            raise Invalid("不能同时提交股票代码与 CSV。")
        try:
            if body.get("offline"):
                from feature_lab.jobs import offline
                body, quote, sessions = offline(library.store, body)
                quote["offline"] = True
            else:
                body, quote, sessions = marketdata.load(body)
        except marketdata.QuoteError as exc:
            raise Invalid(str(exc)) from exc
    RUNS.mkdir(mode=0o700, parents=True, exist_ok=True)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(12)
    with tempfile.TemporaryDirectory() as inputs, tempfile.TemporaryDirectory(dir=RUNS) as staging:
        output = Path(staging) / "result"
        write_inputs(body, Path(inputs), config)
        if minute_mode:
            chart = {}
            try:
                raw_meta = intraday.run(body, quote, sessions, Path(inputs), output, chart=chart)
            except minute_store.PeriodError as exc:
                raise Invalid(str(exc)) from None
            except (ValueError, ArithmeticError, RuntimeError) as exc:
                raise Invalid("分钟行情或交易记录未通过回测校验，请核对数据和区间。") from exc
            (output / "summary.json").write_text(
                json.dumps(raw_meta, allow_nan=False), encoding="utf8"
            )
        else:
            proc = subprocess.run(
                [sys.executable, "-I", str(HERE / "daily_runner.py"), inputs, str(output)],
                input=json.dumps(config, allow_nan=False),
                env={k: v for k, v in os.environ.items() if k not in alpaca_local.ENV_KEYS},
                cwd=PROJECT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=30,
            )
            if proc.returncode:
                detail = proc.stderr.partition("stocklab: error: ")[2].strip()
                raise Invalid(explain(detail))
            chart = json.loads((Path(inputs) / "chart.json").read_text(encoding="utf-8"))
        result = read_result(output, run_id)
        result["chart"] = chart
        result["meta"].update(timeframe=timeframe, bar_count=len(result["dates"]))
        result["meta"].setdefault("session_count", len(result["dates"]))
        if quote is not None:
            # With FX fixed at 1 the engine is a cents ledger. Exports must
            # identify the trading currency, including non-US monetary fields.
            meta = result["meta"]
            meta.update(quote=quote, currency=quote["currency"])
            # Signals are formed at close and can trade no earlier than the next
            # session. Count pre-start sessions too, as in Study.compare().
            available = sessions.index(meta["end"]) + 1
            if not minute_mode:
                waiting = []
                for key, p in meta["strategy_params"].items():
                    if meta["results"][key]["orders"]:
                        continue
                    if key in intraday.PERIOD_NAMES and available <= technical.needed(key, p):
                        waiting.append(intraday.title(key, p, False))
                    if key in ("vol", "trendvol") and available <= p["vol_window"] + 1:
                        waiting.append("目标波动率" if key == "vol" else "趋势控波")
                if waiting:
                    quote["notes"].append("、".join(waiting) + "因历史数据不足未成交")
            if meta["currency"] != "USD":
                for obj in [meta, *meta["results"].values()]:
                    for key in list(obj):
                        if key.endswith("_usd"):
                            obj[key[:-3] + meta["currency"].lower()] = obj.pop(key)
            result["sessions"] = sessions
        market_view.attach(output, result, body)
        (output / "summary.json").write_text(
            json.dumps(result["meta"], ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        output.rename(RUNS / run_id)
        return result


def observations(body):
    """Bind the optional public lookup to the already completed ticker run."""
    import public_data

    run_id, dataset = body.get("id"), body.get("dataset")
    if (
        not isinstance(run_id, str) or not re.fullmatch(RUN_ID, run_id)
        or not isinstance(dataset, str) or set(body) != {"id", "dataset"}
    ):
        raise Invalid("请从已完成的回测中选择市场数据。")
    folder = RUNS / run_id
    path = folder / "summary.json"
    if folder.is_symlink() or path.is_symlink() or not path.is_file():
        raise Invalid("未找到本次回测，请重新运行。")
    meta = json.loads(path.read_text(encoding="utf-8"))
    q = meta.get("quote")
    if (
        not q or meta.get("demo") or q["symbol"] != meta["symbol"]
        or dataset not in market_view.sources(q)
        or marketdata.normalize(q["symbol"]) != (q["symbol"], q["currency"])
    ):
        raise Invalid("此回测没有对应的在线数据。")
    try:
        return public_data.load(
            folder, dataset, q, iso(meta["start"]), iso(meta["end"])
        )
    except public_data.Unavailable as exc:
        raise Invalid(str(exc)) from None


class Handler(BaseHTTPRequestHandler):
    server_version = "StockLab"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def log_message(self, fmt, *args):
        # Browser requests include private run IDs. Keep them out of logs.
        pass

    def send_bytes(self, data, content_type, status=200, name=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; form-action 'none'; img-src 'self' data: blob:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        if name:
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def respond(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        self.send_bytes(data.encode("utf-8"), "application/json; charset=utf-8", status)

    def local(self):
        port = self.server.server_port
        hosts = [f"127.0.0.1:{port}", f"localhost:{port}"]
        host = self.headers.get("Host")
        origin = self.headers.get_all("Origin", [])
        # Links in a chat or a bookmark may open the public landing page directly.
        # Browser API requests and result downloads must stay local.
        if len(self.headers.get_all("Host", [])) != 1 or host not in hosts:
            return False
        if self.command in ("GET", "HEAD") and self.path.partition("?")[0] in ("/", "/index.html", "/studio", "/evaluation", "/strategies"):
            return True
        return (not origin or origin == [f"http://{host}"]) and self.headers.get(
            "Sec-Fetch-Site"
        ) != "cross-site"

    def download(self, run_id, name):
        folder = RUNS / run_id
        if folder.is_symlink() or not folder.is_dir():
            raise FileNotFoundError
        files = {key: folder / key for key in REPORTS}
        for extra in ("bars.csv", "benchmark.csv", "cycles.csv", "decisions.csv", "execution.csv", *sorted(market_view.FILES)):
            if (folder / extra).is_file():
                files[extra] = folder / extra
        if any(path.is_symlink() or not path.is_file() for path in files.values()):
            raise FileNotFoundError
        if name == "report.zip":
            with io.BytesIO() as buffer:
                with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                    for key, path in files.items():
                        archive.write(path, key)
                self.send_bytes(buffer.getvalue(), "application/zip", name=f"stocklab-{run_id}.zip")
        elif name in files:
            self.send_bytes(
                files[name].read_bytes(),
                REPORTS.get(name, "text/csv") + "; charset=utf-8",
                name=name,
            )
        else:
            raise FileNotFoundError

    def do_GET(self):
        if not self.local():
            return self.respond({"error": "仅允许本机同源访问。"}, 403)
        path = self.path.partition("?")[0]
        try:
            if path == "/opensource-strategies.json":
                try:
                    return self.respond(oss_catalog.load(STATIC))
                except (ValueError, TypeError, KeyError):
                    return self.respond({"error": "Invalid strategy catalog"}, 500)
            if path in ASSETS:
                filename, mime = ASSETS[path]
                return self.send_bytes((STATIC / filename).read_bytes(), mime + "; charset=utf-8")
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if path == "/api/health":
                return self.respond(
                    dict(
                        app="single-stock-lab",
                        version=__version__,
                        tickers=True,
                        historical_feed=alpaca_local.verified_feed() if not hasattr(self.server, "pairing") else None,
                        studio_signals=intraday.PERIOD_NAMES,
                        studio=studio.available() and not hasattr(self.server, "pairing"),
                        evaluation=not hasattr(self.server, "pairing"),
                        features=getattr(self.server, "features", None) is not None,
                        monitoring=getattr(self.server, "monitor", None) is not None,
                        mac_keychain=sys.platform == "darwin",
                        talib=find_spec("talib") is not None and find_spec("numpy") is not None,
                        strategy_schema=strategy_params.SCHEMA,
                        combination=strategy_params.COMBINATION,
                        parameter_order=strategy_params.PARAMETER_ORDER,
                        periodic_rules=sorted(strategy_params.PERIODIC),
                    )
                )
            if path == "/api/monitor":
                if getattr(self.server, "monitor", None) is None:
                    return self.respond({"error": "本次仅运行回测工作台。"}, 404)
                if self.headers.get("X-StockLab-Monitor") != "1":
                    return self.respond({"error": "请从本机工作台访问监控。"}, 403)
                return self.respond(self.server.monitor.snapshot())
            if path == "/api/alpaca":
                return self.respond(alpaca_local.status())
            if path in ("/sample/DEMO.csv", "/sample/INDEX.csv"):
                filename = path.rsplit("/", 1)[1]
                with tempfile.TemporaryDirectory() as tmp:
                    sample = Path(tmp) / "sample"
                    generate(sample)
                    return self.send_bytes(
                        (sample / filename).read_bytes(), "text/csv; charset=utf-8", name=filename
                    )
            match = re.fullmatch(rf"/download/({RUN_ID})/([a-z.]+)", path)
            if match:
                return self.download(*match.groups())
        except FileNotFoundError:
            pass
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except OSError:
            return self.respond({"error": "无法读取本地文件。"}, 500)
        self.respond({"error": "未找到请求的页面或文件。"}, 404)

    do_HEAD = do_GET

    def do_POST(self):
        if not self.local():
            return self.respond({"error": "仅允许本机同源访问。"}, 403)
        path = self.path.partition("?")[0]
        if path not in ("/api/hub", "/api/run", "/api/validate", "/api/alpaca", "/api/monitor", "/api/observations", "/api/features", "/api/studio", "/api/evaluation"):
            return self.respond({"error": "接口不存在。"}, 404)
        if path == "/api/hub" and (
            self.path != path or hasattr(self.server, "pairing")
            or self.headers.get_all("Origin") != [getattr(self.server,"hub_origin","http://" + self.headers["Host"])]
            or self.headers.get_all("X-StockLab-Hub") != ["2"]
        ):
            return self.respond({"error": "策略管理仅接受同源请求。"}, 403)
        if path == "/api/evaluation" and (
            self.path != path or hasattr(self.server, "pairing")
            or self.headers.get_all("Origin") != ["http://" + self.headers["Host"]]
            or self.headers.get_all("X-StockLab-Evaluation") != ["1"]
        ):
            return self.respond({"error": "请从电脑本机策略评判中心操作。"}, 403)
        if path == "/api/studio" and (
            self.path != path
            or self.headers.get_all("Origin") != ["http://" + self.headers["Host"]]
            or self.headers.get_all("X-StockLab-Studio") != ["1"]
        ):
            return self.respond({"error": "请从策略编辑器提交代码。"}, 403)
        if path == "/api/features" and (
            self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.headers.get("X-StockLab-Features") != "1" or self.path != path
        ):
            return self.respond({"error": "请从本机工作台管理特征库。"}, 403)
        if path == "/api/observations" and (
            self.headers.get("Origin") != "http://" + self.headers["Host"] or self.path != path
        ):
            return self.respond({"error": "请从回测工作台获取市场数据。"}, 403)
        if path == "/api/monitor" and (
            self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.headers.get("X-StockLab-Monitor") != "1"
            or self.path != path
        ):
            return self.respond({"error": "请从本机工作台设置监控。"}, 403)
        if path == "/api/alpaca" and (
            self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.headers.get("X-StockLab-Settings") != "1"
            or self.path != path
        ):
            return self.respond({"error": "请从本机工作台设置行情源。"}, 403)
        if self.headers.get_content_type() != "application/json":
            return self.respond({"error": "请使用 JSON 格式。"}, 415)
        sizes = self.headers.get_all("Content-Length", [])
        if (
            self.headers.get("Transfer-Encoding")
            or len(sizes) != 1
            or not re.fullmatch("[0-9]{1,12}", sizes[0])
        ):
            return self.respond({"error": "请提供有效的请求长度。"}, 400)
        size = int(sizes[0])
        if size > {"/api/hub": 512*1024, "/api/alpaca": 4096, "/api/monitor": 65536, "/api/observations": 512,
                   "/api/features": 1024, "/api/evaluation": 2*1024*1024}.get(path, MAX_BODY):
            if path == "/api/hub":
                return self.respond({"error":"请求超过 512 KiB。"},413)
            return self.respond({"error": "评判请求超过 2 MiB，请减少自存代码数量。" if path == "/api/evaluation"
                                 else "请求超过 16 MiB，请缩小 CSV 文件。"}, 413)
        slots = OBSERVATION_SLOTS if path in ("/api/observations","/api/features") else SLOTS
        if not slots.acquire(blocking=False):
            if path == "/api/observations":
                return self.respond({"error": "已有多项市场数据在加载，请稍后重试。"}, 429)
            return self.respond({"error": "已有回测运行中，请稍后重试。"}, 429)
        try:
            obj = json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(obj, dict):
                raise Invalid("请提供有效的参数。")
            library = getattr(self.server, "features", None)
            if path == "/api/hub":
                try:
                    authenticate = getattr(self.server, "hub_auth", strategy_hub.identity)
                    subject = authenticate(self.headers)
                    root = getattr(self.server, "hub_root", os.environ.get("STOCKLAB_DATA_DIR") or HERE.parents[1] / "private")
                    result = strategy_hub.dispatch(root, subject, obj)
                    if obj.get("action") == "public":
                        result["localLogin"] = not hasattr(self.server, "hub_auth")
                    return self.respond(result)
                except PermissionError:
                    return self.respond({"error":"请先登录或提供个人访问凭证。"},401)
                except (ValueError, minute_store.PeriodError) as exc:
                    return self.respond({"error":str(exc)[:180]},400)
                except Exception:
                    return self.respond({"error":"无法访问私有策略库。"},500)
            if path == "/api/evaluation":
                try:
                    return self.respond(evaluation.JOBS.action(obj))
                except (evaluation.EvaluationError, minute_store.PeriodError) as exc:
                    raise Invalid(str(exc)) from None
            if path == "/api/studio":
                try:
                    return self.respond(studio.handle(obj))
                except (studio.StudioError, marketdata.QuoteError) as exc:
                    raise Invalid(str(exc)) from None
                except (TypeError, ArithmeticError, ValueError, KeyError):
                    raise Invalid("请检查代码、行情和参数格式。") from None
            if path == "/api/features":
                if library is None:
                    return self.respond({"error": "本次未启用特征库。"}, 404)
                try:
                    result = library.action(obj)
                except (ValueError, TypeError, KeyError):
                    raise Invalid("请检查股票代码和所选数据表。") from None
                if isinstance(result, bytes):
                    return self.send_bytes(result, "text/csv; charset=utf-8", name=obj["table"]+".csv")
                return self.respond(result)
            if path == "/api/observations":
                return self.respond(observations(obj))
            if path == "/api/monitor":
                if getattr(self.server, "monitor", None) is None:
                    return self.respond({"error": "本次仅运行回测工作台。"}, 404)
                try:
                    self.respond(self.server.monitor.action(obj))
                except minute_store.PeriodError as exc:
                    self.respond({"error": str(exc)}, 400)
                return
            if path == "/api/alpaca":
                try:
                    self.respond(alpaca_local.configure(obj))
                except (alpaca_local.SettingsError, keystore.KeyStoreError) as exc:
                    self.respond({"error": str(exc)}, 400)
                finally:
                    obj.clear()
                return
            if path == "/api/run":
                result = run(obj, library=library)
                if library and obj.get("ticker") and not obj.get("offline"):
                    library.enqueue(obj["ticker"])
                return self.respond(result)
            self.respond(validate(obj))
        except Invalid as exc:
            self.respond({"error": str(exc)}, 400)
        except (ValueError, RecursionError):
            self.respond({"error": "请检查 JSON 格式与文件编码。"}, 400)
        except subprocess.TimeoutExpired:
            self.respond({"error": "回测超时，请检查行情价格或缩小回测区间。"}, 408)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except OSError:
            self.respond({"error": "无法处理本地文件，请检查目录权限与磁盘空间。"}, 500)
        finally:
            slots.release()


def start_features():
    if not find_spec("duckdb"):
        print("特征库缺少 DuckDB，请更新 web 依赖。", flush=True)
        return None
    from feature_lab import Library
    return Library().start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Single Stock Lab · 本机网页版")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--restore-paper", action="store_true",
                        help="仅本次启动时从已有加密备份连接 Alpaca 行情")
    parser.add_argument("--backtest-only", action="store_true", help="仅运行回测，不启动监控任务")
    options = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", options.port), Handler) as server:
        if options.restore_paper and not alpaca_local.status()["configured"]:
            try:
                alpaca_local.configure({"action": "restore"})
            except (alpaca_local.SettingsError, keystore.KeyStoreError):
                print("Alpaca 未连接，仍可使用本地快照。", flush=True)
        server.features = start_features()
        server.monitor = None if options.backtest_only else monitor_service.WatchService()
        if server.monitor:
            server.monitor.start()
        print(f"Single Stock Lab · http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.features:
                server.features.close()
            if server.monitor:
                server.monitor.close()
