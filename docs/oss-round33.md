# 第 33 批 · 日线统计回归、量价与趋势方向

基于 [c65fd4e](https://github.com/layman163/single-stock-lab/commit/c65fd4e86739318101ec1a9d1e1d0e0140039406)。[分片 042](../tools/web/static/opensource-strategies-042.json) 增加 23 条，其中 19 条在演示中有成交，4 条仅在合成探针中成交。目录 646 条中，522 条演示成交，72 条演示无成交，52 条排除。594 条可回测，合并三对历史重复后保守计 591 组，其中 519 组演示成交。距离 1,000 组尚差 409 组。

## 选择与边界

沿用 [Wenhao Xiao 的固定项目](https://github.com/riversxiao/portforlio_construction/tree/131a9e82b52dfb1f9d1ce009de819b87330de7ed) 及 [MIT 授权](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/LICENSE)。每条移植源码保留版权、授权全文、修改说明和原文件链接。目录记录原文件、许可、基类、原引擎、指标模块 SHA-256。源审计同时复建前批 20 条与本批 23 条。100 个策略模块中还有 57 个未纳入，含机器学习、相似基础信号与跨资产逻辑。不能由模块数推断可用策略数。

- 五个统计反转模块分别使用递推滤波偏差、过去收益直方图熵、滚动价差半衰期、五日分组方差比及对数差分回归。后三个判断不同。半衰期排除当日回归样本，方差比按原版不含右端点的分组循环，ADFBased 仅检查斜率符号。没有把它解释为通过显著性检验。
- 11 个 factor 模块以原版单标的时间序列生成目标。均量、冲击、波动的分位均来自本股最近最多 252 个统计值，至少 60 个有效值，按原代码的平均秩处理并列。没有以一列行情替换横截面排序。原版 SizeFactor、FundamentalFactor、AccrualsFactor、ImpliedRealizedSpread 实际仅用量价。StraddleStrategy 判断波动压缩及三日突破，不涉及期权。
- 同类历史策略另核入出场及持仓。Ampy 的卡尔曼策略按强度分级和资金调仓，本批以滤波偏离判断并在带内归零。QT_PSAR 以收盘价比较做多或退出，本批由高低价穿越前日约束的递推值切换多空。Supertrend 比较前一日未收紧的上下带，初始多头且带内延续方向，区别于递推收紧通道。VolTargeting 使用固定年化波动门槛，SmartBeta 则看逆波动相对历史均值，两个原版均输出离散方向。三行情组合成交日期与方向签名对照本批和已有签名，无重复或三组全空。未具备完整探针的老条目仍有漏判可能。
- 缓存 55 库 346 条函数记录中，本项目占 116 条。对另外 230 条按名称和函数体静态分流，139 条未命中信号或目标相关名称，6 条提示组合或多资产依赖，10 条需核对时段或订单，其余 75 条待查。同文件同名方法合并检查依赖，仅用于排序。抽样发现 [NIFTY 梯级策略](https://github.com/ridash2005/Multi-Regime-Algorithmic-Trading-System/blob/9eda95155b222e995b563f955fb229eed9731976/src/strategies/nifty_trend_ladder.py) 依赖盘中交易和尾盘退出，[月末掩码](https://github.com/MohammedAlkindi/quant/blob/e42f2429fed83ad81b994770c545111a0d915339/quant/study_strategies.py) 对每月取样本最大日期，截断月份会改变信号。[AURORA 的高点突破](https://github.com/carltonking/AURORA/blob/85cd38cddfd93b113c6f14c96e220210e13477d7/src/aurora/strategies/archetypes/breakout.py) 仅在高于前窗口最高价当日给多向，仍需与既有突破策略核对。上述记录均不计数。

## 隔离与执行差异

[验证器](../tools/verify_daily33.py) 按行情拆成三个独立 Bubblewrap 和 seccomp 进程。初次将 23 条与三行情放在同一进程超过 30 秒，拆分后保留原上限。只从固定 Git 对象读取原文件，复用[上批的原版对照](../tools/verify_daily32.py)。每条每行情分别重新实例化原版，对照 768 根全量及 257、513 根截断后的逐日信号，含最后一根尚未成交的目标。[上游引擎](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/backtesting/engine.py#L96-L121) 按昨日信号乘收盘收益，零信号归零。完整序列比较默认佣金 10 与滑点 5 基点、零成本、压力佣金 200 与滑点 30 基点时的持仓、净收益与净值，截断另跑原版默认费用。

平台映射为负一股、空仓、正一股，次日开盘执行差额，反手为两股，单边费用 0.05%。原引擎按方向计收益，没有股数。整股映射占资低，不模拟滑点、借券及强平，拒单会造成偏离。标准化回放与原版收益不可比。策略详情披露成本差异、两档演示及三行情触发数，任一场景不足 10 笔提示样本稀疏，演示超过 150 笔提示成本敏感。这些合成样本不能代表投资业绩。

## 成交证据

两档演示初始资金 1 万和 10 万，每档 1,468 笔。三类合成探针各 768 根，初始资金 10 万，共 3,559 笔。

| 规则及原始代码 | 每档演示 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: |
| [KalmanFilterMR](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/kalman_filter_mr.py) | 129 | 76 | 107 | 131 |
| [EntropyReversion](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/entropy_reversion.py) | 0 | 0 | 0 | 32 |
| [HalfLifeMR](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/half_life_mr.py) | 6 | 6 | 46 | 28 |
| [VarianceRatio](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/variance_ratio.py) | 0 | 94 | 0 | 47 |
| [ADFBased](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/adf_based.py) | 30 | 28 | 14 | 32 |
| [StraddleStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/straddle_strategy.py) | 6 | 6 | 28 | 121 |
| [VolTargeting](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/vol_targeting.py) | 0 | 4 | 0 | 2 |
| [ImpliedRealizedSpread](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/implied_realized_spread.py) | 251 | 100 | 120 | 138 |
| [ParabolicSAR](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/parabolic_sar.py) | 126 | 69 | 54 | 60 |
| [Supertrend](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/supertrend.py) | 1 | 1 | 1 | 19 |
| [AccrualsFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/accruals_factor.py) | 46 | 44 | 46 | 42 |
| [FundamentalFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/fundamental_factor.py) | 97 | 94 | 110 | 101 |
| [GrowthFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/growth_factor.py) | 71 | 49 | 71 | 72 |
| [InvestmentFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/investment_factor.py) | 20 | 2 | 0 | 0 |
| [LiquidityFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/liquidity_factor.py) | 110 | 68 | 71 | 67 |
| [MultiFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/multi_factor.py) | 44 | 13 | 34 | 36 |
| [SizeFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/size_factor.py) | 55 | 71 | 83 | 92 |
| [TechnicalFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/technical_factor.py) | 22 | 21 | 57 | 59 |
| [LowVolatility](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/low_volatility.py) | 167 | 52 | 69 | 34 |
| [CompositeAlpha](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/composite_alpha.py) | 69 | 32 | 74 | 100 |
| [SmartBeta](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/smart_beta.py) | 0 | 4 | 4 | 43 |
| [MicrostructureArb](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/microstructure_arb.py) | 95 | 108 | 108 | 78 |
| [RegimeSwitchingArb](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/regime_switching_arb.py) | 123 | 68 | 58 | 60 |

## 验证记录

- 披露定稿后初验 22.433 秒。发布重新隔离执行共 183.739 秒，包括逐条演示、69 条完整行情和 138 条截断行情，核对前缀成交与每日权益。原版及独立账本重放 19.450 秒，69 组均通过。独立重算成交日期、开盘价、数量、方向、费用、拒单、空头天数及每日权益。[委托序列](../tools/web/tests/batch33_orders.txt) 与初筛隔离生成的字节逐一相同。
- 清单摘要 `9fbe6f56b022860abff93851086ead8d077ad9853d3431ec2aaf0e2e195aa187`。四个工作槽，每阶段拆为 12 条与 11 条，执行 294.347 秒，含命令初始化共 298.293 秒。HTTP 两路耗时 48.560 / 46.312 秒，Chromium 双预算共 46 场耗时 185.924 / 170.400 秒，V2 冻结版本共 138 场耗时 294.335 / 273.799 秒。三个入口逐条覆盖，演示总成交数均为 1,468 笔。
- 81 项核心测试、CLI 实验复现、23 项专项与目录回归通过。专项含两批原版方向回归、卡尔曼首根更新及归零、半衰期预热、抛物线翻转、平均秩、零成交量及零方差。
- 两档演示及三行情均无拒单、零权益或负权益。Chromium 实测管理页与 Studio 的 23 条风险说明均可见且与目录原文一致，切换至原生或新建策略不残留。

## 复现

A 指上述固定版本的 portforlio_construction Git 目录，D 指临时目录。

```sh
python tools/import_daily33.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive c65fd4e tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily33.py "$A" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-042.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk33
```
