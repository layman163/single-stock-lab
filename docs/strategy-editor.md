# 策略编辑器

在工作台打开「策略编辑器」，粘贴一个 Backtrader 策略类或含策略类的完整 Python 文件。页面会识别类名与参数，选择标的、区间和资金后点「运行回测」。也可先用「合成示例」检查交易逻辑。编辑器只做单股日线历史回测，没有券商下单接口。

## 安装和运行

在支持非特权用户命名空间的 Linux 主机上，需要 Bubblewrap（含 `--disable-userns`）和 `libseccomp.so.2`。当前部署采用 Debian 系 x86-64 环境、Python 3.12 和项目专用虚拟环境。使用以下命令安装可选组件并启动[本地工作台](http://127.0.0.1:8765/studio)。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[web,studio]"
.venv/bin/python -I tools/web/server.py --port 8765
```

普通工作台、原有策略及命令行保持各自的依赖和撮合规则。未安装可选组件或通过手机配对访问时，工作台隐藏编辑器入口。若系统禁止创建隔离进程，回测会停止。保持服务仅供本机或受控的个人环境使用。

## 可以粘贴什么

下面的完整策略使用 Backtrader 内置均线和项目的仓位、风控函数。首次运行可以直接采用默认参数。输入框中的 `0.08` 指策略止损比例 8%。右侧的「单边费率 (%)」按百分数填写，`0.05` 表示 0.05%。

```python
import backtrader as bt
from stocklab.btkit import RiskExit, target


class CloseAboveAverage(bt.Strategy):
    params = dict(period=20, weight=0.7, loss=0.08, profit=0.2)

    def __init__(self):
        self.mean = bt.ind.SMA(self.data.close, period=self.p.period)
        self.risk = RiskExit(loss=self.p.loss, profit=self.p.profit)

    def next(self):
        exit_now = self.risk.triggered(self)
        if self.position and (exit_now or self.data.close[0] < self.mean[0]):
            self.close()
        elif not self.position and self.data.close[0] > self.mean[0]:
            target(self, self.p.weight)
```

- 从聊天窗口复制时可以保留单个 Python Markdown 代码块的外层标记。编辑器支持以别名导入的策略基类，例如 `from backtrader import Strategy as Base`。
- 可以粘贴多个 `bt.Strategy` 子类，在右侧选择本次运行的类。参数表识别 `dict(...)`、字典、键值对元组中的数值、字符串、布尔值及简单序列。动态默认值由策略自行计算。
- 原文件中常见的下载、绘图、命令行入口和自行创建的 `Cerebro` 会跳过。保留类、辅助函数、可静态读取的常量和受支持的导入。原脚本在入口处设置的资金、仓位管理器、佣金及额外数据源不会自动迁移。带 `IS_BACKTEST` 全局开关的示例使用历史模式。
- 支持 [Backtrader 1.9.78.123](https://www.backtrader.com/docu/strategy/)、NumPy、pandas、TA-Lib 和部分标准库。可使用 `bt.ind` 和 `bt.talib`。依赖其他项目文件的策略须将需要的定义一并粘贴。Pine Script 和其他框架的接口需先改写。
- 关闭预加载与批量指标计算。在 `__init__` 中定义指标，在 `next` 中读取已经到达的价格。过早读取 `self.data.close[0]` 会得到行号提示。策略仍需自行避免未来数据，例如直接查看数据源中的完整表格。
- Ctrl 或 ⌘ 加 Enter 运行，Ctrl 或 ⌘ 加 S 保存，Ctrl 加空格打开补全。

## 让工作台生成策略

在工作台选择日线，打开「策略库」，在一条技术规则下点击「用 Python 改写」。也可在编辑器中打开「工作台信号」，选择「复制引用代码」或「生成可回测策略」。用后一种方式时，可以直接在参数面板中改动指标周期和目标仓位。

- 支持双均线、均线、MACD、通道突破、RSI、布林带、趋势回调、超级趋势、ADX、随机指标、CCI、MFI、CMF、KAMA 自适应均线和突破与吊灯退出。
- 从策略库中点击「用 Python 改写」会带入工作台日线参数。模板默认首次启用买入信号时按 90% 目标仓位建仓，出现退出信号时全部平仓，仓位和交易条件均可修改。工作台的额外成交延迟、股息和现金利息设置不随模板转移。
- 在自己的策略中使用 `from stocklab.btkit import LabSignal`。例如，在 `__init__` 中写 `self.rsi = LabSignal(self.data, rule="rsi", period=11, buy=33, sell=66)`。在 `next` 中读取 `self.rsi[0]`，返回 1 表示持股信号，−1 表示退出，0 表示保持仓位。这个值是经过阈值判断的信号。要读取 RSI 原始数值可用 `bt.ind.RSI_Safe`。
- [信号实现](../stocklab/technical.py)和[参数约束](../stocklab/technical_params.py)由编辑器和工作台共用。工作台可能使用区间之前的数据预热，并考虑分红，比较结果前请先核对输入和撮合口径。
- 本地复用 `LabSignal` 时，使用带升序日期索引的 `bt.feeds.PandasData`，每天一行，列名为小写 `open, high, low, close, volume`。事先用同一口径处理拆股。

## 复用自己的指标

1. 打开「自定义指标示例」，点「保存到我的库」，选择「自定义指标」并保存 `Bias`。也可以单独粘贴自己的 `bt.Indicator` 子类或独立函数。
2. 打开另一策略，点指标旁的「引用」。编辑器会插入 `from stocklab.custom import Bias`。
3. 在 `__init__` 中写 `self.bias = Bias(self.data, period=20)`，在 `next` 中用 `self.bias[0]` 获取结果。一个指标依赖的其他定义需放在同一文件中。

每个名称在当前浏览器的当前站点保留最近 10 个版本。在「管理」中可以打开旧版。在「策略库 → 我的 Python」打开保存的策略时，会恢复代码、参数、行情来源、区间、初始资金和费率等设置。CSV 原文件需要重新选择。编辑器侧栏切换策略时保留当前的行情和资金设置，方便对比。运行时加载所引用指标的最新版。若要固定某一版指标，可把定义复制到策略中，或为其选择独立的类名另存。清除网站存储会删除这些版本。重要代码请复制备份。

[stocklab.btkit](../stocklab/btkit.py) 可以在自己的 Backtrader 项目中复用。`Trend` 输出快慢 EMA 的差值。`target(self, weight)` 将目标仓位限定在 0 到 1，可分次建仓或减仓。`RiskExit` 按收盘检查多头持仓的止损、止盈、跟踪止损，比例设为 0 可关闭对应条件。每根日线都应调用 `triggered`，让空仓时的跟踪峰值重置。触发后需在策略中自行提交平仓指令。

## 如何读结果

- 以所选区间内的日线预热，默认市价单在下一根开盘成交，末日未执行的指令不计入成交。未指定下单数量时使用「默认股数」。期末持仓按最后收盘价计值。
- 买入持有从第二根开盘起按相同单边费率买入尽可能多的整股。价格按区间内拆股折算，双方均不计现金分红、滑点、交收等待、融券成本和各市场整手限制。与工作台账本对照时需先核对这些差异。
- 「固定对比」会在本页保留一份结果。修改策略或参数后再次运行，行情、初始资金和费率一致时显示第三条曲线。「导出记录」下载含参数、行情、权益及成交明细的 JSON。策略源码和密钥不会随报告导出。
- 数据源、实际起止日、拒单、短仓和无成交提示显示在结果区。历史行情使用工作台的[行情与凭据设置](local-web.md#行情与凭据)。Alpaca 历史 SIP 验证仅覆盖历史日线及公司行动。

## 运行边界

粘贴的源码会发送到当前工作台服务进行语法识别，只有主动回测才执行策略。行情由服务读取。独立进程清空环境变量、隔离网络和文件系统，以只读方式挂载运行库和指标组件，并通过 seccomp 限制系统调用。策略不会收到 Alpaca 密钥。只运行自己审阅过的代码，避免把账号、令牌和密码粘贴到编辑器。隔离措施无法保证第三方策略的交易逻辑或其输出可信。

单份源码上限 128 KiB，CSV 上限 5 MiB，最多 10,000 根日线和 20,000 笔成交。回测进程限时 32 秒，另有限制 CPU、内存与输出大小的措施。遇到超时可缩短日期范围或减少每根 K 线上的计算。

## 开源策略库

在工作台的「开源策略」分类可浏览官方 Backtrader、Freqtrade 社区策略和 LEAN 移植示例。编辑器侧栏的「开源策略库」支持搜索、打开以及批量导入到「我的 Python」；未兼容的策略只提供来源和原因，不会被导入。详细的来源、许可证、隔离验证及兼容性边界见 [开源策略目录](opensource-strategy-catalog.md)。
