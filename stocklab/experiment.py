"""Run independent experiments from TOML. No network or code paths in the config."""

from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib

from . import __version__
from .archive import (
    SCHEMA,
    checkpoint,
    checksum,
    compare_plan,
    encode,
    group_keys,
    identifier,
    load_json,
    publish,
    verify_archive,
)
from .artifacts import archive_sources, digest, load_factory, save, source_files, source_key
from .demo import generate
from .indicators import library_versions
from .market import read_calendar, read_market
from .periods import intervals
from .reports import paired_rows
from .snapshots import load_snapshot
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
    "holdout_from",
    "warmup_sessions",
    "rolling_months",
    "snapshot",
    "snapshot_id",
    "capital",
    "fx",
}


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


def prepare(config, folder, custom, signals=None):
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
    frozen = None
    if "snapshot_id" in cfg and "snapshot" not in cfg:
        raise ValueError("snapshot_id requires snapshot")
    if "snapshot" in cfg:
        if demo or cfg.keys() & {"prices", "calendar", "benchmark", "exchange"}:
            raise ValueError("snapshot supplies its own prices, calendar and benchmark")
        if not isinstance(cfg["snapshot"], str) or not cfg["snapshot"]:
            raise ValueError("snapshot must be a directory")
        frozen = load_snapshot(config.parent / cfg["snapshot"], cfg.get("snapshot_id"))
    elif demo:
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
        strings(cfg["rules"], "rules") if "rules" in cfg else None,
        custom=bool(custom),
        strategies=signals,
    )
    scenarios = strings(cfg.get("scenarios", ["base"]), "scenarios")
    if set(scenarios) - SCENARIOS.keys():
        raise ValueError("unknown scenario, choose from " + ", ".join(SCENARIOS))
    hashes = {source_key(k): digest(v) for k, v in source_files(custom, signals).items()}
    series = {}
    if frozen:
        meta = frozen.metadata
        ref, index = meta["benchmark"], frozen.series.get(meta["benchmark"], ())
        calendar = frozen.calendar
        if calendar:
            hashes["calendar"] = meta["calendar"]["sha256"]
        for symbol, bars in frozen.series.items():
            key = "benchmark" if symbol == ref else "prices/" + symbol
            hashes[key] = meta["series"][symbol]["sha256"]
            if symbol != ref:
                series[symbol] = bars
    else:
        files = {"benchmark": benchmark, "calendar": calendar}
        hashes.update({k: digest(p) for k, p in files.items() if p})
        sessions = read_calendar(calendar) if calendar else None
        ref, index = (
            read_market(benchmark, calendar=sessions, exchange=exchange)
            if benchmark
            else (None, ())
        )
        for path in prices:
            signature = digest(path)
            symbol, bars = read_market(path, calendar=sessions, exchange=exchange)
            if symbol in series or symbol == ref:
                raise ValueError(f"duplicate symbol or benchmark: {symbol}")
            series[symbol] = bars
            hashes["prices/" + symbol] = signature
    if "market" in rules and not ref:
        raise ValueError("market requires a benchmark")
    studies = {
        symbol: Study(symbol, bars, index, initial_base=capital, fx=fx, indicators=indicators)
        for symbol, bars in series.items()
    }
    dates = intervals(cfg, studies, index, rules)
    count = len(studies) * len(scenarios) * len(rules)
    plan = dict(
        schema=SCHEMA,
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
                "demo.py",
                "snapshots.py",
                "periods.py",
                "reports.py",
                "archive.py",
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
        snapshot_id=frozen.metadata["id"] if frozen else None,
        snapshot_calendar=frozen.metadata["calendar"]["kind"] if frozen else None,
        **dates,
        scenarios={s: asdict(SCENARIOS[s]) for s in scenarios},
        primary_comparisons=count * len(dates["periods"]),
        comparisons=count * len(dates["intervals"]),
    )
    plan["id"] = identifier(plan)
    return plan, studies


def _factories(sources, plan):
    return {
        name: load_factory(path, name=name, expected=plan["inputs_sha256"][source_key(name)])
        for name, path in sources.items()
    }


def _calculate(study, key, plan, factories, *, verify=False):
    books = study.compare(
        plan["rules"],
        start=key["start"],
        end=key["end"],
        scenario=key["scenario"],
        strategy=factories.get("custom"),
        strategies={name: f for name, f in factories.items() if name != "custom"},
        verify=verify,
    )
    return books, {name: summarize(book, study.initial_base) for name, book in books.items()}


def run_experiment(config, out=None, *, resume=False, custom=None, signals=None):
    """Omit out to validate inputs and preview the plan without loading a strategy."""
    custom = Path(custom) if custom else None
    with TemporaryDirectory() as tmp:
        plan, studies = prepare(Path(config), Path(tmp) / "sample", custom, signals)
    if out is None:
        if resume:
            raise ValueError("resume requires an output directory")
        return plan
    out = Path(out)
    manifest = out / "manifest.json"
    if resume:
        compare_plan(load_json(manifest), plan)
    else:
        out.mkdir(parents=True, exist_ok=False)
        manifest.write_text(encode(plan), encoding="utf8", newline="\n")
    sources = source_files(custom, signals)
    archive_sources(out, sources, plan["inputs_sha256"])
    factories = {}
    rows, signatures = [], {}
    (out / "integrity.json").unlink(missing_ok=True)
    for key in group_keys(plan):
        study = studies[key["symbol"]]
        group = dict(experiment=plan["id"], **key)
        target = out / "books" / key["group"]
        results = checkpoint(target, group) if resume else None
        if results is None:
            if sources and not factories:
                factories = _factories(sources, plan)
            books, results = _calculate(study, key, plan, factories)
            target.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=out) as tmp:
                staged = Path(tmp) / "group"
                save(staged, dict(**group, results=results), books, [], None)
                signature = checksum(staged, group)
                for path in staged.iterdir():
                    path.replace(target / path.name)
                (target / "complete.sha256").write_text(signature, encoding="ascii")
        signatures[key["group"]] = (target / "complete.sha256").read_text(encoding="ascii")
        rows.extend(paired_rows(key, results))

    return publish(out, plan, rows, signatures)


def verify_experiment(directory, *, config=None, custom=None, signals=None):
    """Optionally compare current inputs and engine with the original plan. No code execution."""
    result = verify_archive(directory)
    if config:
        compare_plan(
            load_json(Path(directory) / "manifest.json"),
            run_experiment(config, custom=custom, signals=signals),
        )
    elif custom or signals:
        raise ValueError("signals need --config to compare original inputs")
    return dict(**result, inputs_checked=bool(config))


def reproduce_experiment(directory, config, out, *, custom=None, signals=None):
    """Replay into a new directory, loading only explicitly supplied source."""
    original = Path(directory)
    checked = verify_experiment(original, config=config, custom=custom, signals=signals)
    run_experiment(config, out, custom=custom, signals=signals)
    current = verify_archive(out)
    original_hashes = load_json(original / "integrity.json")
    replay_hashes = load_json(Path(out) / "integrity.json")
    if current["id"] != checked["id"] or replay_hashes != original_hashes:
        raise ValueError("reproduction differs, inspect both output directories")
    return dict(**checked, reproduced=True)


def check_lumibot(directory, config, group, *, custom=None, signals=None):
    """Re-run one saved group and compare both the native engine and archived ledgers."""
    verify_archive(directory)
    original = Path(directory)
    custom = Path(custom) if custom else None
    with TemporaryDirectory() as tmp:
        plan, studies = prepare(Path(config), Path(tmp) / "inputs", custom, signals)
        compare_plan(load_json(original / "manifest.json"), plan)
        key = next((k for k in group_keys(plan) if k["group"] == group), None)
        if key is None:
            raise ValueError("unknown group, choose an id from results.csv")
        sources = source_files(custom, signals)
        books, results = _calculate(
            studies[key["symbol"]], key, plan, _factories(sources, plan), verify=True
        )
        meta = dict(experiment=plan["id"], **key)
        stage = Path(tmp) / "check"
        save(stage, dict(**meta, results=results), books, [], None)
        expected = (original / "books" / key["group"] / "complete.sha256").read_text(
            encoding="ascii"
        )
        if checksum(stage, meta) != expected:
            raise ValueError("native agreement on replay, but saved group differs")
    return dict(
        **meta, verified_rules=list(books), sessions=len(books["hold"].path), lumibot_verified=True
    )
