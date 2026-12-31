# 第八批日线事件与独立滑点研究

基于 f368a4cd252c885fa087a453e9c5c64ca64e911d。统一目录增加 4 条。当前 363 个来源，311 个可回测，269 个演示成交、42 个无成交、52 个排除。沿用历史代码和家族合并后 308 条独立规则，266 条演示成交，42 条无成交，距 1000 尚差 692。结构和三组有限行情不能证明全域互异。

## 公开目录

[FMZ 固定树](https://github.com/fmzquant/strategies/tree/7853bb2bf262c4567ac238d3552d97f0e50cb801) 1314 个明确署名且含 MPL-2.0 的脚本中，当前解析通过 144 个，上轮 139 个。新增支持上一事件取值、布尔续行和两个重置累加器的静态滚动求和。仅接受独立累加器及零起点、单位步长和固定窗口。上一事件值取触发前一日保存的最近事件，连续触发也只读历史。振荡指标左右窗口完整后才能确认枢轴。分形突破在三行情上与 Pine_Mwu4JMaQ 的成交日期及方向一致，去重拦截，未发布。Pine 存档 597 个中 47 个通过，本轮无增量。

[第 16 分片](../tools/web/static/opensource-strategies-016.json) 含逐文件 SHA-256、链接、MPL 通知、署名、周期说明及回放摘要。日线收盘决定目标一股，次日开盘成交，统一费用。平台 EMA 按完整窗口均值初始化，保留指标预热和日线适配差异。未声称复刻上游日内收益。每条均经隔离工作进程执行并在工作台 HTTP 返回 200。演示 1005 根合计 42 笔。三行情各 768 根，与 257、513 根截断的成交、权益共 24 组一致。独立逐日公式重算三行情共 12 条方向和日期序列，与摘要一致。所有完整回放零拒单。

| 规则 | 作者 | 交易映射 | 演示 | 趋势 | 周期 | 冲击 |
|---|---|---|---:|---:|---:|---:|
| KPLSwing | ceyhun | 前一次突破方向选择 20 日高低线，收盘穿越反向 | 12 | 9 | 37 | 23 |
| StochasticCMF | jawauntb | 随机指标交叉，10 日资金流分别限制开平仓 | 1 | 47 | 36 | 52 |
| RSICloudDivergence | tradethrills | RSI 背离与云带、EMA200 过滤，平多、平空都用上穿 | 27 | 19 | 8 | 8 |
| WMADivergence | tista | WMA14 常规和隐藏背离，右侧五日确认，原日期函数恒真 | 2 | 0 | 1 | 0 |

最后一条在合成行情仅一次成交，无法据此评判质量。

## Sidechair 成本实验

[固定 MIT 授权](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/LICENSE)，Copyright (c) 2026 Sidechair。先核对仓库许可哈希和策略授权范围，排除指标。67 个脚本各含非零滑点，37 个一跳、29 个两跳、1 个十跳。仅 34 个单向市价脚本通过研究回放，未进入可选目录，未改变引擎或公共评分。剩余 33 个首个阻塞包括订单或方向 12、账户设置 10、未支持选项 6、单位 2、成本声明 1、表达式或语法 2。25 个含价格退出，不能用收盘信号代替。

每个脚本显式读取起始资金、百分比费率、仓位及保证金。按信号收盘价折算整数股，下一根开盘买加卖减固定跳数乘以必填价格单位。本实验假设每跳 0.01，允许超出当日高低。保证金只影响可用抵押，未模拟上游强制平仓或交易所取整。研究者须自行确定标的最小跳动，不能把跳数当百分比。单次工作进程退出后设置销毁。另用窄幅行情和每跳 0.025 检查 1、2、10 跳及零滑点对照。未将十跳单元测试计为策略回放。

工作台 340 次成功回放，包含 34 个演示及三行情完整与截断版本。204 组前缀一致，三种合成行情逐笔按原始开盘价、仓位、费用重建每日权益。完整演示 1564 笔，ma25-stretch 无成交，合成行情 3274 笔，均零拒单。研究组内有 32 种结构指纹、31 组方向路径，另与公开目录比较。EMA、布林、均线金叉、RSI 和 DoubleSeven 等有结构或路径重合，不据此推算可新增数。表中列出各源和完整行情成交数，复现命令输出逐文件 SHA-256、成本、方向与成交权益摘要及重合线索。

| 来源 | 跳数 | 费率 % | 目标 % | 保证金 % | 演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [ema-9-21](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/named/ema-9-21/ema-9-21.pine) | 2 | 0.05 | 100 | 50 | 22 | 9 | 39 | 29 |
| [ma25-stretch](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/named/ma25-stretch/ma25-stretch.pine) | 2 | 0.05 | 100 | 50 | 0 | 0 | 6 | 6 |
| [one-percent](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/named/one-percent/one-percent.pine) | 2 | 0.05 | 100 | 50 | 150 | 129 | 96 | 176 |
| [turtle](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/named/turtle/turtle.pine) | 2 | 0.05 | 100 | 50 | 16 | 13 | 37 | 27 |
| [200-day-trend-filter-spy](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/200-day-trend-filter-spy/200-day-trend-filter-spy.pine) | 1 | 0.02 | 95 | 100 | 20 | 21 | 15 | 21 |
| [adx-di-trend](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/adx-di-trend/adx-di-trend.pine) | 2 | 0.05 | 100 | 50 | 30 | 21 | 41 | 43 |
| [aroon-25-cross](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/aroon-25-cross/aroon-25-cross.pine) | 2 | 0.05 | 100 | 50 | 10 | 9 | 39 | 25 |
| [bollinger-band-reversion-iwm](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/bollinger-band-reversion-iwm/bollinger-band-reversion-iwm.pine) | 1 | 0.02 | 95 | 100 | 11 | 12 | 38 | 26 |
| [bollinger-mean-reversion-five-markets](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/bollinger-mean-reversion-five-markets/bollinger-mean-reversion-five-markets.pine) | 1 | 0.02 | 95 | 100 | 11 | 12 | 38 | 26 |
| [bollinger-squeeze-breakout-qqq](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/bollinger-squeeze-breakout-qqq/bollinger-squeeze-breakout-qqq.pine) | 1 | 0.02 | 95 | 100 | 2 | 4 | 2 | 2 |
| [buy-the-dip-3-day-losing-streak-backtest](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/buy-the-dip-3-day-losing-streak-backtest/buy-the-dip-3-day-losing-streak-backtest.pine) | 1 | 0.01 | 100 | 50 | 177 | 90 | 115 | 102 |
| [cci-100](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/cci-100/cci-100.pine) | 2 | 0.05 | 100 | 50 | 32 | 15 | 39 | 33 |
| [chandelier-trend-breakout-xle](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/chandelier-trend-breakout-xle/chandelier-trend-breakout-xle.pine) | 1 | 0.02 | 95 | 100 | 22 | 11 | 13 | 10 |
| [connors-rsi](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/connors-rsi/connors-rsi.pine) | 2 | 0.05 | 100 | 50 | 37 | 8 | 8 | 0 |
| [double-seven-mean-reversion-spy](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/double-seven-mean-reversion-spy/double-seven-mean-reversion-spy.pine) | 1 | 0.02 | 95 | 100 | 71 | 8 | 10 | 6 |
| [ema-20-50](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/ema-20-50/ema-20-50.pine) | 2 | 0.05 | 100 | 50 | 10 | 7 | 29 | 17 |
| [golden-cross-50-200-qqq](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/golden-cross-50-200-qqq/golden-cross-50-200-qqq.pine) | 1 | 0.02 | 95 | 100 | 9 | 6 | 3 | 3 |
| [golden-cross-spy-backtest](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/golden-cross-spy-backtest/golden-cross-spy-backtest.pine) | 1 | 0.01 | 100 | 50 | 9 | 6 | 3 | 3 |
| [heikin-ashi-trend](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/heikin-ashi-trend/heikin-ashi-trend.pine) | 2 | 0.05 | 100 | 50 | 148 | 143 | 86 | 172 |
| [ibs-reversal](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/ibs-reversal/ibs-reversal.pine) | 2 | 0.05 | 100 | 50 | 107 | 89 | 79 | 117 |
| [ichimoku-cloud](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/ichimoku-cloud/ichimoku-cloud.pine) | 2 | 0.05 | 100 | 50 | 32 | 23 | 37 | 31 |
| [keltner-breakout](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/keltner-breakout/keltner-breakout.pine) | 2 | 0.05 | 100 | 50 | 26 | 11 | 33 | 19 |
| [macd-signal-cross-msft](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/macd-signal-cross-msft/macd-signal-cross-msft.pine) | 1 | 0.02 | 95 | 100 | 94 | 41 | 37 | 43 |
| [momentum-12-month](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/momentum-12-month/momentum-12-month.pine) | 2 | 0.05 | 100 | 50 | 9 | 7 | 5 | 4 |
| [obv-trend](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/obv-trend/obv-trend.pine) | 2 | 0.05 | 100 | 50 | 124 | 58 | 68 | 54 |
| [rsi-14-oversold-overbought-jpm](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/rsi-14-oversold-overbought-jpm/rsi-14-oversold-overbought-jpm.pine) | 1 | 0.02 | 95 | 100 | 11 | 8 | 20 | 10 |
| [rsi-2-mean-reversion-spy](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/rsi-2-mean-reversion-spy/rsi-2-mean-reversion-spy.pine) | 1 | 0.02 | 95 | 100 | 73 | 12 | 11 | 4 |
| [rsi-2-strategy-backtest](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/rsi-2-strategy-backtest/rsi-2-strategy-backtest.pine) | 1 | 0.01 | 100 | 50 | 73 | 12 | 11 | 4 |
| [sell-in-may-halloween-spy](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/sell-in-may-halloween-spy/sell-in-may-halloween-spy.pine) | 1 | 0.02 | 95 | 100 | 7 | 5 | 5 | 5 |
| [stochastic-20-80](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/stochastic-20-80/stochastic-20-80.pine) | 2 | 0.05 | 100 | 50 | 11 | 10 | 40 | 26 |
| [supertrend](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/supertrend/supertrend.pine) | 2 | 0.05 | 100 | 50 | 40 | 11 | 39 | 21 |
| [ten-month-sma](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/ten-month-sma/ten-month-sma.pine) | 2 | 0.05 | 100 | 50 | 18 | 29 | 15 | 25 |
| [turnaround-tuesday](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/turnaround-tuesday/turnaround-tuesday.pine) | 2 | 0.05 | 100 | 50 | 141 | 92 | 79 | 102 |
| [williams-r](https://github.com/sidechairhq/pine-strategies-backtested/blob/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb/studies/williams-r/williams-r.pine) | 2 | 0.05 | 100 | 50 | 11 | 6 | 6 | 2 |

另核查 [Jason Gin 的 MIT 仓库](https://github.com/jasgin/backtrader-backtests/tree/773f8cc476184acce3fed9347720a65715ca29f0)。两个策略已按同一提交收录为 Community_BBADX、Community_StochasticSR，本轮不重复计数。

## 复现

在 Linux 的 Bubblewrap 和 seccomp 隔离环境中，使用与第七批相同的固定源码库和上述 Sidechair 版本。所有外部脚本只读静态文本，执行代码为封闭图适配器。回放使用临时回环 HTTP 服务。

```sh
python tools/scan_pine_subset.py "$PYNE" "$FMZ" /tmp/inventory8.json --history "$ARCHIVE" --candidates /tmp/batch8.json
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE"
python tools/validate_bulk_strategy_catalog.py validate /tmp/batch8.json --workers 2 --results /tmp/demo8.jsonl
python tools/verify_causal_ports.py /tmp/demo8.jsonl
python tools/verify_fmz_http.py --history
python tools/sidechair_research.py "$SIDECHAIR" /tmp/costs8.json --tick-size 0.01
python -m unittest discover -s tests -v
python -m unittest discover -s tools/web/tests -v
```
