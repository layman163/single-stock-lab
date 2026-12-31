# 第 32 批 · 单标的日线多空方向

基于 0c8d114，[分片 041](../tools/web/static/opensource-strategies-041.json) 新增 20 条。两档演示均有 19 条产生成交，VolMomentum 仅在三类合成探针中触发。623 项中 503 条默认演示成交、68 条无成交、52 条排除。571 条可回测，沿用三对历史重复合并后为 568 组，其中 500 组演示成交。离目标还差 432 组。

## 来源和筛选

复用原队列，查看 stratlake-trade-engine 的波动状态过滤等接口后，按日线执行及信号库检索此前未缓存的项目。109 棵树中 55 库命中 346 条函数记录。命中最多的 [Wenhao Xiao 项目](https://github.com/riversxiao/portforlio_construction/tree/131a9e82b52dfb1f9d1ce009de819b87330de7ed) 有 116 条记录，其中包括优化器等辅助函数。策略目录剔除注册表、基类及包入口后有 100 个 Python 模块。仅选择 20 个能独立以单股日线运行、能调用原版 Backtester 对照的模块。没有用单列输入代替跨资产排序，也没有改动参数来增加信号。

- 保留[原 MIT 许可](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/LICENSE)、作者、源码链接、修改声明，以及原策略、基类、引擎、绩效模块和许可的 SHA-256。按固定 Git 对象重建，执行前验证提交与许可摘要。
- 跳过基本均线、MFI、OBV、ADX 等相似规则。入选策略对照以交易逻辑为准，例如 Aroon 依赖高低点各自的时序位置，区别于单线穿越。TRIX 取三重平滑价格的百分比变化相对于其指数信号线的持续方向。VWAP 用收盘样本差构造双向带，带内归零，与上批量权标准差和单向持仓恢复退出不同。成交方向签名对本批及已有探针去重，未覆盖完整签名的历史条目仍存在漏判可能。
- 暂留 KalmanFilterMR、EntropyReversion、HalfLifeMR、VarianceRatio 等均值回归模块供后续逐条复核。它们未通过本批入库验收，未计入本批数字。

## 原版对照与执行差异

[原基类](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/base.py#L41-L44) 的文字注释称零信号为 hold。[原单策略引擎](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/backtesting/engine.py#L96-L121) 实际把信号整体后移一天作为持仓，零对应空仓。未引入组合构建器，也未把空仓前向填充为上次方向。

[验证器](../tools/verify_daily32.py) 在独立 Bubblewrap 与 seccomp 环境加载原模块，共用只读源和三份输入，每次用新策略实例及行情副本。以 768 根趋势、周期、冲击行情分别运行原版，检查默认佣金 10 加滑点 5 基点、零成本、压力佣金 200 加滑点 30 基点。对照持仓、含费收盘收益和从 100 万起算的原版净值，反手按两单位扣费。257、513 根前缀分别重新生成原信号并运行默认引擎。流式实现逐日核对，仅读取已到达数据。回归投影只拟合前 50 根，自适应动量使用当时可见的波动率百分位。ElderRay 两个条件重叠时保留原版后写入的空头。

平台映射为负一股、空仓或正一股，下一开盘按差额成交，反手两股。平台单边费率 0.05%，不模拟滑点、借券费和强平。原引擎没有整股数量，原版复利规模与平台回放不可直接比较。单股低占资会压低净值波动，样本不代表可投资业绩。

## 合成回放成交笔数

演示初始资金 1 万和 10 万，逐条成交数相同。三类探针各 768 根，初始资金 10 万。VolMomentum 两档演示无成交，策略详情已注明三行情实际触发数。PivotPoints 与 VolBreakout 交易频繁，另有换手成本提示。

| 规则及原始代码 | 每档演示 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: |
| [ElderRay](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/elder_ray.py) | 107 | 64 | 87 | 150 |
| [ChaikinOscillator](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/chaikin_oscillator.py) | 146 | 51 | 56 | 69 |
| [FibonacciRetracement](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/fibonacci_retracement.py) | 51 | 27 | 83 | 62 |
| [ForceIndex](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/force_index.py) | 86 | 71 | 68 | 75 |
| [PivotPoints](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/pivot_points.py) | 353 | 520 | 500 | 506 |
| [TRIXStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/trix_strategy.py) | 36 | 27 | 41 | 34 |
| [UltimateOscillator](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/ultimate_oscillator.py) | 129 | 40 | 64 | 44 |
| [VWAPStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/vwap_strategy.py) | 91 | 102 | 70 | 84 |
| [AroonTrend](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/aroon_trend.py) | 127 | 47 | 75 | 75 |
| [HeikinAshi](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/heikin_ashi.py) | 299 | 151 | 110 | 192 |
| [LinearRegressionChannel](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/linear_regression_channel.py) | 73 | 68 | 44 | 68 |
| [VolBreakout](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/vol_breakout.py) | 282 | 370 | 374 | 339 |
| [VolMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/vol_momentum.py) | 0 | 110 | 116 | 89 |
| [VolMeanReversion](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/vol_mean_reversion.py) | 133 | 72 | 92 | 30 |
| [VolRegime](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/vol_regime.py) | 80 | 30 | 40 | 68 |
| [AdaptiveMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/adaptive_momentum.py) | 99 | 50 | 135 | 74 |
| [MomentumAcceleration](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/momentum_acceleration.py) | 194 | 99 | 82 | 116 |
| [MomentumReversal](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/momentum_reversal.py) | 104 | 30 | 48 | 66 |
| [RiskAdjustedMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/risk_adjusted_momentum.py) | 42 | 21 | 80 | 79 |
| [VolumeWeightedMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/volume_weighted_momentum.py) | 111 | 87 | 117 | 136 |

每档演示合计 2,543 笔，三类探针共 6,675 笔。初验 22.429 秒。全新发布重放 171.719 秒，包括逐条演示、60 条完整轨迹及 120 条截断轨迹，逐笔检查完整与截断成交和逐日权益前缀。重新运行原版并独立重算 60 组整股账本用时 15.108 秒，核对成交日、方向、股数、费用、开盘价、拒单、空头天数及逐日权益。

清单摘要 `25d86e57ced8d3f8d5ec80ca1b4e14db94481c6a606ab1fe5d825e888ff01557`。四槽两路，每路 10 条，并发阶段 278.010 秒，命令耗时 283.089 秒。逐条 HTTP 验证 40.574 / 40.011 秒，Chromium 两档共 40 场 176.506 / 177.910 秒，V2 按冻结版本共 120 场 258.098 / 277.966 秒。三个入口的默认演示成交总数均为 2,543。81 项本地核心测试、17 项专项与目录测试通过。

两档演示及三行情均无拒单或非正权益。CLI 实验复现通过。Chromium 在管理页及 Studio 逐条检查策略风险说明可见且与目录原文一致，切换新建或原生策略时不残留。

## 复现

A 指上述固定版本的 portforlio_construction Git 目录，D 指临时目录。

```sh
python tools/import_daily32.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 0c8d114 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily32.py "$A" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-041.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk32
```
