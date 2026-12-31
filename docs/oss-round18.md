# 第十八批单股 Backtrader 策略

基线 `bc3a5df`。[分片 027](../tools/web/static/opensource-strategies-027.json) 一次合并四个来源的 18 个新规则。演示 1005 日、初始资金 100000，18 条全部成交，合计 1090 笔、39 次拒单。累计 526 个来源条目，排除 52 个，414 个有成交，60 个无成交。474 个可运行条目沿用三组合并口径，保守计 471 组，其中 411 组有演示成交。原生另计。

## 先筛选，再统一适配

[458 个仓库的固定版本和粗筛结果](oss-round18-screen.md)。GitHub 按星数搜索 README 含 backtrader 的 Python 项目，限定 MIT、Apache-2.0、GPL-3.0 或 BSD-3-Clause，排除已查作者、fork 和 6–8500 KiB 范围之外的仓库。云端浅克隆，不检出，不导入上游。查询和静态筛查 128.93 秒。每库最多取前 150 个含 Backtrader 导入的 Python 文件，跳过依赖目录和超过 180000 字节的文件。267 库解析到基类名含 Strategy 的 2053 处类定义。筛选直接买卖或目标调仓调用，剔除显式多标的、分时及文件内设置滑点或当日收盘成交等标记，仓库内按去除 Strategy 后的名称初步合并，得到 666 个待查名称。此步骤可能漏检、误报，不能推断许可或可运行性。

头部项目中 TabAh007 的 30 个名称混入框架示例，smoothAEON 的 18 个含订单类型测试，EarronYu 的 17 个涉及期货、重采样和多种执行路径。暂缓这些项目和要求成交量冲击、参与率及保护单的 QuantFlow。优先复核同用 Backtrader 次开市价单的三个新来源，并合入前期队列的 finbot。四个固定范围共 58 类，通过 18 类。其余 40 类包括缺必填参数 13、多资产 8、基准或重叠 6、依赖额外输入 5、订单或历史边界 4、周期或信号待复核 4。下方命令生成逐类路径、版本、哈希与分流原因。

## 许可和执行边界

- [leejh3224/bitrush](https://github.com/leejh3224/bitrush/tree/f24dd1d04ed6b6bfe9501eb7b10248db0c3a3ff9/backtest/strategies/)，이준형(Gompro)，[MIT](https://github.com/leejh3224/bitrush/blob/f24dd1d04ed6b6bfe9501eb7b10248db0c3a3ff9/LICENSE)，11 条。
- [primitvd/financial_benchmarking_simulation_strategies](https://github.com/primitvd/financial_benchmarking_simulation_strategies/tree/7c0b6c483d6fcb5fd2733bb2eea4e503816fbea2/)，David，[MIT](https://github.com/primitvd/financial_benchmarking_simulation_strategies/blob/7c0b6c483d6fcb5fd2733bb2eea4e503816fbea2/LICENSE)，4 条。
- [WasabiWang/dsl-quant-trading-hybrid](https://github.com/WasabiWang/dsl-quant-trading-hybrid/tree/aaa18e6e98790ce7b85278d1c69037138c07c46e/strategies/)，WasabiWang，[MIT](https://github.com/WasabiWang/dsl-quant-trading-hybrid/blob/aaa18e6e98790ce7b85278d1c69037138c07c46e/LICENSE)，2 条。
- [jerdaw/finbot](https://github.com/jerdaw/finbot/tree/4dfde2287a01574971f17367e7763a26c605719e/finbot/services/backtesting/strategies/)，Jeremy Dawson，[MIT](https://github.com/jerdaw/finbot/blob/4dfde2287a01574971f17367e7763a26c605719e/LICENSE)，1 条。

每条保留许可证正文、原作者、固定链接、源码及辅助文件哈希。以单股日线输入，收盘判断，次开市价，原版和移植对照统一现金与单边 0.05% 佣金，不复刻上游收益。未变更生产执行器、权限和费用接口。

- Bitrush 保留小数股，使用原权益比例和差额至少 5000 的限制。另有严格大于门槛的策略保留原判断。普通规则比例 20%，SRSI 为 95%。低资金可无成交。原 run.py 的 2% 滑点参数在原版回放保留，BackBroker 默认 slip_open 关闭，逐笔检查实际执行明细价格等于当日开盘。原 0.5% 佣金按工作台口径统一。RsiMacd 保留原布尔优先级，已有持仓也允许再调仓。部分原始指标遇恒价或单边序列可能除零。
- Benchmarking 用独立策略类的默认固定一股，允许持仓叠加和净空头，无借券成本模拟。PSAR 用昨日和今日两次指标分别对比今日价格，区别于已有 QT 的递推多头。唐奇安通道按穿越事件下单，区别于已有 Huo 的持续状态判断。Bitrush 的通道穿越仅空仓买、持仓清仓，此处为双向增减股数。Bitrush 的 RSI2 按长期 EMA 另一侧的 RSI 极端值退出，与已有短均线退出不同。
- Wasabi 仅复核独立策略类，未引入 DSL 资金池的滑点或仓位算法。网格跌破下轨首买 100 股，按最近成交价再跌逾 3% 补仓。趋势样本 7 笔成交、567 次拒单，保留原下单意图，不能据此推断高胜率。共振策略的 ATR 回撤仅在收盘判断。
- Finbot 按面板 20、50、200 参数及单股无出入金场景，现金除收盘价向下取整。演示中 39 次拒单均来自该策略。未调仓规避拒单。

## 验收

表中为成交数，括号内为拒单数。三组 768 日样本共 2242 笔成交、571 次拒单。

| 入口 | 演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|
| Bitrush_Aroon | 12 | 11 | 39 | 29 |
| Bitrush_Cci | 90 | 48 | 46 | 68 |
| Bitrush_DcBreakout | 148 | 51 | 48 | 71 |
| Bitrush_Kvo | 140 | 70 | 66 | 104 |
| Bitrush_KcBreakout | 54 | 13 | 25 | 21 |
| Bitrush_CRSI | 106 | 32 | 46 | 30 |
| Bitrush_SRSI | 16 | 15 | 37 | 27 |
| Bitrush_Rsi2 | 9 | 6 | 4 | 1 |
| Bitrush_RsiBollingerBands | 56 | 26 | 24 | 40 |
| Bitrush_RsiMacd | 76 | 51 | 41 | 56 |
| Bitrush_UltimateOscillator | 22 | 9 | 27 | 17 |
| Benchmarking_tryBollingerReversal | 95 | 122 | 142 | 119 |
| Benchmarking_tryDonchianChannel | 71 | 110 | 87 | 72 |
| Benchmarking_tryPSAR | 69 | 46 | 43 | 43 |
| Benchmarking_trySuperTrend | 39 | 10 | 40 | 22 |
| Wasabi_GridHighWinRateStrategy | 51 | 7 (567) | 88 | 22 |
| Wasabi_ResonanceStrategy | 22 | 11 | 11 | 7 |
| Finbot_DipBuySMA | 14 (39) | 12 (2) | 16 | 13 (2) |

静态生成 0.79 秒，Studio 验证 15.68 秒，全新隔离发布回放 103.56 秒，含 54 次全程和 108 次 257、513 日截断，比较每笔成交和逐日权益。检查结构和三行情方向签名，有限样本不能证明全部市场下独立。同等隔离下原版核对 15.15 秒。提取原始类和必要依赖，关掉日志及外部入口，禁用预加载。在交易分析器中读取逐日待成交委托，独立现金账本重建股数、次日价格、费用、拒单、空头天数和每日权益，对照 54 份完整输出。[委托记录](../tools/web/tests/cohort_orders.txt) 每行 ID、行情和 768 个有符号股数，空白表示零。

## 复现

B、P、W、F 依次为上列四份固定 Git 仓库，D 为私有临时目录。分流清单 SHA-256 为 `b46907b77b7a8aaeeca91311c486e9d5092d3e74e6747a07b27eeb6e60e3f07a`。在本提交使用基线静态副本和本批来源声明重新发布。

```sh
python tools/import_bt_cohort.py "$B" "$P" "$W" "$F" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive bc3a5df tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_bt_cohort.py "$B" "$P" "$W" "$F" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-027.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```

本轮冻结清单摘要 `d6e3ecc54526b2e3a814239d7da0b5d6f083144ba9346ca6caa4f89af9284183`。四槽共享、每阶段双路，工作池 152.86 秒，含启动与校验 156.72 秒。HTTP 18 次，最慢一路 22.29 秒。Chromium 实跑 10000 和 100000 两档共 36 次，最慢一路 90.86 秒。V2 使用独立临时 HTTPS 服务及认证拉取工作进程，108 场景，最慢一路 152.86 秒。逐阶段核对 18 个 ID 无遗漏无重复，标准档各 1090 笔。私有远端默认仍关闭。
