# Single Stock Lab

[中文](README.md) · [Contributing](CONTRIBUTING.md) · [Strategy example](examples/ma200.py)

Compare long-only strategies on one stock at a time. Every run starts each rule with the same cash balance. Decisions use the previous close, orders fill at the next open, and the ledger tracks settlement, splits and dividend receivables. No broker account, API key or price download is required.

## Reproduce the example

From the repository root with Python 3.11 or newer, run the following. The default engine has no third-party dependencies.

```sh
python -m stocklab demo
python -m stocklab demo --rules all
python -m stocklab demo --custom examples/ma200.py --rules ma200 w75
python -m stocklab demo --rolling 12 --out runs/demo
python -m unittest discover -s tests -v
```

The synthetic example includes a split and a cash dividend. Each rule starts with USD 10,000. Expect a final balance of USD 10,970.65 for `hold` and USD 8,781.85 for both `ma200` and `custom`. These are reproducibility checks only. Install with `python -m pip install .` for the `stocklab` command.

## Optional open-source components

```sh
python -m pip install ".[research]"
python -m stocklab demo --exchange NYSE --indicators talib --rules ma200 rsi macd band
```

[pandas_market_calendars](https://pandas-market-calendars.readthedocs.io/en/latest/usage.html) checks local sessions against its bundled calendar. It maps NASDAQ to NYSE. Choose either `--exchange` or a reference `--calendar`. [TA-Lib](https://ta-lib.org/functions/) supplies daily indicators for `cross`, `ma200`, `macd`, `channel`, `rsi`, `band` and `pullback`. Both modes use the same accounting. MACD initialization and floating-point thresholds can change early signals. Supply warm-up history and keep the indicator implementation fixed when comparing rules.

For batch runs, set `exchange = "NYSE"` and `indicators = "talib"` in the TOML file. Both options are independent. Defaults stay unchanged after installation. The manifest records selected library versions and resume rejects changes.

## Batch experiments

```sh
python -m stocklab experiment run examples/research.toml --dry-run
python -m stocklab experiment run examples/research.toml --out runs/batch
python -m stocklab experiment run examples/research.toml --out runs/batch --resume
python -m stocklab experiment list
python -m stocklab experiment compare runs/batch
```

The [example](examples/research.toml) produces 36 independent results across three synthetic symbols, three rules including `hold`, two periods and two scenarios. See `report.md` for percentage-point differences from the matching stock's buy-and-hold return, `results.csv` and `summary.json` for metrics, and `books/` for daily ledgers and fills. Resume checks input and engine hashes and rebuilds incomplete groups. Keep your original CSVs.

For local runs copy the example to `private/research.toml` and replace `demo = true` with `prices = ["AAA.csv", "BBB.csv"]`. Paths resolve relative to the TOML file. Optionally add `calendar = "sessions.csv"` for date checks or `benchmark = "INDEX.csv"` for `market`. Both period endpoints must occur in each price series. Only explicit `--custom` loads local signal code.

From Python, import `run_experiment` from `stocklab.experiment` and call `run_experiment("examples/research.toml", "runs/trial")`. Omit the output directory to preview. `Study.compare` includes `hold` by default in v0.2. Pass `include_hold=False` with specific rules to opt out.

## Local CSVs and Python

```sh
python -m stocklab sample data/example
python -m stocklab data validate data/example/DEMO.csv --calendar data/example/INDEX.csv
python -m stocklab run data/example/DEMO.csv --start 2021-12-31 --rules all --benchmark data/example/INDEX.csv --out runs/baseline
```

```python
from pathlib import Path
from stocklab.market import read_market
from stocklab.research import Study, summarize

symbol, bars = read_market(Path("data/example/DEMO.csv"))
study = Study(symbol, bars)
books = study.compare(["hold", "w75", "ma200"], start="2021-12-31")
for rule, book in books.items():
    print(rule, summarize(book, study.initial_base))
```

Use a single symbol per UTF-8 CSV. Required fields in order are `Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate`. Use unadjusted historical share units, increasing ISO dates, an integer split multiplier (normally 1), the per-share dividend on its ex-date and the corresponding ISO payment date. Do not double-adjust prices. The final row is never assumed to end a month.

Only run trusted Python files with `--custom`. Each new `Signal` instance receives historical bars through `on_close(bar)` for warm-up. Use `bar.tr` for split- and dividend-aware signals. Return integer `1` to enter if flat, `0` to leave holdings unchanged, `-1` to exit, or a float in `(0, 1]` to rebalance. The strategy has no fill feedback.

`--out` requires a new directory. Ledger amounts are USD cents except execution price (USD per share). Summary amounts carry currency suffixes. Returns and drawdowns are fractions. A separate [LumiBot check](docs/lumibot.md) can compare the selected interval's daily marks and fills. Rolling windows always use the standard ledger.

The fixed FX rate, whole shares, modelled open fills, costs and settlement lags are assumptions. Overlapping windows are correlated. Backtests cannot establish future profitability. Research only, no live trading. [GPL-3.0-only](LICENSE).
