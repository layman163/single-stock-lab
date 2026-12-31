# 第三十九批 · 日线方向与修复版成交账本

基线 [1c62947](https://github.com/layman163/single-stock-lab/commit/1c62947aab999e8608702ae7f56ec922260d969c)。[分片 048](../tools/web/static/opensource-strategies-048.json) 收录 4 条重新验收的 Finlib 和 19 条 StocksX。两档演示分别有 22 条成交。FlagPennant 仅趋势和冲击探针成交，周期样本有一次拒单、无成交。

**回放限制**　两个原版入口都以昨日目标乘今日收盘收益，不扣费。平台按收盘权益和目标方向折整股，向零取整，次日开盘交易，单边 0.05%，不另计滑点。目标为零时清仓。满仓不预留费用，跳空和资金不足会使实际仓位持续偏离目标。没有借券和强平模拟。合成结果不能代表原收益或可投资业绩。

**实测风险**　MicroPrice 在 1 万和 10 万演示中权益最低约 420 和 4,374。HurstExponent 在 10 万周期探针中最低约 7,439。MassIndex 的两档演示分别只成交 1 和 2 笔。POCValueArea 的 10 万演示成交 248 笔、拒单 257 次。空翻多时可能仅平空、开多被拒，同一次委托可同时记成交和拒单。五组样本均未出现非正权益，极端行情仍可能发生。

## 来源与筛选

复用第 38 批 47 棵树、121 条函数和 72 条事件命中。另筛 37 棵新树，27 库有 462 条函数命中，8 库有 104 条事件命中。两个索引重叠，含指标、模板和辅助函数，未逐条审完。Backtest-lab 的股数使用次日开盘价及独立成本约束，本批跳过。StocksX 的 156 条函数和 46 条事件命中中，选择 20 个有明确方向规则的类进入隔离对照。剔除三行情均无成交的 GapFill。FlagPennant、HorizontalChannel、WedgePattern 共用相同的滞后盘整突破结构，只保留第一条。未采用反向移位的形态查找或不可达的阈值模板。

- [Victor Vo · Finlib · MIT](https://github.com/vc-tr/finlib/tree/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies) 使用原类的 backtest_returns。四条均从第 38 批暂缓表重新验证。GapAndGo 用收盘收益，CarryTrade 以固定利率估算超额，均按实际代码而非名称解释。
- [StocksX Team · MIT](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE) 按 [StrategyScorer](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/analytics/strategy_scorer.py#L33-L43) 调用原类 generate_signals。在指标计算入口捕获信号及实际收益并继续执行原评分。此路径将 0 作为空仓，不使用基类注释中的持有解释或类内波动仓位函数。订单流名称所指为日线量价代理，未使用逐笔行情。
- 同名指标按触发及持仓状态核查。例如本批 TRIX 只在变化率严格过零当日给目标，其余日归零。既有 Xiao 比较变化率与信号线并持续取方向。原版许可、原文摘要、行号和修改说明随条目保存。三行情逐笔日期和方向签名与旧证据及批内比较，无法证明对一切可能输入均不相同。

## 旧账本与历史展示

[部分成交修复](studio-partial-ledger.md) 的新旧隔离回放重跑了 4 × 6 组。9 组共补列 28 笔已发生的平空，持股、现金、费用扣款、每日权益和拒单保持一致。GapAndGo 趋势由 254 笔到 255 笔，HurstExponent 周期由 374 笔到 381 笔。后者 10 万演示由 445 到 448 笔。原暂缓记录保留。

QSP_ts_momentum（99d6c54687edb6a3）的 10 万演示在第 35 批验收时为 308 笔，修复版为 309 笔、拒单仍为 160 次。2024-04-15 平空 625 股，每股 68.61，费用 21.440625 已扣。展示层仅添加历史口径和修复说明，不回写历史分片、源代码、任务、费用或报告。旧 Finlib 的风险提示也区分第 38 批旧账本与修复版。实际执行器版本须以部署记录为准。

## 成交 / 拒单

| 原类行号 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [FinlibDaily_VGapAndGo](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/retail/gap_and_go.py#L23-L79) | 299/166 | 263/205 | 255/118 | 245/125 | 159/71 |
| [FinlibDaily_VLowVolAnomaly](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/academic/low_vol_anomaly.py#L31-L98) | 416/12 | 374/175 | 230/82 | 229/121 | 184/19 |
| [FinlibDaily_VCarryTrade](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/academic/carry_trade.py#L32-L103) | 329/4 | 335/324 | 420/59 | 494/0 | 492/0 |
| [FinlibDaily_VHurstExponent](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/econophysics/hurst_exponent.py#L82-L160) | 398/24 | 448/127 | 364/228 | 381/23 | 289/174 |
| [StocksX_XTRIX](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L229-L319) | 20/1 | 12/5 | 10/4 | 42/15 | 22/12 |
| [StocksX_XKlingerOscillator](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L327-L445) | 112/19 | 84/33 | 109/38 | 95/42 | 96/45 |
| [StocksX_XChandeMomentumOscillator](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L453-L549) | 38/7 | 28/12 | 42/16 | 48/21 | 49/19 |
| [StocksX_XDetrendedPriceOscillator](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L557-L647) | 34/6 | 24/11 | 15/6 | 46/23 | 44/18 |
| [StocksX_XUlcerIndex](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L655-L751) | 564/143 | 513/361 | 385/314 | 411/334 | 392/355 |
| [StocksX_XMassIndex](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L759-L859) | 1/0 | 2/1 | 16/15 | 7/24 | 6/0 |
| [StocksX_XAwesomeOscillator](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/advanced_oscillators.py#L282-L370) | 43/5 | 28/13 | 10/5 | 40/19 | 28/11 |
| [StocksX_XVortexOscillator](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/advanced_oscillators.py#L378-L480) | 27/1 | 16/7 | 18/9 | 46/17 | 56/23 |
| [StocksX_XOrderFlowAnalysis](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L25-L90) | 275/35 | 188/184 | 312/84 | 353/35 | 343/53 |
| [StocksX_XCumulativeDelta](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L97-L159) | 38/4 | 28/9 | 27/8 | 39/19 | 27/10 |
| [StocksX_XPOCValueArea](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L166-L228) | 251/13 | 248/257 | 243/79 | 172/58 | 157/23 |
| [StocksX_XAmihudIlliquidity](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L297-L354) | 337/22 | 308/160 | 245/50 | 260/77 | 251/50 |
| [StocksX_XMicroPrice](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L525-L548) | 290/4 | 461/22 | 306/4 | 293/273 | 317/278 |
| [StocksX_XTickRule](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L454-L480) | 305/24 | 237/210 | 236/121 | 307/38 | 172/69 |
| [StocksX_XCandlestickPatterns](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_strategies.py#L144-L216) | 24/2 | 12/8 | 81/20 | 54/22 | 91/27 |
| [StocksX_XMarketStructure](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_strategies.py#L223-L277) | 278/75 | 204/187 | 282/120 | 227/110 | 204/80 |
| [StocksX_XFlagPennant](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_complete.py#L73-L109) | 0/0 | 0/0 | 7/5 | 0/1 | 6/1 |
| [StocksX_XNR7NR4](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_complete.py#L25-L66) | 181/15 | 171/21 | 34/1 | 52/8 | 50/7 |
| [StocksX_XWMPattern](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_complete.py#L162-L198) | 127/5 | 113/61 | 8/49 | 16/48 | 11/49 |

## 核验

- [构建器](../tools/import_daily39.py) 固定 Git 对象与 MIT 许可摘要。按原文件重新生成并核验 Finlib 12 条（含既有 8 条）、StocksX 19 条。旧主目录条目、旧分片摘要及原来源列表逐项保持。
- [验证器](../tools/verify_daily39.py) 在 Bubblewrap 和 seccomp 内执行原代码，将每根可见 OHLCV 产生的目标与原版方向及其未扣费收益对照。[目标序列](../tools/web/tests/batch39_orders.txt) 保存的是原版一致的 −1、0、1 权重，空字段表示 0，按 ID 与行情索引。SHA-256 为 `35878a24f2b3f37f2fb80b0607d7defa2862fb1bf44b883095509c683809484d`。以独立现金和持股账本重建订单，核对每笔方向、时间、股数、价格、费用、类型以及每日权益、空头日、拒单与撤单总数。
- 三组 768 根行情的 69 份完整账本共成交 10,958 笔、拒单 4,282 次。257、513 根共 138 次截断，成交与权益前缀一致。最终演示验证 21.921 秒，发布回放 196.460 秒，原版及独立账本核对 35.921 秒。四条暂缓规则单独的新旧对照耗时 60.724 秒。
- 清单摘要 `4e175a192586415921117018b44db7e67529d7e55ffc20de309021594ca2651f`。四槽运行 301.552 秒，HTTP 两路 56.352 / 48.348 秒，Chromium 两路 196.273 / 202.988 秒，V2 临时 HTTPS 与独立鉴权拉取执行器两路 301.535 / 290.313 秒。三个入口均覆盖全部 23 条及 10 万演示的 4,097 笔成交。Chromium 共跑 46 次双预算回放，V2 验证 138 个场景。累计 708 条可运行，其中 620 条演示成交、88 条演示无成交，另有 52 条未兼容。按现有去重口径为 705 组。
- 另用原版演示目标独立核对双预算的成交、逐日权益及披露数字，耗时 78.898 秒。1 万合计 4,387 笔、拒单 587 次，其中部分平空 13 笔。10 万合计 4,097 笔、拒单 2,393 次，其中部分平空 3 笔。部分平空已在成交合计中，费用不重复计算。
- 核心 81 项与 CLI 复现通过，另有 48 项定向测试覆盖第 32–39 批、清单、QSP 实际隔离成交和目录展示。
- 浏览器逐条检查新策略 23 条、旧 Finlib 8 条及 QSP 共 32 条的策略详情与 Studio 提示，另检查工作台 QSP 历史 308 笔及修复版 309 笔标记，全部可见。

## 复现

A、B 依次指上述固定版本的 vc-tr、iiooiioo888 Git 目录，D 指临时目录。

```sh
python tools/import_daily39.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 1c62947 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily39.py "$A" "$B" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-048.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk39
```
