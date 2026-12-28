"""Run independent experiments from TOML. No network or code paths in the config."""

import hashlib
import json
from dataclasses import asdict
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib

from . import __version__
from .artifacts import digest, load_factory, save, write_rows
from .demo import generate
from .indicators import library_versions
from .market import read_calendar, read_market
from .research import SCENARIOS, Study, select_rules, summarize

KEYS = {
    "demo",
    "prices",
    "calendar",
    "exchange",
    "indicators",
    "benchmark",
    "rules",
    "scenarios",
    "periods",
    "capital",
    "fx",
}


def encode(data):
    return json.dumps(data, indent=2, allow_nan=False) + "\n"


def strings(values, name):
    if (
        not isinstance(values, list)
        or not values
        or not all(isinstance(v, str) and v for v in values)
    ):
        raise ValueError(f"{name} must be a nonempty list of strings")
    if len(set(values)) != len(values):
        raise ValueError(f"duplicate entries in {name}")
    return values


def prepare(config, folder, custom):
    with config.open("rb") as src:
        cfg = tomllib.load(src)
    if unknown := cfg.keys() - KEYS:
        raise ValueError("unknown settings: " + ", ".join(sorted(unknown)))
    demo = cfg.get("demo", False)
    exchange = cfg.get("exchange")
    indicators = cfg.get("indicators", "builtin")
    if exchange is not None and not isinstance(exchange, str):
        raise ValueError("exchange must be a name")
    if exchange is not None and "calendar" in cfg:
        raise ValueError("choose either calendar or exchange")
    capital, fx = cfg.get("capital", 10_000), cfg.get("fx", 1.0)
    if type(capital) is not int or type(fx) not in (float, int):
        raise ValueError("capital must be an integer and fx a number")
    if type(demo) is not bool:
        raise ValueError("demo must be true or false")
    if demo:
        if cfg.keys() & {"prices", "calendar", "benchmark"}:
            raise ValueError("choose demo or local inputs")
        generate(folder, extra=True)
        prices = sorted(folder.glob("DEMO*.csv"))
        benchmark = folder / "INDEX.csv"
        calendar = None if exchange else benchmark
    else:
        prices = [config.parent / s for s in strings(cfg.get("prices"), "prices")]
        for key in ("calendar", "benchmark"):
            if key in cfg and (not isinstance(cfg[key], str) or not cfg[key]):
                raise ValueError(f"{key} must be a filename")
        benchmark = config.parent / cfg["benchmark"] if "benchmark" in cfg else None
        calendar = config.parent / cfg["calendar"] if "calendar" in cfg else None

    rules = select_rules(
        strings(cfg["rules"], "rules") if "rules" in cfg else None, custom=bool(custom)
    )
    scenarios = strings(cfg.get("scenarios", ["base"]), "scenarios")
    if set(scenarios) - SCENARIOS.keys():
        raise ValueError("unknown scenario, choose from " + ", ".join(SCENARIOS))
    if "market" in rules and not benchmark:
        raise ValueError("market requires a benchmark")

    files = {"benchmark": benchmark, "calendar": calendar, "custom": custom}
    hashes = {k: digest(p) for k, p in files.items() if p}
    sessions = read_calendar(calendar) if calendar else None
    ref, index = read_market(benchmark, exchange=exchange) if benchmark else (None, ())
    studies = {}
    for path in prices:
        signature = digest(path)
        symbol, bars = read_market(path, calendar=sessions, exchange=exchange)
        if symbol in studies or symbol == ref:
            raise ValueError(f"duplicate symbol or benchmark: {symbol}")
        studies[symbol] = Study(
            symbol, bars, index, initial_base=capital, fx=fx, indicators=indicators
        )
        hashes["prices/" + symbol] = signature

    periods = cfg.get("periods")
    if periods is None:
        periods = [
            [
                max(s.bars[0].day for s in studies.values()),
                min(s.bars[-1].day for s in studies.values()),
            ]
        ]
    if not isinstance(periods, list) or not periods:
        raise ValueError("periods must be a nonempty list of date pairs")
    index_days = {b.day for b in index}
    for i, pair in enumerate(periods):
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("expected distinct [start, end] pairs")
        start, end = map(str, pair)
        if [start, end] in periods[:i]:
            raise ValueError("duplicate period")
        periods[i] = [start, end]
        for symbol, study in studies.items():
            days = {b.day for b in study.bars}
            if start not in days or end not in days or start >= end:
                raise ValueError(f"{symbol}: invalid session dates {start} .. {end}")
            if "market" in rules and any(start <= d <= end for d in days - index_days):
                raise ValueError(f"{symbol}: benchmark missing a session")
    plan = dict(
        version=__version__,
        engine_sha256={
            name: digest(Path(__file__).with_name(name))
            for name in (
                "experiment.py",
                "market.py",
                "research.py",
                "ledger.py",
                "rules.py",
                "indicators.py",
                "artifacts.py",
            )
        },
        demo=demo,
        symbols=list(studies),
        benchmark=ref,
        exchange=exchange,
        indicators=indicators,
        libraries=library_versions(exchange, indicators),
        calendar_checked=bool(calendar or exchange),
        inputs_sha256=hashes,
        initial_base=capital,
        fx=fx,
        rules=list(rules),
        periods=periods,
        scenarios={s: asdict(SCENARIOS[s]) for s in scenarios},
        comparisons=len(studies) * len(periods) * len(scenarios) * len(rules),
    )
    plan["id"] = hashlib.sha256(encode(plan).encode()).hexdigest()
    return plan, studies


def checksum(directory, group):
    parts = [encode(group)] + [
        digest(directory / f) for f in ("summary.json", "daily.csv", "fills.csv")
    ]
    return hashlib.sha256("".join(parts).encode()).hexdigest()


def checkpoint(directory, group):
    try:
        expected = (directory / "complete.sha256").read_text(encoding="ascii")
        if expected == checksum(directory, group):
            return json.loads((directory / "summary.json").read_text(encoding="utf8"))["results"]
    except (FileNotFoundError, UnicodeError):
        pass
    return None


def report(summary):
    kind = "synthetic" if summary["demo"] else "local CSV"
    calendar = summary.get("exchange") or ("CSV" if summary["calendar_checked"] else "unchecked")
    lines = [
        f"# Single Stock Lab · {kind} · {summary['id'][:12]}",
        "",
        f"Indicators · {summary.get('indicators', 'builtin')} | Calendar · {calendar}",
        "",
        f"{summary['initial_base']:,} base units per rule. Excess is the return difference vs hold in percentage points.",
        "",
        "| Symbol | Period | Scenario | Rule | Return | Excess (pp) | Max DD | Fills |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ]
    for r in summary["results"]:
        lines.append(
            f"| {r['symbol']} | {r['start']} – {r['end']} | {r['scenario']} | {r['rule']} "
            f"| {r['ret']:.2%} | {r['excess']*100:+.2f} | {r['dd']:.2%} | {r['orders']} |"
        )
    return "\n".join(lines) + "\n"


def run_experiment(config, out=None, *, resume=False, custom=None):
    """Omit out to validate inputs and preview the plan without loading a strategy."""
    custom = Path(custom) if custom else None
    with TemporaryDirectory() as tmp:
        plan, studies = prepare(Path(config), Path(tmp) / "sample", custom)
    if out is None:
        if resume:
            raise ValueError("resume requires an output directory")
        return plan
    out = Path(out)
    manifest = out / "manifest.json"
    if resume:
        if json.loads(manifest.read_text(encoding="utf8")) != plan:
            raise ValueError("inputs or settings changed, choose a fresh output directory")
    else:
        out.mkdir(parents=True, exist_ok=False)
        manifest.write_text(encode(plan), encoding="utf8")
    factory = load_factory(custom) if custom else None
    if custom:
        snapshot = out / "signal.py.txt"
        if not snapshot.exists():
            snapshot.write_bytes(custom.read_bytes())
        if digest(snapshot) != plan["inputs_sha256"]["custom"]:
            raise ValueError("custom signal snapshot changed")

    rows = []
    groups = product(studies.items(), plan["periods"], plan["scenarios"])
    for n, ((symbol, study), (start, end), scenario) in enumerate(groups, 1):
        key = dict(group=f"g{n:04d}", symbol=symbol, start=start, end=end, scenario=scenario)
        group = dict(experiment=plan["id"], **key)
        target = out / "books" / key["group"]
        results = checkpoint(target, group) if resume else None
        if results is None:
            books = study.compare(
                plan["rules"], start=start, end=end, scenario=scenario, strategy=factory
            )
            results = {k: summarize(b, study.initial_base) for k, b in books.items()}
            target.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=out) as tmp:
                staged = Path(tmp) / "group"
                save(staged, dict(**group, results=results), books, [], None)
                signature = checksum(staged, group)
                for path in staged.iterdir():
                    path.replace(target / path.name)
                (target / "complete.sha256").write_text(signature, encoding="ascii")
        for rule, metrics in results.items():
            rows.append(
                dict(**key, rule=rule, excess=metrics["ret"] - results["hold"]["ret"], **metrics)
            )

    summary = dict(**plan, results=rows)
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        write_rows(stage / "results.csv", list(rows[0]), (r.values() for r in rows))
        (stage / "report.md").write_text(report(summary), encoding="utf8")
        (stage / "summary.json").write_text(encode(summary), encoding="utf8")
        for name in ("results.csv", "report.md", "summary.json"):
            (stage / name).replace(out / name)
    return summary
