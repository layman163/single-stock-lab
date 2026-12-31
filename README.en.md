# Single Stock Lab

[中文](README.md) · [Offline workflow in Chinese](docs/workflow.md) · [Contributing](CONTRIBUTING.md) · [Strategy example](examples/ma200.py)

Compare long-only strategies on one stock at a time. Every run starts each rule with the same cash balance. Decisions use the previous close, orders fill at the next open, and the ledger tracks settlement, splits and dividend receivables. No broker account, API key or price download is required.

## Optional local dashboard

On Linux, the optional [strategy editor](docs/strategy-editor.md) runs pasted Backtrader strategies on historical daily bars. Install `.[web,studio]`, Bubblewrap and libseccomp in a private Linux environment with unprivileged user namespaces. The editor uses an isolated process and reports price returns without cash dividends. Your saved strategy versions stay in your browser.

For [phone access on a trusted LAN](docs/local-web.md#手机访问), use the separate LAN launcher with your computer's private IPv4 address and subnet prefix. Scan the QR code on the computer or enter the eight-digit pairing code. The default launcher still binds only to loopback.

Run `python -m pip install -e ".[web]"` in a dedicated Python 3.11+ environment, then `python -I tools/web/server.py`. Open [127.0.0.1:8765](http://127.0.0.1:8765/). On macOS, the two launchers in the checkout root set up the local environment for you.

The Chinese-language dashboard adds online quotes, intraday comparisons, per-strategy settings, and local simulated trade alerts. The dashboard includes 26 rules in 22 groups, including KAMA and an ATR-based breakout exit. [Saved combinations](docs/web-strategies.md) support unanimous, any-member, threshold and weighted decisions. It never places orders. The CLI remains usable offline. See the [local setup and data guide](docs/local-web.md) for provider coverage, credential storage, and monitoring limitations.

After starting the dashboard, open the [synthetic candlestick example](http://127.0.0.1:8765/?source=demo&view=signals&rules=ma200,macd,rsi,band,cmf) to compare synchronized bar-close signals. The selected range controls pairwise correlation. The app bundles ECharts and simple-statistics locally. Install `.[web,research]` to enable TA-Lib for seven technical rules in web backtests. Alerts continue to use the built-in calculations.

The [market data tab](docs/local-web.md#市场数据与导出) exports the bars in the selected interval and optional market disclosures to CSV. Alpaca adds trade counts, VWAP, and end-of-session trade and quote samples. These observations do not change order decisions. On Windows, you can explicitly save a Paper Trading key pair to OneDrive using current-user DPAPI encryption and reconnect from that backup.

The [local feature library](docs/feature-library.md) stores scheduled updates in Parquet for offline daily backtests and CSV export. US overnight, pre-market and after-hours bars are available separately, subject to data entitlements.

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

## Find and verify experiments in v0.4

```sh
python -m stocklab experiment run examples/validation.toml --dry-run
python -m stocklab experiment run examples/validation.toml --out runs/validation
python -m stocklab experiment status runs/validation
python -m stocklab experiment verify runs/validation --config examples/validation.toml
python -m stocklab experiment reproduce runs/validation --config examples/validation.toml --out runs/repeat
python -m stocklab experiment index runs
python -m stocklab experiment search runs --run validation --symbol DEMO --scenario base --sample development --months 0 --rule hold --verify
python -m stocklab experiment inspect runs/validation --group g0001 --rule hold --day 2022-01-03
python -m stocklab experiment diff runs/validation runs/repeat --out runs/diff --check
python -m stocklab experiment export runs/validation --out runs/share
```

The query returns one account in `g0001`. The comparison should show 288 unchanged accounts. `diff` pairs results by symbol, dates, sample, horizon, scenario and rule. It checks inputs, execution settings, metrics and each account's daily, fill and cycle records. Missing or incompatible accounts get no deltas. `--check` returns exit code 1 for any difference, and invalid archives return 2. `--json` includes every row.

`index` verifies complete archives and replaces only its own local SQLite cache. Rebuild after adding or moving runs. `search` checks the inventory and completion markers. Add `--verify` to check all archives on the displayed page. `inspect` defaults to the final close. Money fields are USD cents except per-share prices in USD. The index and comparisons contain private run details. Only `export` creates a reduced, aggregate review copy.

The [validation plan](examples/validation.toml) produces 36 primary and 252 rolling comparisons in 96 groups. `warmup_sessions` requires a minimum amount of prior history. `holdout_from` separates development and holdout intervals at a closing observation. Each account restarts in cash. Rolling windows stay inside their parent periods. Read `statistics.csv` by sample, horizon and scenario. Median excess and drawdown improvement use paired differences against hold. Windows may overlap.

Each group's `cycles.csv` separates completed and open positions by leg. Net fills include fees. Add dividends and final market value for cycle P&L. Cash interest is separate. A blank closing date indicates an open cycle. Summary fields include `open_pnl_usd`, `closed_pnl_usd`, peak/trough dates and total two-way turnover divided by mean equity.

Freeze local data before changing the original files. Merge additional rows into a new folder with `--base data/v1`. Conflicting observations are rejected. A frozen calendar can be replayed offline.

```sh
python -m stocklab sample data/synthetic
python -m stocklab data snapshot data/synthetic/DEMO.csv --calendar data/synthetic/INDEX.csv --out data/v1
python -m stocklab data verify data/v1
python -m stocklab demo --rules ma200 --signal control=examples/ma200.py
```

In a local TOML file, use `snapshot = "../data/v1"` in place of demo, prices, benchmark and calendar settings. Optionally pin `snapshot_id`. Repeat `--signal name=path.py` for additional trusted files. Verification reads hashes without executing their code. Reproduction requires the original explicit file options and executes them. Input paths are omitted from the plan. `export` writes only aggregate statistics locally, with aliases for custom code. Review small-sample information before sharing. Pre-v0.3 reports remain readable with `experiment compare`. Use the original engine to resume older runs.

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

For local runs copy the example to `private/research.toml` and replace `demo = true` with `prices = ["AAA.csv", "BBB.csv"]`. Paths resolve relative to the TOML file. Optionally add `calendar = "sessions.csv"` for date checks or `benchmark = "INDEX.csv"` for `market`. Both period endpoints must occur in each price series. Only explicit `--custom` and `--signal` options load local signal code.

From Python, import `run_experiment` from `stocklab.experiment` and call `run_experiment("examples/research.toml", "runs/trial")`. Omit the output directory to preview. `Study.compare` includes `hold` by default. Pass `include_hold=False` with specific rules to opt out.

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

Use a single symbol per UTF-8 CSV. Required fields in order are `Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate`. Use unadjusted historical share units, increasing ISO dates, an integer split multiplier (normally 1), the per-share dividend on its ex-date and the corresponding ISO payment date. Do not double-adjust prices. The final row can close a month if a selected calendar confirms there are no later sessions in that month.

Only run trusted Python files with `--custom`. Each new `Signal` instance receives historical bars through `on_close(bar)` for warm-up. Use `bar.tr` for split- and dividend-aware signals. Return integer `1` to enter if flat, `0` to leave holdings unchanged, `-1` to exit, or a float in `(0, 1]` to rebalance. An optional `on_account(view)` receives the immutable closing mark, today's fill if any and the open cycle before each active `on_close` call. Warm-up calls have no account callback.

`--out` requires a new directory. Ledger amounts are USD cents except execution price (USD per share). Summary amounts carry currency suffixes. Returns and drawdowns are fractions. A separate [LumiBot check](docs/lumibot.md) can compare the selected interval's daily marks and fills. Rolling windows always use the standard ledger.

The fixed FX rate, whole shares, modelled open fills, costs and settlement lags are assumptions. Overlapping windows are correlated. Backtests cannot establish future profitability. Research only, no live trading. [GPL-3.0-only](LICENSE).
