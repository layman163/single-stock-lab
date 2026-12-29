# 可复现的离线实验 · v0.4

这份指南面向研究者、协作者和编写信号的 AI。整套示例使用仓库生成的虚拟日线。Python 3.11+ 可从源码直接运行，无需登录或联网。所有路径相对于当前工作目录，TOML 内的路径则相对于 TOML 文件。

## 1　试跑一个完整实验

在项目根目录运行下面的命令。输出目录需要是新目录，只有 `--resume` 可继续写入同一实验。

```sh
python -m stocklab --version
python -m stocklab experiment run examples/validation.toml --dry-run
python -m stocklab experiment run examples/validation.toml --out runs/validation
python -m stocklab experiment status runs/validation
python -m stocklab experiment verify runs/validation --config examples/validation.toml
python -m stocklab experiment reproduce runs/validation --config examples/validation.toml --out runs/repeat
```

[示例计划](../examples/validation.toml)含 3 只合成股票、3 条规则和 2 种交易假设。两个主区间产生 36 个账户，另有 14 个起止日期组合的滚动窗口，产生 252 个账户。合计 96 个账本分组、288 条独立结果。相同标的、时间段与假设的所有规则属于一组。

`--dry-run` 会读入数据、校验日期、计算摘要并列出 `intervals`，不会创建结果目录或执行用户信号。正式执行时加 `--json` 可直接将整份汇总交给程序。Python 入口返回相同的字典。

```python
from stocklab.experiment import run_experiment, verify_experiment

plan = run_experiment("examples/validation.toml")
assert plan["primary_comparisons"] == 36
assert plan["comparisons"] == 288

summary = run_experiment("examples/validation.toml", "runs/python")
assert verify_experiment("runs/python")["verified"]
for item in summary["statistics"]:
    if item["sample"] == "holdout" and item["months"] == 0:
        print(item["rule"], item["scenario"], item["losing"], item["worst_dd"])
```

### 区间怎么划分

| 字段 | 含义 |
|---|---|
| `periods` | 每组 `[开始收盘, 结束收盘]` 独立起算。开始日只观察，首次成交最早在下一交易日开盘。省略时取共同覆盖范围 |
| `warmup_sessions` | 每个起点之前至少应有的交易日数。默认 0。实际信号使用文件中此前全部历史，预热不下单 |
| `holdout_from` | 预先约定的留出期起始收盘日。之前为 `development`，从此日开始为 `holdout`。需要至少一个此前结束的开发期和一个当天开始的留出期。任何主区间都不能跨越边界 |
| `rolling_months` | 正整数。在每个主区间内按月末滚动，不跨出边界。同一滚动起止组合只保留一次。每个主区间都要能容纳至少一个完整窗口 |

相邻期间可以共用一个收盘观察日。留出期重新建账，开发期的资金和持仓不会带入。仅需连续持有实验时，指定一个完整区间并省略 `holdout_from`。评估前请固定计划。看过留出期结果再改规则后，这段历史已经参与了设计。

结果会按样本、窗口长度、交易假设及规则分别汇总。`months=0` 为主区间，`months>0` 为滚动窗口。某个主区间恰好等于某个滚动窗口时，两个表组会分别列出，不能合并计数。重叠窗口共享行情，不能据此估计独立胜率。

## 2　冻结行情与日历

使用符合[行情格式](method.md#输入)的本地文件。下面用合成行情演练。

```sh
python -m stocklab sample data/example
python -m stocklab data snapshot data/example/DEMO.csv --benchmark data/example/INDEX.csv --calendar data/example/INDEX.csv --source demo --out data/v1
python -m stocklab data verify data/v1
```

`data snapshot` 可同时接收多只股票，也可接收同一只股票的多个增量片段。每个片段须使用相同表头、同一标的与严格递增的交易日。单日增量允许只有一行。合并后每个标的至少要有两天。

- 同一天的行情、交易量和公司行动都一致时自动合并。不同则报出代码和日期，保留原快照。纠正历史价格时，从完整的更正数据创建独立快照。
- 快照采用美元、美国东部交易日、日线和未复权的当时股数口径。请在导入前确认这些前提。程序不能自动辨认已复权的供应商价格。
- `snapshot.json` 含快照 ID、父版本、来源短标签、基准、覆盖范围、拆股与除息次数及文件摘要。`series-*.csv` 保存规范化行情。`sessions.csv` 仅含冻结的交易日期。保留整个目录，避免手动修改。
- `--exchange NYSE` 或 `--exchange NASDAQ` 可替代 `--calendar`。创建时需要可选依赖，读回快照使用已冻结的交易日列表。没有参考日历时标记为 `unchecked`，无法保证没有缺失交易日。
- 用 `--base data/v1` 扩展至新目录时继承基准和日历类型。增量若晚于 CSV 日历覆盖期，须同时提供含原有日期的新版日历。与旧日历重叠的日期必须一致。

将以下内容保存为 `private/frozen.toml`。可把 `data verify` 打印的 `id` 填在 `snapshot_id` 中，防止误用另一份有效快照。使用快照时，价格、日历和基准从快照获取。

```toml
snapshot = "../data/v1"
# snapshot_id = "粘贴完整的快照 ID"
rules = ["ma200", "market"]
scenarios = ["base", "cost"]
warmup_sessions = 200
periods = [["2021-12-31", "2024-12-31"]]
```

```sh
python -m stocklab experiment run private/frozen.toml --out runs/frozen
python -m stocklab experiment verify runs/frozen --config private/frozen.toml
```

有新数据时可执行以下命令。`DEMO-new.csv` 和 `INDEX-new.csv` 是本机的新增行情，`sessions.csv` 是扩充后的完整日历。

```sh
python -m stocklab data snapshot data/DEMO-new.csv --base data/v1 --benchmark data/INDEX-new.csv --calendar data/sessions.csv --out data/v2
```

## 3　接入已审阅的代码

```sh
python -m stocklab demo --rules ma200 --signal check_a=examples/ma200.py --signal check_b=examples/ma200.py
python -m stocklab experiment run examples/research.toml --signal check_a=examples/ma200.py --out runs/extensions
```

上述命令用同一个控制样例检验多文件入口。实际使用时改成不同文件。`--custom FILE.py` 仍对应 `custom`，`--signal 名称=路径` 可以重复使用。名称以小写英文字母开头，最多 31 个字符，仅含小写英文字母、数字和下划线，不占用内置名称、`all` 或 `custom`。版本可体现在名称中。外部代码只能由命令行或 Python 明确提供，TOML 不能指定要导入的文件。

每个模块提供可无参创建的 `Signal`。必需的 `on_close(bar)` 返回值见[信号约定](../README.md#贡献一条策略)。如需成交反馈，可选实现 `on_account(view)`。下面的代码只用于观察接口，不产生交易。

```python
class Signal:
    def __init__(self):
        self.current = None

    def on_account(self, view):
        self.current = view

    def on_close(self, bar):
        if self.current is not None:
            assert self.current.mark.day == bar.day
        return 0
```

预热时只调用 `on_close`。从开始收盘日起，每天先发送当日收盘的只读账户视图，再调用 `on_close`。`view.mark` 包含现金、待交收款、应收股息、股数、市值和权益。`view.fill` 是当天已发生的成交，没有成交时为 `None`。`view.open_cycle` 是尚未清仓的本轮记录，另有 `initial`、`fee_bp` 和 `rounds`。信号端的 `bar` 保持原始分红，情景折减只反映在记账端。

Python 调用可传 `study.compare(["hold"], strategies={"check_a": Signal})`。传入工厂而非共享实例。每个窗口会重新实例化，也会用截断序列抽查信号是否一致。不要在回调中写外部文件、下单或依赖全局可变状态。检查不能隔离任意 Python 代码。使用前必须自行审阅源码和依赖。

## 4　从汇总追到逐笔盈亏

先看 `report.md`。然后从 `statistics.csv` 选定样本和交易假设，在 `results.csv` 找到 `group`。按组号打开 `books/g0001/` 中的 `daily.csv`、`fills.csv` 和 `cycles.csv`，用 `rule` 筛选同一账户。

| 字段 | 口径 |
|---|---|
| `excess` / `dd_improvement` | 同股同区间同情景的策略收益减持有收益、策略回撤减持有回撤。先算配对差，再取中位数。正值分别代表收益更高和回撤更小 |
| `profitable` / `losing` / `flat` / `no_fills` | 盈利、亏损、持平和零成交账户数。零成交另行计数，与前三类可重叠 |
| `ahead` / `behind` / `tied` / `smaller_dd` / `both` | 相对持有的胜、负、平、回撤更小及收益更高且回撤更小的账户数 |
| `dd_start` / `dd_end` | 最大收盘回撤对应的峰值日和谷底日。无回撤时为空 |
| `longest_underwater_sessions` | 连续低于此前最高收盘权益的最长交易日数，含期末仍未恢复的区间 |
| `turnover` | 双向成交总额除以区间内平均权益，含初始收盘，不扣费用，不年化 |
| `rounds` / `closed_wins` / `closed_losses` | 已清仓轮数、其中盈利和亏损的轮数。持平轮次不计入后二者 |
| `open_cycles` / `open_losses` / `with_open_loss` | 前两项对单个账户数未结束轮次及其中的亏损轮次。最后一项统计至少有一个亏损未结束轮次的账户数量 |

一次从空仓到清仓算一轮，部分卖出继续留在同一轮。`core` 的两个子账户各自分轮。`cycles.csv` 中 `closed` 为空表示期末仍有仓位。`net` 已扣费用，股息在除息日计给当时的持仓，即使支付日更晚。每轮的 `pnl = net + dividend + exposure`。开放轮次的盈亏包括部分卖出的现金流和剩余持仓市值。

账本金额用美分，成交价为美元。汇总中 `initial_usd + closed_pnl_usd + open_pnl_usd + interest_usd` 应与 `terminal_usd` 相同，使用浮点数核对时按美分舍入。批量的初始美元金额由 `initial_base / fx` 按美分四舍五入得到。现金利息单列。收益和回撤在 JSON、CSV 中是小数，报告中的差值以百分点显示。没有完成一整年时 `cagr` 与 `sr` 为空，波动率为零或前一日权益为零时 `sr` 也为空。

年化收益以首尾整数美分余额的比率计算，指数为 365.2425 除以实际日历天数。为消除系统数学库带来的末位差异，先用 40 位十进制精度求幂，再输出浮点值。这可能使新版年化收益的末位与旧版略有不同。复算仍会逐文件核对校验值。

## 5　恢复、核验和导出

| 命令 | 用途 |
|---|---|
| `experiment list runs --symbol DEMO --json` | 按股票筛选，也可用 `--rule`。只查看完成标记，不做完整核验 |
| `experiment status runs/validation` | 查看已完成的组数、缺失组和损坏组 |
| `experiment run examples/validation.toml --out runs/validation --resume` | 保留校验通过的分组，重算损坏或缺失分组，再生成汇总 |
| `experiment verify runs/validation` | 不运行信号。检查清单、源码快照、分组、明细、汇总和报告是否一致 |
| `experiment verify runs/validation --config examples/validation.toml` | 额外对比当前有效配置、引擎、库与输入摘要。自定义文件需再次显式指定，只计算文件摘要 |
| `experiment reproduce runs/validation --config examples/validation.toml --out runs/repeat2` | 按同一计划在新目录重跑，核对全部分组和最终报告。自定义文件需再次明确提供并会执行 |
| `experiment export runs/validation --out runs/share` | 只在本地生成统计 CSV 和 JSON，供人工审阅 |

`integrity.json` 是新实验的完成标记。校验值能识别意外变化，不能证明外部文件的来源或防止有人同时替换文件和校验值。旧版批量报告仍可使用 `experiment compare` 查阅。旧实验需用当时版本续跑，升级后请用新目录。

导出仅含维度和汇总指标。自定义名称改为 `signal_1` 等编号。没有原始股票代码、日期、本金、汇率、快照 ID、路径、逐笔记录或源码。小样本的统计值仍可能间接揭示信息，分享前请手动审阅。其余实验目录含源码和本地配置摘要，勿直接发布。

## 6　检索实验与按日查账

接着第 1 节，在同一个 `runs` 目录内应有 `validation` 和 `repeat` 两次实验。两次复算即使实验 ID 相同，也按目录名分别列出。以下命令能找到示例中的唯一一条记录。

```sh
python -m stocklab experiment index runs
python -m stocklab experiment search runs --run validation --symbol DEMO --scenario base --sample development --months 0 --rule hold --verify --json
python -m stocklab experiment inspect runs/validation --group g0001 --rule hold --day 2022-01-03
```

- `index` 仅检查根目录下直接子目录中的实验。通过完整性校验的账户写入本地 `.stocklab.sqlite3`。`skipped` 会说明哪些目录未完成、损坏、无效或版本过早。重建时先写临时文件，完成后替换旧索引。原始账本不变。
- `search` 的条件可以自由组合，使用完全匹配。省略 `--months` 会同时返回主区间和滚动窗口，`--months 0` 只查主区间。默认显示前 25 条。`--limit` 取 1 到 1000，`--offset` 从 0 开始，结果按目录、组号、规则名排序。
- 查询检查目录、清单和完成标记的变化。增删实验、改名、恢复中断任务后请重新执行 `index`。普通查询不会重读所有账本。`--verify` 还会核验本页涉及的完整实验和索引值。需要 Python 自带的 `sqlite3` 模块。没有索引时仍可使用 `list`、`inspect`、`verify`、`diff`。
- `inspect` 先校验整个实验，只返回指定账户当天的记录。省略 `--day` 时取该区间的最后交易日。非交易日和区间外日期会报错。`close` 是收盘账本，`previous_equity` 和 `change` 是上一收盘权益和当日权益变动，首次观察时两者为空。`drawdown` 是当天相对区间内此前最高收盘权益的回撤。
- `fills` 和 `closed_today` 分别列出当天的成交和当天结束的轮次。`open_at_end` 只在查询最后一天时出现。货币金额为整数美分，每股成交价 `price` 用美元。示例买入 77 股，手续费 494 美分，收盘权益为 981334 美分。

索引含实验目录名、标的和结果，只在本地使用。它可以从原始实验重建。不要把其他数据库放在相同路径。平台遇到不认识的文件会拒绝替换。

## 7　逐项比较两次实验

```sh
python -m stocklab experiment diff runs/validation runs/repeat --out runs/diff --check
python -m stocklab experiment diff runs/validation runs/repeat --json
```

`diff` 适用于 v0.3 起的完整实验。两个目录都会先经过 `verify` 等效的归档校验，不读取行情原件、不执行用户代码。用标的、起止日期、样本类型、窗口月数、情景和规则配对。改变顺序导致的分组编号变化不会把两个账户错配。主区间和日期完全相同的滚动窗口仍属于不同账户。

| 状态 | 含义 |
|---|---|
| `unchanged` | 条件一致，全部汇总指标以及该账户的每日、成交和分轮记录相同 |
| `changed` | 条件一致，但指标或至少一张账表发生变化。查看 `metrics` 和 `ledgers` 定位差异 |
| `incompatible` | 条件不同。查看 `conditions`，左右值保留，差值为空 |
| `left_only` / `right_only` | 只在一边存在。缺失的一边和差值均为空 |

条件包含引擎版本与源码摘要、计算库、行情类型、该标的的行情摘要、基准、日历、预热与留出设置、本金、汇率、情景参数和对应自定义源码摘要。检查完整输入文件，即使改动在交易区间之外也可能标为不同。快照 ID 在 JSON 中单独列出。只增加别的股票或规则时，其他输入不变的账户可以继续配对。

终端和 `report.md` 最多列出前 20 条差异，`diff.json` 与 `diff.csv` 包含全部账户。`ret_delta_pp`、`dd_delta_pp` 均按右减左计算，单位为百分点。前者为正表示收益更高，后者为正表示回撤更小。`fee_delta_usd` 是手续费变化，`orders_delta` 是成交笔数变化。`--out` 要求新目录。差异报告含股票、日期、信号名称和金额，只用于本地复核。

默认只要完成比较就返回 0。加 `--check` 后仅当所有账户均为 `unchanged` 时返回 0，有其他状态返回 1。参数无效或损坏的归档返回 2。即使输出目录名称不同或顺序变化，账户也可能等价。若要逐文件验证完全相同的计划和产物，仍使用 `reproduce`。引擎升级后，旧实验可读，续跑和原样复算需切回生成它的版本。

### Python 接口

```python
from stocklab.audit import inspect_account
from stocklab.catalog import build_index, search_index
from stocklab.diff import diff_experiments

build_index("runs")
page = search_index(
    "runs", run="validation", symbol="DEMO", sample="development",
    months=0, scenario="base", rule="hold", verify=True,
)
assert page["total"] == 1
row = page["accounts"][0]
detail = inspect_account("runs/validation", row["group"], row["rule"], day="2022-01-03")
assert detail["close"]["equity"] == 981334

comparison = diff_experiments("runs/validation", "runs/repeat")
assert comparison["equivalent"] and comparison["counts"]["unchanged"] == 288
```
