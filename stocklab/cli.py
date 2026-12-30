"""Command line entry point. Local code requires an explicit --custom or --signal flag."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from subprocess import TimeoutExpired
import tempfile

from . import __version__
from .artifacts import digest, load_factory, save, source_files, source_key
from .demo import generate
from . import random_data
from .audit import inspect_account
from .diff import diff_experiments, diff_report
from .archive import experiment_status, list_runs, load_json, verified_summary
from .experiment import check_lumibot, reproduce_experiment, run_experiment, verify_experiment
from .reports import report
from .indicators import INDICATORS, library_versions
from .market import EXCHANGES, read_calendar, read_market, windows
from .research import SCENARIOS, Study, select_rules, summarize
from .rules import RULES
from .sharing import export_statistics
from .snapshots import create_snapshot, load_snapshot


def percent(value):
    return f"{value:.2%}" if value is not None else "—"


def run(a, prices, benchmark):
    if a.out and a.out.exists():
        raise ValueError(f"refusing to overwrite {a.out}, choose a fresh directory")
    sources = source_files(a.custom, a.signals)
    files = {"prices": prices, "benchmark": benchmark, "calendar": a.calendar}
    files.update({source_key(k): v for k, v in sources.items()})
    hashes = {k: digest(v) for k, v in files.items() if v}
    calendar = read_calendar(a.calendar) if a.calendar else None
    symbol, bars = read_market(prices, a.anchor, calendar=calendar, exchange=a.exchange)
    ref, index = (
        read_market(benchmark, calendar=calendar, exchange=a.exchange) if benchmark else (None, ())
    )
    if symbol == ref:
        raise ValueError("choose a distinct benchmark")
    study = Study(
        symbol, bars, index, a.anchor is not None, a.capital, a.fx, indicators=a.indicators
    )
    start, end = a.start or bars[0].day, a.end or bars[-1].day
    rules = select_rules(a.rules, custom=bool(a.custom), strategies=a.signals)
    if "market" in rules and not benchmark:
        raise ValueError("market requires --benchmark (also when using --rules all)")
    factories = {
        name: load_factory(file, name=name, expected=hashes[source_key(name)])
        for name, file in sources.items()
    }
    factory = factories.pop("custom", None)

    def calculate(begin, finish, verify=False):
        return study.compare(
            rules,
            start=begin,
            end=finish,
            scenario=a.scenario,
            strategy=factory,
            strategies=factories,
            verify=verify,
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
        schema="stocklab.run.v1",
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
        save(a.out, meta, books, rolling, a.custom, a.signals)
    if a.json:
        print(json.dumps(meta, indent=2, allow_nan=False))
        return
    label = "synthetic" if meta["demo"] else "local CSV"
    print(
        f"{symbol} ({label}) | {start} .. {end} | {a.capital:,} base units each | {a.scenario} | {a.indicators}"
    )
    print(
        f"{'rule':<12}{'end (base)':>15}{'return':>12}{'CAGR':>11}{'max DD':>11}{'fills':>8}{'fees USD':>11}{'open P&L USD':>15}"
    )
    for name, m in results.items():
        print(
            f"{name:<12}{m['terminal_base']:>15,.2f}{percent(m['ret']):>12}{percent(m['cagr']):>11}"
            f"{percent(m['dd']):>11}{m['orders']:>8}{m['fee_usd']:>11,.2f}{m['open_pnl_usd']:>15,.2f}"
        )
    if a.verify_lumibot:
        print("LumiBot verified the selected interval's daily ledger and fills.")
    if rolling:
        print(
            f"{meta['windows_per_rule']} overlapping {a.rolling}-month windows per rule (ledger only)."
        )
    if a.out:
        print("Saved:", a.out)


def catalog_command(a):
    try:
        from .catalog import build_index, search_index
    except ImportError as exc:
        raise RuntimeError("index and search need a Python build with sqlite3") from exc
    if a.action == "index":
        print(json.dumps(build_index(a.root), indent=2))
        return
    result = search_index(
        a.root,
        run=a.run,
        symbol=a.symbol,
        rule=a.rule,
        sample=a.sample,
        scenario=a.scenario,
        months=a.months,
        limit=a.limit,
        offset=a.offset,
        verify=a.verify,
    )
    if a.json:
        print(json.dumps(result, indent=2, allow_nan=False))
        return
    print(f"{result['total']} matches | {len(result['skipped'])} excluded runs")
    for row in result["accounts"]:
        window = f"{row['months']}m" if row["months"] else "period"
        print(
            f"{row['name']} | {row['group']} | {row['symbol']} | {row['start']} .. {row['end']} "
            f"| {row['sample']} | {window} | {row['scenario']} | {row['rule']} "
            f"| return {row['ret']:.2%} | DD {row['dd']:.2%}"
        )


def experiment_command(a):
    if a.action == "run":
        result = run_experiment(
            a.config, a.out, resume=a.resume, custom=a.custom, signals=a.signals
        )
        if a.dry_run or a.json:
            print(json.dumps(result, indent=2, allow_nan=False))
        else:
            print(f"{result['comparisons']} comparisons | {a.out / 'report.md'}")
    elif a.action == "list":
        rows = list(list_runs(a.root, symbol=a.symbol, rule=a.rule))
        if a.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                print(f"{row['name']} | {row['id'][:12]} | {row['state']} | {row['comparisons']}")
    elif a.action in ("index", "search"):
        catalog_command(a)
    elif a.action == "status":
        print(json.dumps(experiment_status(a.directory), indent=2))
    elif a.action == "inspect":
        result = inspect_account(a.directory, a.group, a.rule, day=a.day)
        print(json.dumps(result, indent=2, allow_nan=False))
    elif a.action == "diff":
        result = diff_experiments(a.left, a.right, out=a.out)
        print(json.dumps(result, indent=2, allow_nan=False) if a.json else diff_report(result))
        if a.check and not result["equivalent"]:
            return 1
    elif a.action == "export":
        print(json.dumps(export_statistics(a.directory, a.out), indent=2))
    elif a.action == "check-lumibot":
        result = check_lumibot(a.directory, a.config, a.group, custom=a.custom, signals=a.signals)
        print(json.dumps(result, indent=2))
    elif a.action == "verify":
        print(
            json.dumps(
                verify_experiment(a.directory, config=a.config, custom=a.custom, signals=a.signals),
                indent=2,
            )
        )
    elif a.action == "reproduce":
        result = reproduce_experiment(
            a.directory, a.config, a.out, custom=a.custom, signals=a.signals
        )
        print(json.dumps(result, indent=2))
    else:
        for path in a.directories:
            summary = load_json(path / "summary.json")
            if not isinstance(summary.get("results"), list):
                raise ValueError("expected an experiment output directory")
            if summary.get("schema"):
                summary = verified_summary(path)
            print(report(summary))
    return 0


def signal_options(parser):
    parser.add_argument(
        "--signal",
        action="append",
        metavar="NAME=FILE.py",
        help="add an explicitly trusted named Python signal, repeatable",
    )


def parse_signals(values):
    files = {}
    for item in values or ():
        name, sep, file = item.partition("=")
        if not sep or not file or name in files:
            raise ValueError("provide distinct --signal NAME=FILE.py pairs")
        files[name] = Path(file)
    return files


def calendar_options(parser):
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--calendar", type=Path, help="reference sessions CSV with a Date column")
    options.add_argument("--exchange", choices=EXCHANGES, help="offline exchange session check")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="stocklab", description="Offline single-stock comparisons"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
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
        signal_options(p)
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
    random_export = sub.add_parser("random", help="write fictional RANDMUxDy.csv and RANDINDEX.csv")
    random_export.add_argument("symbol", help="percent bounds, e.g. RANDMU2D1")
    random_export.add_argument("directory", type=Path)
    random_export.add_argument("--start", default=random_data.DEFAULT_START)
    random_export.add_argument("--end", default=random_data.DEFAULT_END)
    random_export.add_argument("--seed", type=int, default=random_data.DEFAULT_SEED)
    sub.add_parser("rules", help="list the built-in rule IDs")
    data = sub.add_parser("data", help="inspect and freeze local prices").add_subparsers(
        required=True, dest="action"
    )
    check = data.add_parser("validate", help="check CSV and optional reference sessions")
    check.add_argument("prices", type=Path)
    calendar_options(check)
    snapshot = data.add_parser("snapshot", help="save or extend local prices in a new directory")
    snapshot.add_argument("prices", nargs="+", type=Path, help="one or more local CSVs")
    snapshot.add_argument("--out", required=True, type=Path)
    snapshot.add_argument("--base", type=Path, help="verified prior snapshot to extend")
    snapshot.add_argument("--benchmark", type=Path)
    snapshot.add_argument("--source", help="short public-safe label for the data source")
    calendar_options(snapshot)
    inspect = data.add_parser("verify", help="verify a saved snapshot and print metadata")
    inspect.add_argument("directory", type=Path)
    inspect.add_argument("--id", help="require this snapshot id")
    exp = sub.add_parser("experiment", help="batch research from TOML").add_subparsers(
        required=True, dest="action"
    )
    batch = exp.add_parser("run", help="validate or run a plan")
    batch.add_argument("config", type=Path)
    mode = batch.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="new output directory, or existing with --resume")
    mode.add_argument("--dry-run", action="store_true", help="validate and print the plan")
    batch.add_argument("--resume", action="store_true", help="reuse completed, matching groups")
    batch.add_argument("--json", action="store_true", help="print the machine-readable summary")
    batch.add_argument("--custom", type=Path, help="add a trusted Python signal")
    signal_options(batch)
    listing = exp.add_parser("list", help="list experiments by completion marker")
    listing.add_argument("root", nargs="?", type=Path, default=Path("runs"))
    listing.add_argument("--symbol")
    listing.add_argument("--rule")
    listing.add_argument("--json", action="store_true")
    index = exp.add_parser("index", help="rebuild the local SQLite index of verified runs")
    index.add_argument("root", nargs="?", type=Path, default=Path("runs"))
    search = exp.add_parser("search", help="filter indexed accounts without running signals")
    search.add_argument("root", nargs="?", type=Path, default=Path("runs"))
    search.add_argument("--run", help="exact experiment folder name")
    search.add_argument("--symbol")
    search.add_argument("--rule")
    search.add_argument("--scenario", choices=SCENARIOS)
    search.add_argument("--sample", choices=("main", "development", "holdout"))
    search.add_argument("--months", type=int, help="0 for primary periods or rolling length")
    search.add_argument("--limit", type=int, default=25)
    search.add_argument("--offset", type=int, default=0)
    search.add_argument("--verify", action="store_true", help="fully verify runs on this page")
    search.add_argument("--json", action="store_true")
    status = exp.add_parser("status", help="inspect missing and damaged ledger groups")
    status.add_argument("directory", type=Path)
    detail = exp.add_parser("inspect", help="read a verified account at one close as JSON")
    detail.add_argument("directory", type=Path)
    detail.add_argument("--group", required=True, help="ledger group id, e.g. g0001")
    detail.add_argument("--rule", required=True)
    detail.add_argument("--day", help="YYYY-MM-DD, defaults to the last close")
    diff = exp.add_parser("diff", help="pair accounts and compare verified results and ledgers")
    diff.add_argument("left", type=Path)
    diff.add_argument("right", type=Path)
    diff.add_argument("--out", type=Path, help="new local directory for CSV, JSON and Markdown")
    diff.add_argument("--json", action="store_true", help="print all paired and unpaired rows")
    diff.add_argument(
        "--check", action="store_true", help="exit 1 unless every account is unchanged"
    )
    export_stats = exp.add_parser("export", help="write aggregate statistics only for local review")
    export_stats.add_argument("directory", type=Path)
    export_stats.add_argument("--out", type=Path, required=True)
    for name, description in (
        ("verify", "check archived results without running signals"),
        ("reproduce", "replay all groups into a new directory"),
        ("check-lumibot", "verify a single ledger group with optional LumiBot"),
    ):
        replay = name == "reproduce"
        command = exp.add_parser(name, help=description)
        command.add_argument("directory", type=Path)
        signal_options(command)
        command.add_argument(
            "--config",
            type=Path,
            required=name != "verify",
            help="check inputs and engine against this plan",
        )
        command.add_argument(
            "--custom", type=Path, help="trusted signal for replay, hash only for verification"
        )
        if name == "check-lumibot":
            command.add_argument("--group", required=True, help="ledger group id, e.g. g0001")
        if replay:
            command.add_argument("--out", type=Path, required=True)
    exp.add_parser("compare", help="print saved comparisons").add_argument(
        "directories", nargs="+", type=Path
    )
    a = parser.parse_args(argv)
    try:
        a.signals = parse_signals(getattr(a, "signal", None))
        if a.command == "data" and a.action == "snapshot":
            info = create_snapshot(
                a.prices,
                a.out,
                base=a.base,
                benchmark=a.benchmark,
                source=a.source,
                calendar=a.calendar,
                exchange=a.exchange,
            )
            print(json.dumps(info, indent=2))
        elif a.command == "data" and a.action == "verify":
            print(json.dumps(load_snapshot(a.directory, a.id).metadata, indent=2))
        elif a.command == "data":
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
            return experiment_command(a)
        elif a.command == "rules":
            print(" ".join(RULES))
        elif a.command == "sample":
            generate(a.directory)
        elif a.command == "random":
            random_data.export(a.directory, a.symbol, a.start, a.end, a.seed)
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
