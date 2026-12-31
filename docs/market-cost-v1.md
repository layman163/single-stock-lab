# 单股次日开盘研究原型 market-cost-v1

建议先保留离线验证。基线 a170c67，目录新增 **0**。只用日线合成数据，初始现金 100000，按收盘市值记账，末日不强平。研究 CLI 没有接入网站、账户、生产撮合或远端协议。

## 覆盖与决策

[第 21 批候选表](oss-round21-screen.md) 的 25 + 12 个保留项中，默认规则验证了 3 个。magic-alt 的 BollingerStrategy、DonchianStrategy 和 QuantP 的 ResonanceStrategy。再从原排除项中恢复审查一个 MultiFactorSelectionStrategy，原分类为多标的或模型依赖，但[注册表](https://github.com/magic-alt/stock/blob/c58679562aba64613efe06d6015de0be0d234a44/src/strategies/backtrader_registry.py#L534)明确 multi_symbol=False，类只用本股 OHLCV。共计 4 个研究样本，未做上线独立性验收。其余 23 个 magic-alt 保留项未经逐条验证。QuantP 另 11 个保留项继承 BaseStrategy，默认买入路径请求保护单，暂不纳入。不能把 37 当作可发布数。

- [magic-alt 执行器](https://github.com/magic-alt/stock/blob/c58679562aba64613efe06d6015de0be0d234a44/src/backtest/engine.py#L376) 取 run_strategy 默认 commission=0.001。[cn_stock 插件](https://github.com/magic-alt/stock/blob/c58679562aba64613efe06d6015de0be0d234a44/src/bt_plugins/fees_cn.py) 的 percabs=False 使实际佣金率为 0.00001，最低 0，卖出加 0.0005。cn_lot100 先用收盘价乘 1.0006 估算可买股数，向下取整手。显式股数绕过 sizer。Donchian 为前 20 日高点突破加 ATR 扩张、前 10 日低点退出。布林下轨加 RSI 超卖入场，中轨退出。多因子用动量、波动、均线距离和量比滚动标准化，按 2% 权益与两倍 ATR 算整手，下限一手。
- [QuantP 执行器](https://github.com/wzp0514/quantp-public/blob/14d936e12bfc232db6fa2d8864a2f374c55ae6bc/backtest/engine/bt_runner.py#L324) 使用默认空 symbol 与 asset_type 分支，佣金 0.00025，最低 5，双向过户费 0.00001，卖出加 0.0005。未验证 ETF 等分支。[ResonanceStrategy](https://github.com/wzp0514/quantp-public/blob/14d936e12bfc232db6fa2d8864a2f374c55ae6bc/backtest/strategies/experimental/resonance.py) 直接继承 bt.Strategy，使用均线交叉、RSI、放量、60 日状态过滤和显式现金除收盘价取整，未强加整手或额外约束。原版以信号日收盘为基准，收盘跌幅超过 5% 或信号减弱才提交市价退出。没有盘中止损成交。
- QuantP MeanRevertStrategy 默认路径在 buy 返回时读取尚未成交的 executed.size，实测尝试 Stop 数量 0。原型在请求处拒绝，未推断有有效保护成交。仅在单独的 quant_diagnostic 测试显式设 stop_loss_pct=0、保留 A 股检查，用来核对费用与资金拒单。诊断不代表默认策略，未验证所有涨跌停和 T+1 分支。
- 两者均由 Backtrader 按开盘买加卖减 0.001，在当日高低裁剪。买单先按信号收盘检查现金，再按实际成交价检查。仅支持单股、只做多、每日最多一个市价请求。拒绝保护、限价、盘中执行及负持仓。边界脚本含显式部分退出，没有部分成交模型。

## 实测

每格为成交 / 资金拒单。三组各 768 根，不合并截断回放的重复成交。

|样本|趋势|周期|冲击|
|---|---:|---:|---:|
|Donchian|13 / 0|33 / 0|25 / 0|
|Bollinger|8 / 0|26 / 0|18 / 1|
|MultiFactorSelection|41 / 0|37 / 0|27 / 0|
|Resonance|2 / 1|4 / 3|2 / 3|
|MeanRevert 仅诊断|10 / 2|20 / 34|18 / 30|

四条默认规则合计 236 次成交、8 次拒单。两套边界脚本各 7 成交、2 拒单。101 开盘买入裁到 101.01，103 开盘卖出裁到 102.99。magic-alt 自动 900 股，买费 0.90909，卖费 47.27241。QuantP 明确指定 100 股，买费 5.10101，卖费 10.25249。另测 960 股跳空至 115 资金不足、900 股前收 115 预检失败即使次开回落到 90、显式 137 股买入和 37 股退出。

每条均核对收盘买卖意图、提交数量、次日状态、成交量价、总费、持股、现金与逐日权益。验证 17 条完整轨迹、34 条截断轨迹，另单独检查默认 Stop 阻断。策略截到 257、513，边界截到 4、7，同时核对各自完整前缀。数值绝对容差 1e-8，最大权益差 1.17e-10 以内，方向、股数、日期和状态精确相同。不能据有限样本推断任意行情、费率组合、日历或公司行动的等价性。

## 复现

在已有 Studio Linux 验证环境使用 CPython 3.12.14、Backtrader 1.9.78.123、pandas 3.1.2、NumPy 2.6.0。A、B 为含上述固定提交的本地 Git 库，运行阶段不依赖网络，不安装或导入上游项目。只把核定源文件传入原有 Bubblewrap / seccomp 隔离进程。在隔离器内执行原费用、仓位、约束及策略类和原引擎设置与运行语句。magic-alt 用 engine.py 第 376–402、506 行，QuantP 用 bt_runner.py 第 30–224、324–363、374、395 行。注入合成数据和观察器，省略数据抓取、绘图、日志落盘和绩效分析器，未调用上游完整应用。独立模型仅使用标准库。CI 回归固定结果和前缀，重跑上游需执行以下命令。

~~~sh
D=$(mktemp -d)
python tools/verify_market_cost.py "$A" "$B" "$D/report.json"
python -m unittest discover -s tests -p test_market_cost.py
~~~

报告含输入原值、配置、固定源路径及逐文件 SHA-256、两套每日账本。拒绝覆盖已有输出。摘要按键排序、紧凑 JSON 的 SHA-256，snapshot 覆盖 config，evidence 覆盖去掉自身字段的报告。两次新进程运行 5.33 和 6.86 秒，输出字节一致。

- snapshot `3662c95ff8039c44e78ea7e2f9112471e41e84b0883dc3936bd786617dcf2f48`
- evidence `115f02cceff5166ecf63024a1942a92097ec6f8e5bf72709125ad03eeba84a49`

## 上游通知

[magic-alt MIT](https://github.com/magic-alt/stock/blob/c58679562aba64613efe06d6015de0be0d234a44/LICENSE) 与 [QuantP MIT](https://github.com/wzp0514/quantp-public/blob/14d936e12bfc232db6fa2d8864a2f374c55ae6bc/LICENSE) 规则改为独立逐日计算。

~~~text
MIT License

Copyright (c) 2026 magic-alt
Copyright (c) 2025-2026 QuantP Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
~~~
