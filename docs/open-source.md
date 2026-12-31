# 开源组件的分工

图表、统计和标准技术指标可以复用成熟库。策略的目标仓位、行情口径和成交规则决定回测的含义，切换实现时需要分别核对。

| 环节 | 项目中的实现 | 验证重点 |
| --- | --- | --- |
| 曲线、K 线、信号色带 | [Apache ECharts](https://echarts.apache.org/en/feature.html) 的折线、蜡烛图、热力图和联动缩放 | 每列与同一交易所时间的收盘判断对齐，屏幕宽度只影响显示 |
| 区间相关性 | [simple-statistics 的 sampleCorrelation](https://simple-statistics.github.io/docs/#samplecorrelation) | 项目决定[方向、强度和缺失值的定义](web-strategies.md#色带与相关性)，库计算相关系数 |
| [策略编辑器](strategy-editor.md) | [Backtrader](https://www.backtrader.com/docu/) 原生策略、指标和撮合 | 从区间首根预热，市价单通常下根开盘执行，收盘计算权益，只计算价格收益 |
| 技术指标 | 可选 [TA-Lib](https://ta-lib.org/functions/) 和 [Python 接口](https://github.com/TA-Lib/ta-lib-python) | 复用均线、MACD、RSI、布林带及区间极值，保留阈值、前一窗口和预热规则 |
| 交易时间 | [pandas_market_calendars](https://pandas-market-calendars.readthedocs.io/en/latest/) 与 [exchange_calendars](https://github.com/gerrymanoim/exchange_calendars) | 日历可检查交易时段和休市日。单只股票缺失的 K 线仍需结合停牌与供应商覆盖判断 |
| 组合、成交与账本 | 项目规则及逐笔账本，命令行另有 [LumiBot 复核](lumibot.md) | 固定信号，核对成交时间、整股数量、手续费、可用现金、交收、拆股、股息应收和到账日 |

## 如何对照两套指标

安装方式见[本地部署指南](local-web.md#离线看图与可选指标库)。网页的「回测指标计算」默认使用内置实现。选择 TA-Lib 会作用于日线和分钟回测中的均线、双均线、MACD、通道突破、RSI、布林带、趋势回调及其组合成员和参考行。其余规则、行情监控维持原算法。参数和实现记录在 `summary.json` 的 `strategy_params`、`indicators` 和 `libraries` 中。

用相同的 DEMO 合成行情、默认参数、基准费率与 10,000 初始资金比较上述七个策略。以下结果来自 TA-Lib 0.8.4 和 NumPy 2.5.1，供复核切换行为。

| 回测起止日 | 可见日线 | 观察结果 |
| --- | ---: | --- |
| 2021-12-31 至 2024-12-31 | 754 | 使用起点前的历史预热。七个策略逐根方向、逐笔成交和权益曲线全部相同 |
| 2021-01-04 至 2024-12-31 | 1,005 | 从第一根开始。MACD 在 2021-02-25 的判断不同，TA-Lib 在 2 月 26 日卖出，内置版在 3 月 1 日卖出。两者总成交笔数都是 96，权益曲线不同 |

因此比较实现时要保留相同的起点前历史，同时核对每根信号与每笔成交。MACD 的初始化差异见[计算约定](method.md#指标实现)。该例只检验算法，不用于选择投资策略。

## 股价与公司行动

行情客户端、数据供应商和价格处理分别影响结果。网页图上显示回测行情的开高低收。技术指标依规则使用截至该根收盘已知的含息序列或量价数据。拆股和分红必须与价格采用一致的口径，分钟数据只在除权除息日的第一根计入当日事件。账户另按支付日跟踪现金。测试使用 pandas 从图表的价格和事件独立复算合成日线的含息指数。

目前保留[已有行情来源](local-web.md#行情与凭据)。以下是可选的核对路径，均未接入默认请求，也不会收到用户数据。

- 美股可以将 Alpaca 的[历史行情客户端](https://alpaca.markets/sdks/python/api_reference/data/stock/historical.html)与[公司行动客户端](https://alpaca.markets/sdks/python/api_reference/data/corporate_actions.html)一起对照。保持 IEX 或 SIP、未复权设置、时区和常规交易时段一致。换用同一供应商的 SDK 只能验证接入和解析逻辑。
- 沪深和港股可以用 [AKShare 股票行情接口](https://github.com/akfamily/akshare/blob/main/docs/data/stock/stock_quote.md)的未复权历史数据交叉核对。先确认底层供应商是否独立，再核对成交量单位、停牌日、除权日与派息日。已复权价格不能叠加同一笔公司行动。
- 迁移前可在一只包含拆股和分红的样本上按交易所当地时间合并两份数据。先列出缺失或重复记录，再比较 OHLCV、事件、含息序列、收盘信号、订单与每日现金。对不上时从最早分歧向后排查。

## 随库文件

前端离线加载随仓库提供的发行文件。升级时核对上游发行包、许可证和文件摘要，并同步更新 [发布检查](../tools/check_public.py) 中的 SHA-256。第三方发行文件必须与已核对的上游版本逐字节一致。

| 上游包 | 文件 | 许可与声明 |
| --- | --- | --- |
| [echarts 6.1.0](https://www.npmjs.com/package/echarts/v/6.1.0) | `dist/echarts.min.js` | [Apache-2.0](../tools/web/static/vendor/echarts/LICENSE)、[NOTICE](../tools/web/static/vendor/echarts/NOTICE)、[D3](../tools/web/static/vendor/echarts/licenses/LICENSE-d3) |
| [simple-statistics 7.8.7](https://www.npmjs.com/package/simple-statistics/v/7.8.7) | `dist/simple-statistics.min.js` | [ISC](../tools/web/static/vendor/simple-statistics/LICENSE) |
| [CodeMirror 5.65.20](https://www.npmjs.com/package/codemirror/v/5.65.20) | 核心、Python 高亮、show-hint 和样式 | [MIT](../tools/web/static/vendor/codemirror/LICENSE) |


[开源策略目录](opensource-strategy-catalog.md)：来源清单、许可证、兼容性状态和批量导入方式。
