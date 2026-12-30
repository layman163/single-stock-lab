# 本地特征库与美股夜盘

在电脑上打开工作台的「特征库」。输入证券代码后，点「读取本地」可以离线查看已经保存的结果。点「立即更新」会按股票所属市场查询行情、财报和新闻，同时更新共享市场数据。勾选「自动更新」后，工作台会保存该股票的设置。可以关闭浏览器，电脑和服务要保持运行。取消勾选会停止后续定时更新，已经开始的任务会继续，历史文件保留。

常用入口（按实际端口替换链接中的 8765）

- [AAPL 隔夜行情](http://127.0.0.1:8765/?ticker=AAPL&view=features&table=overnight)
- [沪市日线特征](http://127.0.0.1:8765/?ticker=600519&view=features&table=daily)
- [港股财务摘要](http://127.0.0.1:8765/?ticker=00700&view=features&table=hk_reports)
- [只用本地历史做日线回测](http://127.0.0.1:8765/?ticker=AAPL&offline=1&rules=hold,ma200)

## 启动与更新

在项目目录安装或更新 `.[web]` 依赖。Windows 下如果原版监控在运行，可以另开本机回测和特征库，不启动第二份监控。

```powershell
.\.venv\Scripts\python.exe -I -X utf8 tools/web/server.py --port 8766 --backtest-only --restore-paper
```

`--restore-paper` 仅在本次启动时使用现有 Windows 加密备份连接 Alpaca 行情。也可省略该参数，从工作台手动连接。若不连接，仍可查本机数据。不要同时运行两个会写同一个特征库的新版服务。局域网模式下特征库管理仅在电脑本机开放。

- 本机普通股票代码回测成功后会在后台按需检查数据。离线回测、导入 CSV 和合成数据不会触发在线特征更新。定时更新单独运行。
- 默认每 15 分钟检查一次美股延长时段和本地导入目录，每小时检查美股新闻，每 3 小时检查日线、亚洲公告和报价样本，每 6 小时检查行业 ETF，每 12 小时检查财报和宏观数据。多个代码依次执行，限流和网络延迟会影响实际到达时间。
- 「仅读取本地日线」从原始价格、拆并股和股息记录恢复回测输入。使用同一套模拟账本。此选项适用于不需要外部基准的普通日线策略。分钟回测和监控的原有时段及交易规则不变。新特征供研究读取，未自动改变交易信号。
- 最新数据不等于完整数据。工作台显示各表记录数、范围和更新时间，窗口显示最近 300 条。导出 CSV 覆盖所选行情源或时段的全部本地记录。空值表示缺失、不可比或预热窗口不足。
- 沪深股票约每 15 分钟抓取一次腾讯财经五档快照，保留源时间和原始数量单位，按源时间去重。未取得有效双边报价时保留旧数据。快照无法还原完整委托流。

## 美股时段

以纽约当地时间和 NYSE 日历确定交易日，支持夏令时和提前收市。只入库已经结束且经过至少 15 分钟零 5 秒延迟的 5 分钟 K 线。按数据源实际返回的时间保存。不补零、不模拟成交。最新一天的时段统计可能只有部分数据。

| 时段 | 处理方式 |
| --- | --- |
| 隔夜 | BOATS 从前一自然日 20:00 至交易日 04:00 前。SIP 仅接收 21:00 至次日 04:00 前真实返回的隔夜记录。周日晚上归入周一，次日休市则跳过。 |
| 盘前 | 04:00 至常规开盘前，使用当前 SIP 或 IEX 行情源。 |
| 常规 | 现有回测和监控按交易所日历处理。 |
| 盘后 | 常规收市至 20:00 前。 |

[Alpaca 历史 K 线](https://docs.alpaca.markets/us/reference/stockbarsingle-1)的隔夜 ATS 使用 `feed=boats`。参见 [24/5 时段说明](https://docs.alpaca.markets/us/docs/245-trading-for-trading-api) 和 [NMS 与 ATS 的区别](https://docs.alpaca.markets/us/docs/nms-exchanges-235-overnight-dec-6-2026)。两条行情流按来源分开，不能把同一时段的两路成交量直接相加。首次查询取近 31 天，点「补取近一年」可以按月向前分段补取。后续保留一小时重叠区间，以来源和 UTC 时间去重。「分时段统计」给出每个交易日、每个来源各时段的开高低收、成交量和实际根数。

## 指标与局限

| 特征 | 已接入的计算和数据 |
| --- | --- |
| 价格和时序 | 日涨跌、含息日收益、20 日动量、5 日反转、收盘突破此前 20 日最高价、20 日均线。价格与成交量按截至当日的拆股倍数调整。 |
| 成交量和量价 | 相对前 20 日均量、成交量标准分、放量与缩量、量价变化率相关、5 日价量方向差。量比至少 1.5 记为 1，至多 0.5 记为 −1。 |
| 波动率 | 近 20 个收盘收益率的样本标准差乘 √252。下行偏差将正收益置零，按同一窗口取均方根后年化。 |
| 流动性和微观结构 | 有 VWAP 时估计成交额，按百万计的成交额归一化绝对回报后取 20 日均值。美股最优档价差、数量失衡、报价变化产生的订单流失衡估计。报价和成交仅取每次采集对应的最后一个常规交易日各最多 200 条。完整历史委托、撤单和逐笔主动方向需要另有权限的数据源。 |
| 基本面 | 美股用 [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) 的 10-K、10-Q。A 股用东方财富业绩公告。按累计月数匹配上年同期，计算累计利润同比、滚动利润和滚动基本每股收益。市盈率用正的滚动每股收益估算，滚动 ROE 用期初期末平均股东权益估算。A 股另存披露的加权 ROE。仅有日期的财报在披露日后的交易日进入估值。港股摘要缺原始披露时间，独立存储，以实际获取时间记为可用。 |
| 横截面和关联 | 同市场已入库且有足够历史的股票按 20 日表现排名，以样本均值作对照。另有 9 只行业 ETF 的独立排名、相对 SPY 的强度和 60 日相关性。样本池不等于历史全市场成分。供应链边及累计关联方数来自本地核实材料。 |
| 文本 | [Alpaca 新闻](https://docs.alpaca.markets/us/reference/news-3)首次取最近 14 天，后续按更新时间增量获取正文或摘要。东方财富沪深、港股公告每次取最近 50 条标题。中英文词典打分和主题计数覆盖业绩、资本分配、并购、供应链、风险、产品。单股最近 256 条文本以 TF-IDF 和 LSA 提取最多 16 维语义向量，拟合后可用，只在同一版内比较。 |
| 宏观 | [FRED](https://fred.stlouisfed.org/) 的 DGS10、DEXCHUS、FEDFUNDS、CPIAUCSL、VIXCLS 和 USREC。原始值、变化、CPI 同比及衰退月份。首次下载只代表当时可见的最新修订版，后续记录新值和修订。不要用观测日代替发布日期。 |

## 存储与读取

`data/feature_lab/<表名>/s-<代码>.parquet` 保存单股表，共享表使用 `shared.parquet`。文件通过 DuckDB 读写，写入临时文件并核对行数后替换。各表独立发布，采集失败保留此前成功的版本。目录由 Git 忽略。不要把行情、新闻或凭据提交到代码库。

在项目根目录执行以下 Python 代码，直接读取美股某一路隔夜数据。

```python
import duckdb

with duckdb.connect() as db:
    bars = db.execute("""
        SELECT day, time_ny, open, high, low, close, volume, source
        FROM read_parquet('data/feature_lab/overnight/s-AAPL.parquet')
        WHERE source = 'Alpaca BOATS'
        ORDER BY start_utc
    """).df()
```

表内的 `available_utc` 表示数据的可用时间边界，`fetched_utc` 为实际采集时间。研究时可通过 `feature_lab.store.Store.records(..., until=带时区的时间)` 过滤可用时间。历史价格和财报不保证保留供应商所有历史修订版本。要求严格复现在某日实际采集到的数值时，还需按采集时间过滤并保存当时的完整版本。

## 本地补充数据

将 UTF-8 CSV 放入 `data/feature_lab/inbox/`，文件名的股票代码使用工作台规范代码。点「导入本地补充数据」，或为该股票开启自动更新。文件只在电脑上解析。以下是列名及约定。

| 文件名示例 | 表头与含义 |
| --- | --- |
| `depth-AAPL.csv` | `time_ny,level,bid,bid_size,ask,ask_size`。美股纽约时间，每个时点至少两档，档位从 1 递增，数量按股。估计扫入千股相对卖一的冲击基点，深度不足则留空。 |
| `relations-AAPL.csv` | `disclosed,counterparty,role,source`。披露日期、关联方、相对当前公司的 supplier 或 customer、可核查来源。 |
| `news-HK00700.csv` | `available_utc,article_id,headline,body,source`。UTC 时间形如 `2026-02-03T08:30:00Z`，编号在股票内唯一。 |
| `financials-HK00700.csv` | `disclosed,period_start,period_end,income,eps,equity,source`。同一股票完整的累计财报序列，金额和 EPS 须与股价币种一致。该文件作为此股票财报与估值的优先输入，需保留完整历史。 |

请使用有权保存和分析的数据。没有授权的多档或供应链数据时，相关表保持为空。

## 图表组件

特征库从本机加载 [Apache ECharts 6.1.0](https://www.npmjs.com/package/echarts/v/6.1.0) 的 `dist/echarts.min.js`。随附[许可证](../tools/web/static/vendor/echarts/LICENSE)、[版权声明](../tools/web/static/vendor/echarts/NOTICE)和 [D3 许可](../tools/web/static/vendor/echarts/licenses/LICENSE-d3)。
