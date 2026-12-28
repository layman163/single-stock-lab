"""Extract only a verified, unmodified subset of LumiBot 4.6.144's Python modules for offline research."""

import hashlib, zipfile, sys
from pathlib import Path

PIN = "7d4ba12d5a632b4caa76b8386fc0c63494c54b8a148d0d85b5b1647f4125237d"
VERSION = "4.6.144"


def allow(n):
    if any(
        k in n.lower()
        for k in (
            "/agents/",
            "/skills/",
            "mcp",
            "server.py",
            "..",
            "\\",
            "/cli.py",
            "/__main__",
            "/plugins/",
        )
    ):
        return False
    if n.startswith("lumibot-" + VERSION + ".dist-info/"):
        return n.split("/")[-1] in {"METADATA", "LICENSE", "WHEEL"}
    if not n.startswith("lumibot/") or not n.endswith(".py"):
        return False
    f = n.split("/")
    if len(f) == 2:
        return f[-1] in [
            "__init__.py",
            "constants.py",
            "credentials.py",
            "_lazy_timezone.py",
            "_lazy_imports.py",
        ]
    if f[1] in ["traders", "strategies", "entities", "trading_builtins"]:
        return True
    if f[1] in ["components", "brokers", "data_sources", "backtesting", "tools", "indicators"]:
        if f[-1] == "__init__.py":
            return True
        return f[-1][:-3] in {
            "broker",
            "broker_history",
            "backtesting_broker",
            "data_provenance",
            "budget",
            "market_input_evidence",
            "pandas_backtesting",
            "perpetuals",
            "data_source",
            "data_source_backtesting",
            "pandas_data",
            "exceptions",
            "polars_data",
            "pandas",
            "polars_utils",
            "shared_market_calendars",
            "types",
            "helpers",
            "backtest_telemetry",
            "runtime_telemetry",
            "lumibot_logger",
            "lumibot_time",
            "speed_summary",
            "smart_limit_utils",
            "frame_metadata",
            "futures_symbols",
            "futures_roll",
            "unpriced_lookups",
            "symbol_normalization",
            "black_scholes",
            "decorators",
            "report_speedups",
            "indicators",
            "symbol_parser",
            "debugers",
            "index_option_roots",
            "option_price_estimate",
            "options_helper",
            "configs_helper",
            "candles",
            "ibkr_equity_basis",
            "parquet_utils",
            "shared_bar_cache",
            "parquet_series_cache",
            "http_retry_after",
            "option_bar_bundle",
            "interactive_brokers_rest_backtesting",
            "thetadata_backtesting_pandas",
            "thetadata_backtesting",
            "ibkr_helper",
            "data_downloader_queue_client",
            "thetadata_helper",
            "ibkr_history_health",
            "ibkr_order_contract",
            "ibkr_secdef",
            "ibkr_volume",
            "polygon_helper",
            "polygon_helper_async",
            "backtest_cache",
            "trade_event_priority",
        }
    return False


def extract(src, dest):
    if hashlib.sha256(src.read_bytes()).hexdigest() != PIN:
        raise SystemExit("Unexpected wheel. Refusing to extract.")
    dest.mkdir(parents=True, exist_ok=False)
    included = []
    with zipfile.ZipFile(src) as z:
        for n in z.namelist():
            if not allow(n):
                continue
            out = dest / n
            if not out.resolve().is_relative_to(dest.resolve()):
                raise ValueError(n)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(n))
            included.append(n)
    if not (dest / "lumibot" / "__init__.py").is_file():
        raise RuntimeError("No LumiBot core extracted")
    print(
        VERSION,
        len(included),
        "offline files. No live broker or command line entry point installed.",
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python tools/prepare_core.py WHEEL OUTPUT_DIRECTORY")
    extract(Path(sys.argv[1]), Path(sys.argv[2]))
