# Single Stock Lab · 单股策略回测实验室

**拿同样一笔钱，在同一只股票上比较不同策略。** 研究者可以从逐笔成交追到每日余额，也可以只写一个 Python 信号类，把执行、费用和对照交给统一账本。

[English](README.en.md) · [规则与数据格式](docs/method.md) · [LumiBot 复核](docs/lumibot.md) · [参与开发](CONTRIBUTING.md)

- Python 3.11+，默认只用标准库，不接券商。支持命令行和 Python 调用。
- 18 条内置规则，支持自定义信号、月末滚动窗口和 6 种成交及资金假设。
- 收盘决定方向，下一交易日开盘模拟成交。可选 LumiBot 逐日、逐笔复核。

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

## 做一次能复查的实验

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
| `rolling.csv` | 指定 `--rolling` 后生成，每个窗口都从现金重新开始 |
| `signal.py.txt` | 使用 `--custom` 时保存的信号源文件副本 |

**金额单位**　两个流水文件的货币金额用美分记录，`fills.csv` 中的每股成交价用美元。汇总字段后缀 `_base` 和 `_usd` 分别为报告币种和美元，收益与回撤为小数。`--json` 可直接把汇总传给其他程序。

## 贡献一条策略

复制 [examples/ma200.py](examples/ma200.py)，改写 `Signal.on_close`。每次只传入到当日收盘已知的行情。例子中用每月再平衡复现内置 `w75`。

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
python -m unittest discover -s tests -v
```

## 换成自己的数据

准备单只股票、按交易日升序的 UTF-8 CSV。必须使用当时股数口径的价格与独立公司行动字段，详见[数据格式与交易假设](docs/method.md)。

```csv
Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate
DEMO,2024-06-03,100,103,99,102,150000,1,0,
DEMO,2024-06-04,51,53,50,52,290000,2,0,
```

多个标的请逐只调用，各自独立计资。`market` 需要另传日期对齐的 `--benchmark`。仓库不包含行情商数据、研究者的账户或历史实验目录。不要把含敏感数据的文件加入提交。

## 如何读结果

历史模拟无法保证未来盈利。跑赢持有仍可能亏损。回撤从之前的收盘高点计算，盘中跌幅可能更大。参数选择和留存至今的股票样本都会影响结论。重叠窗口不能当作独立的未来成功概率。

本项目仅用于研究和教学，没有实盘交易功能。代码使用 [GNU GPL v3.0](LICENSE)。可选的 LumiBot 框架由上游独立维护。
