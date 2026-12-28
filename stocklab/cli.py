"""Command line entry point. Only the explicit --custom flag executes user code."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from subprocess import TimeoutExpired
import tempfile

from . import __version__
from .artifacts import digest, load_factory, save
from .demo import generate
from .experiment import report, run_experiment
from .indicators import INDICATORS, library_versions
from .market import EXCHANGES, read_calendar, read_market, windows
from .research import SCENARIOS, Study, select_rules, summarize
from .rules import RULES


def percent(value):
    return f"{value:.2%}" if value is not None else "—"


def run(a, prices, benchmark):
    if a.out and a.out.exists():
        raise ValueError(f"refusing to overwrite {a.out}, choose a fresh directory")
    files = {"prices": prices, "benchmark": benchmark, "custom": a.custom, "calendar": a.calendar}
    hashes = {k: digest(v) for k, v in files.items() if v}
    calendar = read_calendar(a.calendar) if a.calendar else None
    symbol, bars = read_market(prices, a.anchor, calendar=calendar, exchange=a.exchange)
    ref, index = read_market(benchmark, exchange=a.exchange) if benchmark else (None, ())
    if symbol == ref:
        raise ValueError("choose a distinct benchmark")
    study = Study(
        symbol, bars, index, a.anchor is not None, a.capital, a.fx, indicators=a.indicators
    )
    start, end = a.start or bars[0].day, a.end or bars[-1].day
    rules = select_rules(a.rules, custom=bool(a.custom))
    if "market" in rules and not benchmark:
        raise ValueError("market requires --benchmark (also when using --rules all)")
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
        exchange=a.exchange,
        indicators=a.indicators,
        libraries=library_versions(a.exchange, a.indicators),
        calendar_checked=bool(a.calendar or a.exchange),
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
    print(
        f"{symbol} ({label}) | {start} .. {end} | {a.capital:,} base units each | {a.scenario} | {a.indicators}"
    )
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


def experiment_command(a):
    if a.action == "run":
        result = run_experiment(a.config, a.out, resume=a.resume, custom=a.custom)
        if a.dry_run:
            print(json.dumps(result, indent=2))
        else:
            print(f"{result['comparisons']} comparisons | {a.out / 'report.md'}")
    elif a.action == "list":
        for path in sorted(a.root.glob("*/manifest.json")):
            plan = json.loads(path.read_text(encoding="utf8"))
            if (
                not isinstance(plan, dict)
                or not {"id", "comparisons", "engine_sha256"} <= plan.keys()
            ):
                continue
            state = "complete" if (path.parent / "summary.json").is_file() else "partial"
            print(f"{path.parent.name} | {plan['id'][:12]} | {state} | {plan['comparisons']}")
    else:
        for path in a.directories:
            summary = json.loads((path / "summary.json").read_text(encoding="utf8"))
            if not isinstance(summary, dict) or not isinstance(summary.get("results"), list):
                raise ValueError("expected an experiment output directory")
            print(report(summary))


def calendar_options(parser):
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--calendar", type=Path, help="reference sessions CSV with a Date column")
    options.add_argument("--exchange", choices=EXCHANGES, help="offline exchange session check")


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
        calendar_options(p)
        p.add_argument(
            "--indicators",
            choices=INDICATORS,
            default="builtin",
            help="daily indicator implementation",
        )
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
    data = sub.add_parser("data", help="inspect local prices").add_subparsers(required=True)
    check = data.add_parser("validate", help="check CSV and optional reference sessions")
    check.add_argument("prices", type=Path)
    calendar_options(check)
    exp = sub.add_parser("experiment", help="batch research from TOML").add_subparsers(
        required=True, dest="action"
    )
    batch = exp.add_parser("run", help="validate or run a plan")
    batch.add_argument("config", type=Path)
    mode = batch.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="new output directory, or existing with --resume")
    mode.add_argument("--dry-run", action="store_true", help="validate and print the plan")
    batch.add_argument("--resume", action="store_true", help="reuse completed, matching groups")
    batch.add_argument("--custom", type=Path, help="add a trusted Python signal")
    exp.add_parser("list", help="list experiments").add_argument(
        "root", nargs="?", type=Path, default=Path("runs")
    )
    exp.add_parser("compare", help="print saved comparisons").add_argument(
        "directories", nargs="+", type=Path
    )
    a = parser.parse_args(argv)
    try:
        if a.command == "data":
            sessions = read_calendar(a.calendar) if a.calendar else None
            symbol, bars = read_market(a.prices, calendar=sessions, exchange=a.exchange)
            print(
                json.dumps(
                    dict(
                        symbol=symbol,
                        sessions=len(bars),
                        start=bars[0].day,
                        end=bars[-1].day,
                        exchange=a.exchange,
                        libraries=library_versions(a.exchange),
                        calendar_checked=bool(sessions or a.exchange),
                        sha256=digest(a.prices),
                    ),
                    indent=2,
                )
            )
        elif a.command == "experiment":
            experiment_command(a)
        elif a.command == "rules":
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
