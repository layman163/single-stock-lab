# 第三十八批 · 收盘方向与全额持仓

基线 [b2d8c56](https://github.com/layman163/single-stock-lab/commit/b2d8c5663309e78a4721b6d1a0f72e69c1b80ff2)。[分片 047](../tools/web/static/opensource-strategies-047.json) 增加 13 条独立规则。两档演示各有 11 条成交。冲击漂移和均衡速度门控仅在探针成交，后者趋势零成交、冲击仅 3 笔且拒单 32 次。

**风险**　连涨跌逆势在 1 万、10 万演示中最低权益约 70、625，10 万周期行情最低约 2,457。无影线与均线的 10 万演示成交 14 笔、拒单 367 次。上述样本均为合成行情。满仓目标未预留费用，买入可能连续失败。空头没有借券和强平模拟，极端行情可能出现非正权益。不得用这些结果代表可投资业绩。

## 分流与原版口径

复用 41 棵树的 120 条函数命中和事件索引，另对 47 棵树静态筛选，31 库命中 121 条函数，15 库命中 72 条事件方法。两个索引有交集，命中数包括指标和辅助函数。优先选择可在无外部数据时调用的独立日线入口。其余源未全部逐条审阅。

- [Victor Vo · MIT](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/LICENSE) 选出 13 条进入隔离对照。时间序列动量在趋势、周期、冲击的成交日期与方向均匹配已有 QSP_ts_momentum，另暂缓 4 条，最终 8 条。熵排名窗口依赖全样本长度，排除。以波动代替 beta 的规则与低波动分位仅窗口与边界差异，后者也暂缓。放量、财报事件沿用源码的收盘收益代理。布林带内和 RSI 中性区即平仓，区别于已有的持有到反向突破或回到中线。按[原版 backtest_returns](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/base.py#L53-L68) 核对当日方向及前日方向乘当日收盘收益。原版此入口没有委托簿、手续费或账户反馈。
- [arnavryie · MIT](https://github.com/arnavryie/orch-trading/blob/7013c56fc3a27165aae03edd4956b04bb4965fd0/LICENSE) 单股 12 类选 5 条。均线、MACD、RSI、布林、标准分、超级趋势与抛物线暂不计。保留无影线过滤、双通道中线过滤、上下轨切换、内包后突破和按步长执行的绝对动量。[原引擎](https://github.com/arnavryie/orch-trading/blob/7013c56fc3a27165aae03edd4956b04bb4965fd0/engine/backtest.py#L663-L827) 用全额资金按收盘复利，不扣费。卖出时记载的股数不参与盈亏，末笔未平记录数量为零。隔离提取原版类、数据模型及 EMA 函数，省略控制台展示依赖，注入本地合成表，核对信号、持仓、进出日期与价格、记录股数、盈亏和每日权益。
- [构建器](../tools/import_daily38.py) 固定源提交、类行号、依赖文件与许可证 SHA-256，附原 MIT 通知及修改说明。[核验器](../tools/verify_daily38.py) 在隔离进程比较原版和逐日实现。平台统一用收盘权益乘目标方向除以收盘价向零取整，每日按实际持仓补差，次开市价、单边 0.05%，无额外滑点。账户成本影响成交和权益，不反馈给方向。原版期末报告不触发平台卖出，原收益不可直接比较。

## 空翻多缺口复核

首轮 17 条的全新前缀验证通过，独立账本发现跳空顺势的趋势样本和重标极差择向的趋势、周期样本不符。以跳空顺势趋势第 88 根为例，收盘持有 −614 股，买单 1,205 股通过收盘资金检查，次开涨到 163.27593。平台平空后剩余现金不足以开多，拒单计数增加，权益转为约 96,278.32，但完成订单列表未单列平空。按全单拒绝重建则为约 95,359.08。两条均剔除，不改变撮合或放宽账本容差。

再检查两档演示的空翻多条件。利差平滑在折算拆股的 1 万演示触及该条件，低波动分位在未折算拆股的原始数据压力检查中触及，亦暂缓。后者在正常折算的演示中没有触发。最终保留 13 条重新生成、重新发布验证。[回归测试](../tools/web/tests/test_daily38.py) 读取 Studio 折算后的行情，独立算两档演示的成交、拒单、最低权益，检查该缺口条件。任意其他行情仍可能触发，已在所有多空条目的风险提示披露。

## 已发布 13 条 · 成交 / 拒单

三种探针各以 10 万初资回放。链接直达原类。

| 原文件 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Finlib_VThreeBarReversal](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/retail/three_bar_reversal.py#L18-L66) | 400/13 | 556/65 | 253/38 | 305/36 | 165/90 |
| [Finlib_VDojiReversal](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/retail/doji_reversal.py#L21-L82) | 46/11 | 36/16 | 34/12 | 14/14 | 28/13 |
| [Finlib_VVolumeSpike](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/retail/volume_spike.py#L23-L78) | 90/38 | 62/59 | 159/55 | 142/55 | 155/51 |
| [Finlib_VBollingerBreakout](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/retail/bollinger_breakout.py#L21-L65) | 80/12 | 49/34 | 67/49 | 89/52 | 98/39 |
| [Finlib_VRSIOverbought](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/retail/rsi_overbought.py#L33-L74) | 280/15 | 320/97 | 236/21 | 140/48 | 70/108 |
| [Finlib_VPostEarningsDrift](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/academic/post_earnings_drift.py#L32-L112) | 0/0 | 0/0 | 20/0 | 24/31 | 185/66 |
| [Finlib_VPowerLawTail](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/econophysics/power_law_tail.py#L75-L151) | 1/0 | 2/6 | 2/0 | 2/7 | 511/0 |
| [Finlib_VOrnsteinUhlenbeck](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/econophysics/ornstein_uhlenbeck.py#L77-L168) | 0/0 | 0/0 | 0/0 | 11/8 | 3/32 |
| [OrchDaily_AHeikinAshi](https://github.com/arnavryie/orch-trading/blob/7013c56fc3a27165aae03edd4956b04bb4965fd0/engine/backtest.py#L392-L421) | 62/30 | 14/367 | 6/187 | 25/211 | 43/103 |
| [OrchDaily_ADonchian](https://github.com/arnavryie/orch-trading/blob/7013c56fc3a27165aae03edd4956b04bb4965fd0/engine/backtest.py#L424-L443) | 14/7 | 12/246 | 8/140 | 49/24 | 27/18 |
| [OrchDaily_AKeltner](https://github.com/arnavryie/orch-trading/blob/7013c56fc3a27165aae03edd4956b04bb4965fd0/engine/backtest.py#L524-L553) | 15/0 | 14/103 | 14/14 | 15/328 | 18/125 |
| [OrchDaily_AInsideBar](https://github.com/arnavryie/orch-trading/blob/7013c56fc3a27165aae03edd4956b04bb4965fd0/engine/backtest.py#L556-L576) | 28/3 | 27/148 | 21/123 | 47/73 | 29/113 |
| [OrchDaily_ADualMomentum](https://github.com/arnavryie/orch-trading/blob/7013c56fc3a27165aae03edd4956b04bb4965fd0/engine/backtest.py#L579-L604) | 14/3 | 14/43 | 13/15 | 23/41 | 6/149 |

## 暂缓 4 条 · 不计入目录或汇总

以下是当时的初筛数据。演示列沿用修复前只列整单完成的 Studio 记录，三探针列为按整单拒绝假设推演的旧独立账本，遇到部分平空时两者均不完整。保留原数供追溯，实际新旧隔离回放见[部分成交核验](studio-partial-ledger.md)。

| 原文件 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Finlib_VGapAndGo](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/retail/gap_and_go.py#L23-L79) | 299/166 | 263/205 | 266/113 | 245/125 | 159/71 |
| [Finlib_VLowVolAnomaly](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/academic/low_vol_anomaly.py#L31-L98) | 416/12 | 374/175 | 230/82 | 229/121 | 184/19 |
| [Finlib_VCarryTrade](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/academic/carry_trade.py#L32-L103) | 327/4 | 335/324 | 420/59 | 494/0 | 492/0 |
| [Finlib_VHurstExponent](https://github.com/vc-tr/finlib/blob/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies/econophysics/hurst_exponent.py#L82-L160) | 392/24 | 445/127 | 361/238 | 379/31 | 289/174 |

## 验证证据

- 18 条首筛隔离对照耗时 35.045 秒。17 条首次完整回放耗时 129.134 秒，其后账本核对发现上文所述缺口。最终 13 条的独立隔离初验耗时 15.132 秒，重新发布 108.282 秒。三行情各跑 768 根和截断 257、513 根，共 39 次完整、78 次截断，逐日权益和截断前成交一致。目录累计 737 条记录，598 条默认演示成交，87 条无成交，52 条排除。685 条可运行，按旧别名合并为 682 组。
- 最终原版对照及独立账本耗时 19.859 秒。对每条每种行情在完整和两个截断长度运行上游入口，另以初资 1 万运行 257 根。对平台目标差额[委托记录](../tools/web/tests/batch38_orders.txt) 独立重建现金、持仓、成交价、费用、拒单、空头天数及权益，对照全部 39 组隔离证据。三行情成交 3,057 笔、拒单 2,489 次。委托 LF 文本 SHA-256 为 `db0c361a30cd6c1c6b2253915045cda9b295efff0712cca15699323d66c3c81e`。
- 初资 1 万演示成交 1,030 笔、拒单 132 次，初资 10 万成交 1,106 笔、拒单 1,184 次。实际两档演示与探针中均未出现非正权益。
- 冻结清单 `f33b4d63e0ccdd309600216431ec9b4dc7de8c0d379cd085e14e0ed7232be45b`。四槽共 183.420 秒，HTTP 双路 30.211 / 26.365 秒、Chromium 125.359 / 122.320 秒、V2 183.404 / 164.261 秒。三入口各覆盖 13 条，默认资金各成交 1,106 笔。Chromium 两档 26 次，临时 HTTPS 站点与鉴权拉取执行器完成 V2 共 78 个场景，版本一致。未连接生产执行器。
- 两个 Git 源逐条审计 13 条。81 项核心、45 项专项及命令行复现通过。专项包含历史委托回归、双预算逐日算股、跳空反手边界、演示最低权益及拒单披露。
- Chromium 逐条验证策略管理详情和 Studio 两处显示完整风险文字，13 条均与目录逐字匹配，新建策略后旧提示清除。

## 复现

A、B 依次指上述固定版本的 vc-tr、arnavryie Git 目录，D 指临时目录。

```sh
python tools/import_daily38.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive b2d8c56 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily38.py "$A" "$B" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-047.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk38
```
