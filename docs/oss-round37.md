# 第三十七批 · 按原版账户逐笔算股

基线 [702d9fb](https://github.com/layman163/single-stock-lab/commit/702d9fbe9f8620e887cd519d136cddd89cd20993)。[分片 046](../tools/web/static/opensource-strategies-046.json) 新增 20 条，13 条演示成交，7 条仅探针成交。724 条记录中 587 条演示成交，85 条演示无成交，52 条排除。共 672 条可回测，扣除既有三组重复后 669 组，距 1,000 组还差 331 组。

**风险**　每次只用部分现金仍可累积较高仓位。Gowda 随机快慢线在趋势行情最低权益约 50,328，初资 10 万。三情景中，布林与资金流共振最低约 51,471，成交量加权回归约 60,553。强弱跳变仅冲击行情触发，强弱与随机同步回穿三行情总计 5 笔。上述样本不能证明可投资性。两个预算的演示和三行情均无拒单或非正权益，其他输入仍可能因跳空、现金不足而拒单。每条在详情和 Studio 展示实测笔数、拒单、最低权益、样本限制和成本差异。

## 筛选

1. 复用前两轮缓存，按 Git 对象逐个读出除 Saraid10 外的 362 个事件方法。对类名与方法体按优先顺序分组，含盘中或风控关键词 54、模型或跨资产等 41、资金和数量 47、持仓状态或事件 75、其余信号或目标 145。分组仅用于排序，包含抽象类、辅助方法和重复入口。
2. 从中选出 Harshith Gowda 的 11 个事件类及 Atom3798 的 7 个候选。后者在[原引擎卖出分支](https://github.com/Atom3798/Neural-Stock-Trader/blob/40775f0ebc57691dfe1bd11501bbe99c1c914833/src/backtesting/backtest_engine.py#L107-L139)保留非空 position，忽略后续买入并在终点再次结算。Momentum 原版卖出对照失败后，整个来源退出，未用修正后的自拟逻辑替代。
3. 新增 41 棵固定树做入口筛选，23 库 120 个函数命中。另按事件方法查到 Rohith 的 13 个策略。两库共 24 条完成原引擎对照，Rohith 的窄带、跳空、年高整理在三情景全无成交，Gowda 振幅放量突破仅一笔，剔除四条。未调参数、仓位或费用。未复核入口不计入。
4. 用三行情成交日期和方向联合签名对照既有探针，结合开平条件与持仓状态复核。Rohith 的 20 日突破同时使用原入价减两倍当日真幅均值的收盘退出。Gowda 则要求高低价越界 2% 且超过前期均量两倍，分批进退。Gowda 的 MACD 可连续分批，卖出数量按余额重算，非简单的信号翻转全平。历史缺签名条目和未触发路径仍可能漏判。

## 执行口径

[构建器](../tools/import_daily37.py) 固定提交、作者、许可哈希、策略类行号及各依赖原文件 SHA-256。代码带完整 MIT 通知和修改说明。[隔离对照器](../tools/verify_daily37.py) 仅在 Bubblewrap、seccomp 和原资源限制内载入上游，实际运行两个 BacktestEngine、指标与组合类。按日记录原版信号、委托、成交价格、费用、下单前盯市权益和终值。逐日移植仅接收已到达的日线，并在本地策略内部维护独立的原收盘账户。

- [Rohith · MIT](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/LICENSE) 共 10 条。[原组合](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/backtesting_engine.py#L49-L233) 传入与平台相同初资，按可用现金的 10% 至 20% 和收盘价向下折股，单边佣金 3 基点，不叠加仓位。保留无下跌时强弱值为零的实现。退出阈值取原版入价，跟踪阈值更新至当日最高价后仍以当日收盘判断。无盘中止损成交假设。
- [Harshith Gowda · MIT](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/LICENSE) 共 10 条。[原组合](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/backtesting/backtesting_engine.py#L34-L142) 买卖均按剩余现金 10% 除以收盘价取整，可连续加减仓。收盘价按方向加减 5 基点滑点，佣金 10 基点。卖出股数取请求量与持仓较小者，源佣金仍按请求量计算。保留此差异，回归测试覆盖超出持仓的请求。
- 平台按原账户逐日委托量下次开盘市价单，单边 0.05%，不另模拟滑点，拒单不补发，卖出仅限实际持仓。原账本计算信号和股数，平台独立记录真实模拟成交与费用。两套现金、仓位和收益可能长期不同。未改变共享撮合或历史数据。

## 成交 / 拒单

两档演示和初资 10 万的三种合成行情。链接直达固定版本策略类。

| 原文件 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Rohith_RMomentumExplosion](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L66-L124) | 12/0 | 12/0 | 11/0 | 39/0 | 27/0 |
| [Rohith_RMeanReversionMadness](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L127-L185) | 0/0 | 0/0 | 8/0 | 2/0 | 14/0 |
| [Rohith_RVolatilityBreakout](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L188-L265) | 18/0 | 18/0 | 9/0 | 37/0 | 25/0 |
| [Rohith_RSuperTrendFollower](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L268-L353) | 36/0 | 36/0 | 15/0 | 26/0 | 30/0 |
| [Rohith_RTripleMomentumRocket](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L492-L585) | 56/0 | 56/0 | 25/0 | 39/0 | 33/0 |
| [Rohith_RReversalHunter](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L588-L680) | 0/0 | 0/0 | 6/0 | 18/0 | 6/0 |
| [Rohith_RVolumeExplosion](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L683-L757) | 0/0 | 0/0 | 2/0 | 6/0 | 0/0 |
| [Rohith_RMovingAverageRainbow](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L760-L826) | 40/0 | 40/0 | 20/0 | 16/0 | 8/0 |
| [Rohith_RTrendSurfingExtreme](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L829-L905) | 46/0 | 46/0 | 39/0 | 34/0 | 49/0 |
| [Rohith_RSwingScalper](https://github.com/RohithDevarshetty/devtools/blob/d5aea9cd74c3b777dbda83efce51a42655eceb41/trading_strategies.py#L986-L1057) | 62/0 | 62/0 | 38/0 | 8/0 | 46/0 |
| [Gowda_hBreakout](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/advanced_strategies.py#L11-L61) | 0/0 | 0/0 | 1/0 | 6/0 | 0/0 |
| [Gowda_hMeanReversionBollinger](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/advanced_strategies.py#L63-L123) | 34/0 | 34/0 | 77/0 | 126/0 | 57/0 |
| [Gowda_hTrendFollowing](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/advanced_strategies.py#L125-L190) | 5/0 | 6/0 | 2/0 | 10/0 | 11/0 |
| [Gowda_hMomentumReversal](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/advanced_strategies.py#L249-L306) | 0/0 | 0/0 | 1/0 | 0/0 | 4/0 |
| [Gowda_hVolumeWeighted](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/advanced_strategies.py#L308-L370) | 0/0 | 0/0 | 77/0 | 89/0 | 84/0 |
| [Gowda_hMACDMomentum](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/momentum_strategies.py#L11-L65) | 92/0 | 92/0 | 43/0 | 37/0 | 43/0 |
| [Gowda_hRSIMomentum](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/momentum_strategies.py#L67-L115) | 0/0 | 0/0 | 0/0 | 0/0 | 11/0 |
| [Gowda_hBollingerBandsMomentum](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/momentum_strategies.py#L117-L168) | 20/0 | 21/0 | 13/0 | 8/0 | 44/0 |
| [Gowda_hStochasticMomentum](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/momentum_strategies.py#L170-L222) | 92/0 | 92/0 | 131/0 | 139/0 | 118/0 |
| [Gowda_hWilliamsRMomentum](https://github.com/harshith8gowda/algorithmic-trading-system/blob/c90a419dedc7f0a159709b5398e4568e8f6e663e/src/strategies/momentum_strategies.py#L224-L273) | 79/0 | 79/0 | 56/0 | 58/0 | 91/0 |

## 验证证据

- 最终 20 条隔离初验 19.212 秒，全新发布 160.958 秒。每条按趋势、周期、冲击分别运行完整 768 根和截断 257、513 根，共 60 次完整和 120 次截断。检查截断前成交与每日权益。两档演示分别成交 592、594 笔，三探针合计 1,973 笔。
- 固定源引擎及独立账本复核 111.172 秒。原版另以 1 万初资运行每种行情前 257 根，核对低资金下委托量。平台以原版带买卖方向的股数构造[委托记录](../tools/web/tests/batch37_orders.txt)，按下一开盘逐日独立重建现金、股数、成交价、手续费、拒单、空头天数与权益，60 组均与隔离回放匹配。委托 LF 文本 SHA-256 为 `5634e295d2072737fa256c345ffc3d41335fbcc16363dc128cb9162aae0cee76`。
- 冻结清单 `04a531065ac6bda5b7d83dbdc97ec78aed6480983fa9523b7b4c5d57c8dd5950`。四槽 265.598 秒，HTTP 双路 52.494 / 34.085 秒，Chromium 双路 153.048 / 185.169 秒，V2 双路 257.711 / 265.587 秒。三个入口各覆盖全部 20 条，默认资金均成交 594 笔。Chromium 两档共 40 次，V2 使用临时 HTTPS 站点与鉴权拉取执行器，版本一致，120 个场景通过。私有远端默认关闭。
- 两个 Git 源逐项审计 20 条通过。81 项核心、41 项专项与命令行实验复现通过，覆盖原版超持仓卖出佣金、无跌幅时强弱值、日收盘退出与三情景逐日委托。
- Chromium 逐条打开管理详情和 Studio，20 条风险文字均与目录完全一致。新建策略后旧提示清除。

## 复现

A、B 依次指上述固定版本的 RohithDevarshetty、harshith8gowda Git 目录，D 指临时目录。

```sh
python tools/import_daily37.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 702d9fb tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily37.py "$A" "$B" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-046.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk37
```
