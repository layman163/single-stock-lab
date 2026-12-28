"""Command line entry point. Only the explicit --custom flag executes user code."""

import argparse
import csv
import hashlib
import importlib.util
import json
from dataclasses import asdict
from pathlib import Path
import sys
from subprocess import TimeoutExpired
import tempfile

from . import __version__
from .demo import generate
from .ledger import Fill, Mark
from .market import read_market, windows
from .research import SCENARIOS, Study, summarize
from .rules import RULES


def load_factory(path):
    spec = importlib.util.spec_from_file_location("stocklab_user_signal", path)
    if not spec or not spec.loader:
        raise ValueError("--custom expects a trusted Python source file")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    factory = getattr(module, "Signal", None)
    if not callable(factory):
        raise ValueError("custom file needs a Signal class with on_close(bar)")
    return factory


def write_rows(path, header, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(header)
        out.writerows(rows)


def save(directory, meta, books, rolling, custom):
    directory.mkdir(parents=True, exist_ok=False)
    for filename, cls, attr in (("daily", Mark, "path"), ("fills", Fill, "fills")):
        write_rows(
            directory / (filename + ".csv"),
            ["rule", *cls._fields],
            ((k, *row) for k, b in books.items() for row in getattr(b, attr)),
        )
    if rolling:
        write_rows(directory / "rolling.csv", list(rolling[0]), (r.values() for r in rolling))
    if custom:
        (directory / "signal.py.txt").write_bytes(custom.read_bytes())
    # The summary is the completion marker. Never overwrite an existing run.
    (directory / "summary.json").write_text(
        json.dumps(meta, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )


def percent(value):
    return f"{value:.2%}" if value is not None else "—"


def run(a, prices, benchmark):
    if a.out and a.out.exists():
        raise ValueError(f"refusing to overwrite {a.out}, choose a fresh directory")
    files = {"prices": prices, "benchmark": benchmark, "custom": a.custom}
    hashes = {k: hashlib.sha256(v.read_bytes()).hexdigest() for k, v in files.items() if v}
    symbol, bars = read_market(prices, a.anchor)
    ref, index = read_market(benchmark) if benchmark else (None, ())
    if symbol == ref:
        raise ValueError("choose a distinct benchmark")
    study = Study(symbol, bars, index, a.anchor is not None, a.capital, a.fx)
    start, end = a.start or bars[0].day, a.end or bars[-1].day
    if a.rules == ["all"]:
        rules = list(RULES)
    else:
        rules = a.rules or (["hold", "w75"] if a.custom else ["hold", "w75", "ma200", "vol"])
    if a.custom and "custom" not in rules:
        rules = [*rules, "custom"]
    if "market" in rules and not benchmark:
        raise ValueError("market requires --benchmark (also when using --rules all)")
    if "hold" not in rules:
        rules = ["hold", *rules]
    factory = load_factory(a.custom) if a.custom else None

    def calculate(begin, finish, verify=False):
        return study.compare(
            rules, start=begin, end=finish, scenario=a.scenario, strategy=factory, verify=verify
        )

    books = calculate(start, end, a.verify_lumibot)
    results = {k: summarize(v, a.capital) for k, v in books.items()}
    rolling = []
    if a.rolling:
        for left, right in windows(bars, a.rolling, start, end):
            for name, book in calculate(left, right).items():
                rolling.append(dict(start=left, end=right, rule=name, **summarize(book, a.capital)))
        if not rolling:
            raise ValueError("no complete monthly window in selected range")
    meta = dict(
        version=__version__,
        demo=a.command == "demo",
        symbol=symbol,
        benchmark=ref,
        start=start,
        end=end,
        initial_base=a.capital,
        fx=a.fx,
        initial_usd=study.capital / 100,
        anchor=a.anchor,
        scenario=a.scenario,
        assumptions=asdict(SCENARIOS[a.scenario]),
        verified_full_interval=a.verify_lumibot,
        rolling_months=a.rolling,
        windows_per_rule=len(rolling) // len(books),
        inputs_sha256=hashes,
        results=results,
    )
    if a.out:
        save(a.out, meta, books, rolling, a.custom)
    if a.json:
        print(json.dumps(meta, indent=2, allow_nan=False))
        return
    label = "synthetic" if meta["demo"] else "local CSV"
    print(f"{symbol} ({label}) | {start} .. {end} | {a.capital:,} base units each | {a.scenario}")
    print(
        f"{'rule':<12}{'end (base)':>15}{'return':>12}{'CAGR':>11}{'max DD':>11}{'fills':>8}{'fees USD':>11}"
    )
    for name, m in results.items():
        print(
            f"{name:<12}{m['terminal_base']:>15,.2f}{percent(m['ret']):>12}{percent(m['cagr']):>11}"
            f"{percent(m['dd']):>11}{m['orders']:>8}{m['fee_usd']:>11,.2f}"
        )
    if a.verify_lumibot:
        print("LumiBot verified the selected interval's daily ledger and fills.")
    if rolling:
        print(
            f"{meta['windows_per_rule']} overlapping {a.rolling}-month windows per rule (ledger only)."
        )
    if a.out:
        print("Saved:", a.out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="stocklab", description="Offline single-stock comparisons"
    )
    sub = parser.add_subparsers(required=True, dest="command")
    for cmd in ("demo", "run"):
        p = sub.add_parser(
            cmd, help="synthetic example" if cmd == "demo" else "use local CSV prices"
        )
        if cmd == "run":
            p.add_argument("prices", type=Path)
            p.add_argument("--benchmark", type=Path, help="local index CSV for the market rule")
            p.add_argument(
                "--anchor", type=float, help="close of the month immediately before the file"
            )
        else:
            p.set_defaults(anchor=None, start="2021-12-31")
        p.add_argument("--start", help="first close YYYY-MM-DD")
        p.add_argument("--end", help="last close YYYY-MM-DD")
        p.add_argument(
            "--rules", nargs="+", choices=(*RULES, "all"), help="hold is always included"
        )
        p.add_argument("--custom", type=Path, help="run trusted local Python Signal class")
        p.add_argument("--scenario", choices=SCENARIOS, default="base")
        p.add_argument(
            "--rolling",
            type=int,
            choices=(12, 36, 60, 120),
            help="overlapping monthly windows, requires --out",
        )
        p.add_argument("--capital", type=int, default=10_000)
        p.add_argument("--fx", type=float, default=1.0, help="fixed base currency units per USD")
        p.add_argument("--out", type=Path, help="new output directory")
        p.add_argument("--json", action="store_true", help="print machine-readable summary")
        p.add_argument(
            "--verify-lumibot",
            action="store_true",
            help="check main interval in optional offline engine",
        )
    export = sub.add_parser(
        "sample", help="write synthetic DEMO.csv and INDEX.csv into a new directory"
    )
    export.add_argument("directory", type=Path)
    sub.add_parser("rules", help="list the built-in rule IDs")
    a = parser.parse_args(argv)
    try:
        if a.command == "rules":
            print(" ".join(RULES))
        elif a.command == "sample":
            generate(a.directory)
        else:
            if a.rules and "all" in a.rules and len(a.rules) > 1:
                parser.error("use --rules all alone")
            if a.rolling and not a.out:
                parser.error("--rolling requires --out")
            if a.command == "demo":
                with tempfile.TemporaryDirectory() as folder:
                    prices = Path(folder) / "data"
                    generate(prices)
                    run(a, prices / "DEMO.csv", prices / "INDEX.csv")
            else:
                run(a, a.prices, a.benchmark)
    except (ValueError, OSError, ArithmeticError, RuntimeError, TimeoutExpired) as exc:
        parser.error(str(exc))
    return 0
