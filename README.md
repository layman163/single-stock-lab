# Single Stock Lab · 单股量化研究平台

**拿同样一笔钱，在同一只股票上比较不同策略。** 研究者可以从逐笔成交追到每日余额，也可以只写一个 Python 信号类，把执行、费用和对照交给统一账本。

[English](README.en.md) · [实验操作指南](docs/workflow.md) · [规则与数据格式](docs/method.md) · [LumiBot 复核](docs/lumibot.md) · [参与开发](CONTRIBUTING.md)

- Python 3.11+，默认只用标准库，不接券商。支持命令行和 Python 调用。
- 用一份 TOML 配置批量比较多只股票、策略、时间段和交易假设。各自独立计资，可断点续跑。
- 离线引擎提供 18 条内置规则，支持自定义信号、月末滚动窗口和 6 种成交及资金假设。
- 收盘决定方向，下一交易日开盘模拟成交。可选 LumiBot 逐日、逐笔复核。

## 本地网页版

手机与电脑在同一可信局域网时，可以[启用手机配对](docs/local-web.md#手机访问)，扫码打开工作台。默认启动方式仍仅允许本机访问。

macOS 用户可以在仓库根目录双击 `启动网页版.command`。首次启动会创建项目内的 Python 虚拟环境并安装网页依赖。网页在 [127.0.0.1:8765](http://127.0.0.1:8765/) 运行。双击 `启动单股回测.command` 可使用离线终端菜单。

Linux 个人环境可启用[策略编辑器](docs/strategy-editor.md)，直接粘贴 Backtrader 策略类，选择自定义指标、调整参数并对比日线回测。也可在策略库中点击「用 Python 改写」，将 15 种日线技术规则之一转为可编辑的策略。编辑器使用独立的隔离进程和 Backtrader 模拟成交。

[策略评判中心](docs/strategy-evaluation.md)支持典型股票库、跨股票和时间窗口回测、成本压力测试及同引擎六维评分，提供可复核的买入持有基准和本地报告。

网页支持美股、沪深 A 股和港股行情，提供 1 分钟至日线的六种周期、独立策略参数、多股监控和模拟买卖提醒。网页版共 26 个方案，包含 KAMA 自适应均线和突破与吊灯退出，支持[组合投票与加权仓位](docs/web-strategies.md)。行情可能延迟，程序不下单。安装命令、数据源、凭据管理和监控限制见[本地部署指南](docs/local-web.md)。

在「K 线信号」中可以逐根对照价格、组合判断和实际仓位，拖动时间区间比较方向或强度的相关性。图表和统计库随项目提供。[试用合成行情](http://127.0.0.1:8765/?source=demo&view=signals&rules=ma200,macd,rsi,band,cmf)需先启动网页版。详见[色带与相关性](docs/web-strategies.md#色带与相关性)和[开源组件的分工](docs/open-source.md)。

「[市场数据](docs/local-web.md#市场数据与导出)」按回测区间列出每根 K 线的成交量，可按需获取融资融券、股东户数、空头持仓、财报或期权持仓。使用 Alpaca 时还能查看美股市场成交笔数、VWAP、逐笔成交和最优买卖报价。补充数据可以单独下载 CSV 或随报告打包，不参与策略判断。

[本地特征库](docs/feature-library.md)按股票自动更新并保存 Parquet 文件，支持离线日线回测和 CSV 导出。美股夜盘、盘前、盘后分开查看，行情覆盖取决于数据源权限。

## 随机合成行情

网页股票代码可直接输入 `RANDMU2D1`：初始价格 100，每日收益均匀随机抽取于 -1% 到 +2%，固定种子、离线生成。可设置任意合法的上下波动百分比，例如 `RANDMU1.5D2.5` 或 `RANDMU0D0`。详见 [RANDMUxDy 随机合成日线](docs/local-web.md#随机合成日线randmuxdy)。

## 第一次运行

在项目根目录执行。演示行情完全合成，首次运行不下载数据，也不需要 API 密钥。

```sh
python -m stocklab demo
```

每条规则独立从 10,000 美元模拟本金开始。以下是演示数据的验收值，只用来判断程序是否运行一致。

| 规则 | 期末美元 | 年化收益 | 最大回撤 | 成交笔数 |
|---|---:|---:|---:|---:|
| 买入持有 `hold` | 10,970.65 | 3.14% | −35.79% | 1 |
| 每月调至 75% 仓位 `w75` | 11,188.31 | 3.81% | −28.24% | 29 |
| 200 日均线 `ma200` | 8,781.85 | −4.24% | −23.24% | 18 |
| 波动率目标 `vol` | 11,133.19 | 3.64% | −34.66% | 35 |

需要在其他目录使用时，可在虚拟环境执行 `python -m pip install .`。安装后也可用 `stocklab demo`。直接从源码运行无需安装。

## v0.4 实验检索与复核

下面的命令会创建并复算一份实验，按条件找到一个账户，查看某天的现金和成交，最后核对两次实验的差异。全程只用合成数据和 Python 标准库。若已按[操作指南](docs/workflow.md)创建了这两次实验，可直接从 `index` 开始。

```sh
python -m stocklab experiment run examples/validation.toml --out runs/validation
python -m stocklab experiment reproduce runs/validation --config examples/validation.toml --out runs/repeat
python -m stocklab experiment index runs
python -m stocklab experiment search runs --run validation --symbol DEMO --scenario base --sample development --months 0 --rule hold --verify
python -m stocklab experiment inspect runs/validation --group g0001 --rule hold --day 2022-01-03
python -m stocklab experiment diff runs/validation runs/repeat --out runs/diff --check
```

预期检索到 `g0001` 的一条记录。两次实验共核对 288 对账户，`unchanged` 应为 288。`diff` 按标的、区间、样本、窗口、情景和规则配对。行情或计费条件等不一致时显示 `incompatible`，差值留空。SQLite 索引和差异报告含本地实验明细，请勿直接分享。

## 实验基础

- [冻结行情与增量合并](docs/workflow.md)。更新数据另存版本，同日冲突会报错。
- [多个自定义信号与成交反馈](docs/workflow.md)。原有 `--custom` 继续可用。
- [开发期、留出期与滚动窗口](docs/workflow.md)分别统计。分开看已清仓和未清仓轮次的盈亏。
- [核验、复算与本地汇总导出](docs/workflow.md)。复核单个分组可选用 LumiBot。

## 使用开源指标和交易日历

在虚拟环境中安装一次，之后回测可以离线运行。

```sh
python -m pip install ".[research]"
python -m stocklab demo --exchange NYSE --indicators talib --rules ma200 rsi macd band
```

- [pandas_market_calendars](https://pandas-market-calendars.readthedocs.io/en/latest/usage.html) 根据交易所日历检查缺失或多出的交易日。`data validate`、`run` 和 `demo` 支持 `--exchange NYSE` 或 `--exchange NASDAQ`。已有自己的日历时可继续用 `--calendar`，两种方式任选一种。
- [TA-Lib](https://ta-lib.org/functions/) 为 7 条规则提供日线指标。`--indicators talib` 只切换指标计算，仓位、费用、交收和成交继续用同一套规则。默认 `builtin` 保持原有离线用法。MACD 的初始化可能导致前期交易不同，详见[计算约定](docs/method.md#指标实现)。

批量实验可取消[示例配置](examples/research.toml)中 `exchange`、`indicators` 两行的注释。推荐先复制到 `private/research.toml` 再改动。运行清单会记录选项和依赖版本，换库或升级后使用新目录。启用这些组件不需要账户、密钥或行情订阅，行情仍由示例生成或从本地 CSV 读取。

## 批量研究

直接运行[示例配置](examples/research.toml)，一次得到 36 行结果。3 个合成标的各自测试 3 条规则、2 个区间和 2 种交易假设。

```sh
python -m stocklab experiment run examples/research.toml --out runs/demo
```

先看 `runs/demo/report.md`，每条规则都有同标的、同区间、同交易假设的买入持有对照。`Excess` 表示两者累计收益率之差，单位为百分点。用 `results.csv` 或 `summary.json` 做进一步分析，按 `group` 在 `books/` 下查每天的账本和成交记录。

```sh
# 先检查配置和输入，再决定是否运行
python -m stocklab experiment run examples/research.toml --dry-run
# 恢复中断的实验，跳过校验通过的分组
python -m stocklab experiment run examples/research.toml --out runs/demo --resume
python -m stocklab experiment list
python -m stocklab experiment compare runs/demo
python -m stocklab experiment verify runs/demo --config examples/research.toml
python -m stocklab experiment reproduce runs/demo --config examples/research.toml --out runs/demo-repeat
```

`manifest.json` 记录生效参数、版本、引擎及输入文件的 SHA-256。改动行情、规则文件或参数后，另选一个新目录。行情原件需自行保留，也可使用 `data snapshot` 将本地行情和日历冻结为可校验的快照。批量加入自定义策略可在运行命令尾部加 `--custom examples/ma200.py`。只运行自己信任的 Python 文件。

Python 调用 `from stocklab.experiment import run_experiment` 后，执行 `run_experiment("examples/research.toml", "runs/trial")` 可直接获得汇总字典。省略输出目录时仅预检。

开头的完整示例含 36 条主区间与 252 条滚动结果。请按样本和窗口类型分别查看 `statistics.csv`。完整账本和自定义源码保留在本机。导出文件在分享前仍需人工审阅。

```sh
python -m stocklab experiment status runs/validation
python -m stocklab experiment export runs/validation --out runs/share
```

## 单标的实验与滚动窗口

```sh
# 一次比较全部规则
python -m stocklab demo --rules all

# 把示例行情写到本机，随后用相同的 CSV 接口跑一遍
python -m stocklab sample data/example
python -m stocklab run data/example/DEMO.csv --start 2021-12-31 --benchmark data/example/INDEX.csv --rules all --out runs/baseline

# 每月换一个起点，持有 12 个月，再测试高成本、延迟成交和股息折减
python -m stocklab demo --rolling 12 --out runs/windows
python -m stocklab demo --scenario combined --out runs/stress
```

`sample` 和 `--out` 都要求新目录，防止覆盖旧实验。`--out` 生成以下文件。

| 文件 | 作用 |
|---|---|
| `summary.json` | 各项指标、资金、成本、日期、参数和输入摘要，最后写入 |
| `daily.csv` | 每日的现金、待交收金额、应收股息、股数、市值和权益 |
| `fills.csv` | 对应的信号日、成交日、价格、股数和费用 |
| `cycles.csv` | 从建仓到清仓的分轮记录。`closed` 为空时计入剩余持仓市值 |
| `rolling.csv` | 指定 `--rolling` 后生成，每个窗口都从现金重新开始 |
| `signal.py.txt` | 使用 `--custom` 时保存的信号源文件副本 |

**金额单位**　三个账本文件的货币金额用美分记录，`fills.csv` 中的每股成交价用美元。汇总字段后缀 `_base` 和 `_usd` 分别为报告币种和美元，收益与回撤为小数。`--json` 可直接把汇总传给其他程序。

## 贡献一条策略

复制 [examples/ma200.py](examples/ma200.py)，改写 `Signal.on_close`。每次只传入到当日收盘已知的行情。可选实现 `on_account(view)` 读取当天成交和收盘持仓。例子中用每月再平衡复现内置 `w75`。

```python
class Signal:
    def on_close(self, bar):
        return 0.75 if bar.month_end else 0
```

| 返回值 | 交易意图 |
|---|---|
| 整数 `1` | 空仓时进入，已有持仓时保持 |
| 整数 `0` | 不交易 |
| 整数 `-1` | 清仓 |
| 浮点数 `0.0 < x <= 1.0` | 调到目标仓位，`1.0` 也会再平衡 |

先让示例和内置 `ma200` 同时运行，核对两行结果。自定义策略是直接执行的本地 Python 代码，只运行已审阅的文件。

```sh
python -m stocklab demo --custom examples/ma200.py --rules w75 ma200
python -m stocklab demo --rules ma200 --signal control=examples/ma200.py
python -m unittest discover -s tests -v
```

## 换成自己的数据

准备单只股票、按交易日升序的 UTF-8 CSV。必须使用当时股数口径的价格与独立公司行动字段，详见[数据格式与交易假设](docs/method.md)。

```csv
Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate
DEMO,2024-06-03,100,103,99,102,150000,1,0,
DEMO,2024-06-04,51,53,50,52,290000,2,0,
```

可用独立的交易日历检查漏掉的交易日。下例借用合成指数的 `Date` 列。

```sh
python -m stocklab data validate data/example/DEMO.csv --calendar data/example/INDEX.csv
```

批量使用本地行情时，把下例保存为 `private/research.toml`，与行情放在同一目录。文件路径相对于配置文件，`periods` 的起止日期须为所有标的共有的交易日。省略 `periods` 时使用共同覆盖区间。`market` 规则需要另设 `benchmark`。

```toml
prices = ["AAA.csv", "BBB.csv"]
calendar = "sessions.csv"
rules = ["ma200", "w75"]
scenarios = ["base", "cost"]
periods = [["2022-12-30", "2024-12-31"]]
```

`python -m stocklab experiment run private/research.toml --out runs/local` 会为每只股票单独建账。行情、个人配置和实验目录应保留在本地。

## 如何读结果

每轮交易的盈亏含费用、股息和期末未售市值。只统计已清仓的胜负会漏掉仍有持仓的损失。先看 `open_pnl_usd` 和全部账户权益，再看成交统计。

历史模拟无法保证未来盈利。跑赢持有仍可能亏损。回撤从之前的收盘高点计算，盘中跌幅可能更大。参数选择和留存至今的股票样本都会影响结论。重叠窗口不能当作独立的未来成功概率。

本项目仅用于研究和教学，没有实盘交易功能。代码使用 [GNU GPL v3.0](LICENSE)。可选的 LumiBot 框架由上游独立维护。
