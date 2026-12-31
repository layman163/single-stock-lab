# 第 34 批 · 单股日线残差与量价方向

基线 [da1a878](https://github.com/layman163/single-stock-lab/commit/da1a878e12008ac8f155a5257a09b51af0fa5618)。[分片 043](../tools/web/static/opensource-strategies-043.json) 新增 18 条，14 条演示成交，4 条仅在合成探针中触发。664 项中 536 条演示成交、76 条演示无成交、52 条排除。612 条可回测，合并历史三对重复后保守计 609 组，其中 533 组演示成交，还差 391 组。

## 候选分流

[Wenhao Xiao](https://github.com/riversxiao/portforlio_construction/tree/131a9e82b52dfb1f9d1ce009de819b87330de7ed) 的 100 个策略模块前两批已收录 43 个。本次复核其余 57 个，选择 18 个。移植文件保留 [MIT 声明](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/LICENSE)、作者、修改说明、上游固定链接。目录记录原始文件、基类、引擎、绩效和许可的 SHA-256，源审计同时验证三批 61 条。

- 10 个 ML 模块未纳入。存在需要单独核对的训练标签对齐、估计器和最小运行依赖，未据此推断每个模型都前视。
- 其余 29 个本批未纳入。其中 HurstExponent 需要验证多尺度分段回归与运行开销。其余优先排除或暂缓相似逻辑，包括基础均线、动量、RSI、波动比值、价差标准分等。例如 VolSurface 与前批 ImpliedRealizedSpread 都依据短长波动比反向，未把周期与阈值变化算作新增。SectorMomentum 与本批历史分位动量采用不同标准化，但基础信号接近，本次只纳入后者。
- 另对 29 库 56 个固定源文件中的 75 条缓存记录静态分流。按仓库、路径、函数名合并检查同名方法，7 条同键记录不单计。优先按名称分出 20 条绘图、指标、仓位辅助或优化等记录，18 条常见交叉或反转候选，再按正文和路径分出 7 条需核查日期、网格、组合或模型等依赖的记录，另有 23 个入口待逐项核查。此分组仅用于排队，同名方法可能属于不同类。未向目录添加这些外部候选。

## 信号和持仓

- CrossSectionalMomentum 原始实现对本股 60 日价格涨幅做 252 期滚动平均秩。CointegrationBasket 对本股三个均价等权合成。没有把多股数据降成单列。DividendYield 不读取股息，EarningsMomentum 不读取财报。策略详情均写明真实输入。
- BetaFactor 对自身平滑收益计算回归系数并按区间判断。IdiosyncraticMomentum 按累计残差方向交易。FactorNeutralArb 以累计残差自身波动为尺度，极端时反向，其余空仓。LeadLag 取昨日收益和滚动自相关乘积的符号。相关系数的两个标准差均正时约去正分母，零方差时空仓。
- GARCHVol 上游用首 20 根收益初始化，但前 60 根全部零信号。移植在第 61 根才计算种子，递推最后只使用前一日收益。测试同时核对预热期不初始化和改变当日价格不影响当日条件方差。
- Ichimoku 使用当日云带，26 至 51 根仅第一条云线有效，与历史 Monagan 的滞后云和单向持仓不同。StochasticOscillator 要求极值区内快慢线相对位置，不要求当日发生穿越，条件消失归零。对三行情成交日期和方向组合签名做本批与历史有签名条目去重。未覆盖完整签名的旧条目仍有漏判可能。

## 原版及标准化回放

[验证器](../tools/verify_daily34.py) 对三种行情分别启动 Bubblewrap 和 seccomp 隔离进程，复用[原引擎对照](../tools/verify_daily32.py)。CopulaArb 原文件导入未使用的 scipy.stats。首轮因缺少 SciPy 中止，复核后仅在验证副本移除这一行。若导入语句变化或语法树中出现 stats 引用立即失败。保留原始对象摘要和原经验分布计算，无函数替换。

逐根对照 768 根完整及 257、513 根截断的方向。完整序列核对[原引擎](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/backtesting/engine.py#L96-L121) 的默认佣金 10 加滑点 5 基点、零成本、压力佣金 200 加滑点 30 基点下的持仓、收益和权益。截断另跑默认成本。原版以昨日目标乘当日收盘收益，零信号清仓。平台按目标正一股、负一股或零股在下一开盘交易差额，反手两股。单边费用 0.05%，不模拟滑点、借券或强平，资金不足可造成目标偏离。原版没有股数，固定一股的资金占用很低，两套收益不可直接比较。

## 成交证据

两档演示分别以 1 万和 10 万起算，每档共 1,220 笔。三行情每组 768 根、资金 10 万，共 4,333 笔。每条说明均显示实际成交笔数和这五组样本的拒单与权益风险。任一组不足 10 笔提示样本稀疏，演示超过 150 笔提示换手成本。样本结果不代表未来可投资业绩。

| 规则及原始代码 | 每档演示 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: |
| [BetaFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/beta_factor.py) | 68 | 94 | 7 | 79 |
| [DividendYield](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/dividend_yield.py) | 23 | 16 | 38 | 23 |
| [CointegrationBasket](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/cointegration_basket.py) | 88 | 50 | 16 | 40 |
| [MeanReversionPortfolio](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/mean_reversion_portfolio.py) | 97 | 156 | 96 | 106 |
| [CrossSectionalMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/cross_sectional_momentum.py) | 45 | 29 | 49 | 30 |
| [EarningsMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/earnings_momentum.py) | 0 | 88 | 88 | 89 |
| [IdiosyncraticMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/idiosyncratic_momentum.py) | 58 | 33 | 31 | 32 |
| [RelativeStrength](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/relative_strength.py) | 35 | 35 | 37 | 37 |
| [CopulaArb](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/copula_arb.py) | 106 | 109 | 62 | 69 |
| [DispersionTrading](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/dispersion_trading.py) | 0 | 16 | 4 | 61 |
| [FactorNeutralArb](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/factor_neutral_arb.py) | 105 | 47 | 27 | 64 |
| [LeadLag](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/lead_lag.py) | 152 | 360 | 275 | 367 |
| [MeanFieldArb](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/mean_field_arb.py) | 0 | 68 | 83 | 66 |
| [RelativeValue](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/relative_value.py) | 110 | 64 | 34 | 60 |
| [GARCHVol](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/garch_vol.py) | 0 | 32 | 16 | 78 |
| [AccumulationDistribution](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/accumulation_distribution.py) | 100 | 48 | 53 | 71 |
| [StochasticOscillator](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/stochastic_oscillator.py) | 176 | 237 | 258 | 190 |
| [Ichimoku](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/ichimoku.py) | 57 | 31 | 91 | 93 |

## 验收记录

- 披露定稿后初验 20.220 秒，新一轮发布回放 127.258 秒。逐条隔离、54 条完整轨迹、108 条截断轨迹，核对成交及逐日权益前缀。原版复跑与独立账本核算 8.288 秒，54 组核对成交日、开盘价、方向、股数、费用、拒单、空头天数、逐日权益。[原版方向变动序列](../tools/web/tests/batch34_orders.txt) 摘要与初筛时一致。
- 清单摘要 `02b5b372fbfbb1e71c33a63b658a2c788606215d730694fea6e981bd91193d90`。四槽执行 155.028 秒，含初始化共 158.429 秒。每阶段两路各 9 条，HTTP 23.065 / 24.710 秒，Chromium 双预算 36 场 92.791 / 91.531 秒，V2 冻结版本 108 场 155.013 / 148.510 秒。三入口逐条核验版本与覆盖，各入口默认演示均为 1,220 笔。
- 81 项核心、29 项专项与目录回归、CLI 实验复现通过。两档演示和三类行情没有拒单或非正权益。新测试覆盖原版委托、历史分位并列、条件波动初始化、云带预热、量能触发后归零以及拒绝新增 SciPy 引用。
- Chromium 实测策略管理详情与 Studio 均显示 18 条完整说明，逐条与目录原文比对，切换至原生或新建策略后无残留。

## 复现

A 指上述固定版本的 portforlio_construction Git 目录，D 指临时目录。

```sh
python tools/import_daily34.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive da1a878 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily34.py "$A" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-043.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk34
```
