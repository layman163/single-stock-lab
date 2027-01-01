# 第 55 批 · 日线固定股数与小数股

从 f7929ad 构建[分片 064](../tools/web/static/opensource-strategies-064.json)，新增 8 条。开源目录 913 条，10 万演示有成交 755 条、无成交 106 条、排除 52 条。861 条可回测，合并历史别名后 858 组，距目标 142 组。另有 29 个原生入口。既有分片、旧报告、授权边界与共享撮合均未改。

## 选择依据

三个检索队列记录 188 次取树尝试，其中 6 次失败。成功取得 182 个不同仓库的固定树，35 棵有静态函数或事件命中，其中 26 棵命中字面 bt.Strategy。检索词 Cerebro 也命中同名无关项目，树数不等于策略数。另复用已缓存的 TradeBot 和第 54 批线索。全部入选文件均来自低星库，星数为筛查时记录。逐条 MIT 通知、原类行号、作者、原文件及相关配置 SHA-256 随目录和源码分发。只提取实际策略类和必要依赖，在原有隔离器内执行，不运行下载、数据库、画图或安装入口。

- [Shaowu / TradeBot](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/LICENSE)，0 星。复用[上游费用](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/backtest/backtest.py#L44-L45)与 BasicStrategy 单数据路径。原版保留订单管理，替换日志及配置读取，适配器省略记录器。此处实验类直接按现金比例除收盘价，不经过第 53 批 MovingProfitStrategy 的整股、最低额、分批退出。量价策略看均线顺序、放量和阴阳线，倍量策略仅在倍量时按阴阳切换，历史 Finlib_VVolumeSpike 用绝对收益中位数、不读成交量。金叉类每天按高水位收紧止损，突破类只在越过阶梯门槛时更新，无第 53 批的均量过滤和分批卖出。两者都先上移止盈，默认参数下止盈分支无法触发。保留不利滑点 0.1% 并裁至日高低，单边佣金原 0.1%。
- [nexus4812](https://github.com/nexus4812/backtrader-sandbox/blob/4790d4c7b0ef49ac7897a9ce67d6dc9c275a05bc/LICENSE)，0 星。[网页入口](https://github.com/nexus4812/backtrader-sandbox/blob/4790d4c7b0ef49ac7897a9ce67d6dc9c275a05bc/streamlit.py#L17-L26)的双均线状态与 RSI 同时约束入场、退出，可能长持。另一条采用 [CLI 导入的类](https://github.com/nexus4812/backtrader-sandbox/blob/4790d4c7b0ef49ac7897a9ce67d6dc9c275a05bc/backtest.py#L8-L24)默认值，独立传入 run_backtest 同款账户，未使用参数优化。该类不属于网页的 BaseStrategy 子集，止盈止损锚定信号日收盘，不混同 standalone 版 RSI 退出。两者均原佣金 0.1%，一股。
- [10-academy-w-9](https://github.com/10-academy-w-9/crypto-trading-backtesting/blob/a1338f6b77278fa960735e65c4de13963ab04a61/LICENSE)，4 星。仅用[原日线回放类和费率](https://github.com/10-academy-w-9/crypto-trading-backtesting/blob/a1338f6b77278fa960735e65c4de13963ab04a61/scripts/backtest_runner.py#L170-L185)，ETH/USD 换成单股输入。一股，原佣金 0.1%。慢 K 下穿低界买、上穿高界退，与 Monagan 的向内穿越方向相反，Huo 比较 K/D，Ozsoy 用未平滑的区间状态。无预测列或外部信号。
- [Akshay Himatsingka](https://github.com/akshayhim/Algorithmic-Trading-Backtester/blob/34be451b52d036853700d25b4b648ebbd5d31c9e/LICENSE)，0 星。[原 PercentSizer 99%](https://github.com/akshayhim/Algorithmic-Trading-Backtester/blob/34be451b52d036853700d25b4b648ebbd5d31c9e/backtest.py#L17-L26)，原佣金 0.01%。均线、RSI、布林任一入，反向三票或信号收盘回撤超过 13% 退出，原两个独立平仓判断均保留。若同时成立可能超卖，样本未观察到双委托，校验遇多委托会失败。周期探针 10 万最低约 35973，趋势探针有一次拒单。无借券及强平模拟。

后三个来源均无滑点。全批仅收盘决策、次开市价，未把收盘止损当成盘中保护单。工作台单边默认 0.05%，按各自资金路径重新计算数量。例为多信号策略，周期探针原费率末权益 45936.55，平台费率 44998.46。小数股未必可实盘下单，一股可能导致低资金利用率，零分母可能令原指标报错，演示结果不能视为可投资业绩。

## 明确跳过

- [JLLNANA](https://github.com/JLLNANA/quant_research/blob/a12fdd1933020e19e9d5671be0ce3031c66cb584/backtest/engine.py#L279-L287) 单股调用注入 symbol。隔离载入原 BaseStrategy、DualMAStrategy，按入口传参复现 unexpected keyword argument 'symbol'。不删参数，不跳过涨跌限制、指数依赖、手数或最低费税。引入 symbol 前的版本未见根 LICENSE。
- [trading-pipeline](https://github.com/CormacmacmCormac/trading-pipeline/blob/5820141ec27d89c6927373dac073c2b50cb90b4f/backtesting/strategy_base.py#L11) 去掉项目日志导入后，原 bt.Strategy 与 ABC 仍在定义时发生 metaclass conflict。[ml4t](https://github.com/ml4t/backtest/blob/e87272043ff4ba7221a19822d8bec4b792af6182/src/ml4t/backtest/strategies/templates.py) 外部信号及多资产不适用，动量与均值模板仍需独立验证原 broker 的小数股和费用反馈，暂缓。
- [Qbot](https://github.com/UFund-Me/Qbot/tree/f0425ae4ae8bd02b79656b8f7039f4cd6874095e) 根 MIT 与 README 非商业条款不一致，另有文件级保留权利及 docs 子许可，跳过。ilahuerta-IA 的多个分钟与保护单版本不采用。Oktay 海龟与 Huo 的通道、波幅仓位及跟踪退出相近，Jiaweiwang04 均线交叉配固定风控与既有交叉风控接近，均未计数。TradeBot 缺独立成交额的 VWAP 系列仍排除，未用量价乘积代替。实验类中最高收盘含当日却要求严格突破的 PriceVolumeBreakout 无法触发，OBV 和 ADLine 未定义 data，均未修补。Nexus 双卖出路径、缺少 next 的 CCI 示例、Academy 常见 MACD 及近似布林 RSI 未计。

## 实测成交 / 拒单

| 原始类行号 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
| --- | --- | --- | --- | --- | --- |
| [TradeBotResearch_PriceVolumeStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/experiment/volumn.py#L10-L31) | 26/0 | 26/0 | 13/0 | 39/0 | 29/0 |
| [TradeBotResearch_VolumeSpikeStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/experiment/volumn.py#L141-L162) | 0/0 | 0/0 | 20/0 | 20/0 | 20/0 |
| [TradeBotResearch_MovingAverageCrossoverEn](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/experiment/experiment.py#L50-L115) | 40/0 | 40/0 | 17/0 | 39/0 | 31/0 |
| [TradeBotResearch_BreakoutMomentumEn](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/experiment/experiment.py#L196-L236) | 18/0 | 18/0 | 11/0 | 37/0 | 23/0 |
| [NexusDaily_CombinedRSIMAStrategy](https://github.com/nexus4812/backtrader-sandbox/blob/4790d4c7b0ef49ac7897a9ce67d6dc9c275a05bc/strategies/combined_rsi_ma_strategy.py#L4-L39) | 9/0 | 9/0 | 6/0 | 3/0 | 3/0 |
| [NexusDaily_RSIStrategy](https://github.com/nexus4812/backtrader-sandbox/blob/4790d4c7b0ef49ac7897a9ce67d6dc9c275a05bc/strategies/rsi_strategy.py#L5-L37) | 53/0 | 53/0 | 62/0 | 64/0 | 46/0 |
| [AcademyDaily_StochasticOscillatorStrategy](https://github.com/10-academy-w-9/crypto-trading-backtesting/blob/a1338f6b77278fa960735e65c4de13963ab04a61/scripts/backtest_runner.py#L84-L100) | 11/0 | 11/0 | 10/0 | 40/0 | 28/0 |
| [HimDaily_MultiSignalStrategy](https://github.com/akshayhim/Algorithmic-Trading-Backtester/blob/34be451b52d036853700d25b4b648ebbd5d31c9e/strategies/multi_signal_strategy.py#L3-L48) | 5/0 | 5/0 | 17/1 | 51/0 | 25/0 |

## 验收证据

- 8 条重新隔离验证用时 4.87 秒。发布 37.42 秒，每条在趋势、周期、冲击分别跑 768 根和 257、513 根前缀。24 份全量、48 份截断，654 次成交、1 次拒单。全量方向轨迹与已有可比三场景签名核对，另做规则结构复核，不以改参数或仓位差异计数。
- [原版校验](../tools/verify_daily55.py)耗时 36.54 秒。每条在三组探针及两档演示分别执行原费率和平台费率，均全量及两次截断。共 240 次原类运行，禁止预加载，按日校验原始委托、现金、持仓、费用、成交、拒绝及权益。独立账本按各自费率计算，不调用平台撮合。平台费率下逐笔核对 24 份发布证明和 16 份演示。[冻结委托](../tools/web/tests/batch55_orders.txt) SHA-256 为 `64ef6e7881410c0d7c5bf78bf54f6f0c6905f2b7c81a24bd813eddf334a02e1e`。
- 发布清单摘要 `0e10799b1ec43ad78932584935cbe8fe06e556cf909ca4a3cd2e9cb7e9ea0305`。四工作槽、各两路，清单运行 63.291 秒，含启动墙钟 66.836 秒。10 万 HTTP 两路 12.04/11.37 秒，Chromium 两档 41.09/43.32 秒，10 万 V2 两路 58.48/63.28 秒。V2 为隔离临时站点和认证测试 worker，不调用线上服务。
- 1 万补充 HTTP 与 V2 两路 63.79/63.81 秒。每档均覆盖全部 8 个 ID，V2 检查冻结版本及每条 6 个场景，Chromium 验证实际提交代码、默认参数、预算与 1005 根响应。两档各有 7 条成交、1 条仅探针成交，各 162 笔、拒单 0。核心测试 81 项、目录及历史回归 97 项通过。Chromium 逐一打开 8 条策略的详情和 Studio，风险提示可见且与目录原文一致。源审计按仓库重建比对 22 条，含第 53 批同库的 14 条。

## 复现

A 为上述固定版本的 TradeBot，B 为 backtrader-sandbox，C 为 crypto-trading-backtesting，E 为 Algorithmic-Trading-Backtester Git 目录，D 为临时目录。

```sh
python tools/import_daily55.py "$A" "$B" "$C" "$E" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive f7929ad tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily55.py "$A" "$B" "$C" "$E" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-064.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk55
```
