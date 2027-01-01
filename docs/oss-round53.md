# 第 53 批 · 逐日委托与比例滑点

基于 7b7afae，[分片 062](../tools/web/static/opensource-strategies-062.json) 新增 14 条。840 条开源可运行，10 万演示有成交 738 条、无成交 102 条，另有 52 条排除。按目录结构及历史别名保守去重为 837 组，距目标 163 组。另有 29 条原生，共 869 个可运行入口。未更改共享撮合、认证、旧分片或历史报告。

## 从可执行入口筛选

按年段、星数与许可分组搜索 Backtrader README，排除已有缓存后得到 25 个仓库，按授权和项目范围筛出 9 棵树。下表记录固定对象和类、事件或信号声明行的原始命中量，供后续跳过重复来源。命中量包括辅助类和示例，不能用来推算可用策略数。

| 仓库 | Git 对象 | 声明行 |
| --- | --- | ---: |
| yomolify/bt-ccxt-store | 01fc3dbbcf74f001fc511b97eead2dbd510b0ee0 | 15 |
| farkeeper/backtrader_translation | 307ceb304bfb7e45e77c79a1d1fe33250df316ab | 213 |
| webclinic017/bt-ccxt-store | 390bd304bf71391d58d23b53fe15dc6d02318307 | 15 |
| panzhuzhai/bt-ccxt-store | 490eb580d8aac164ccc9e91ed51e1232d1da8406 | 15 |
| moseswuniche/mista-wus-algo-trader | 3631fef0adfc892740783f962ade71bf824dfcf4 | 17 |
| breeze101792/TradeBot | da4d6f03e2f113b4e416df6d819f7af34010eaa4 | 90 |
| alexander-blanco/AI-Stock-Analysis-System | 3a4bc9afdd8d3e87b06cd4701dafbbcea15c399d | 7 |
| suenot/framework-tax | f7132e2b96c30e3af386e675ec834ff4e25bcf05 | 2 |
| creedsfr/marketbar-guard | e7fb01a85aa5db72bcff18fbd2d56247d4b06455 | 0 |

翻译仓库及三份交易所连接器的框架示例重复较多。mista-wus 的订单及时间约束仍待验证，其余未见更集中的可核验入口。本轮只采用 [Shaowu 的 TradeBot](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/LICENSE)，筛查时 0 星，缺少社区质量背书。每条保留 MIT 全文、版权、修改说明、源类行号和依赖 SHA-256。ai 路径下实际是确定性交易规则，无训练或在线预测。

* ai、candidate 共 26 个策略类。剔除三种均线或 MACD 交叉、两个 RSI 阈值类、与 ATRTrend 共享入场的 TrendRider、需要额外核实实现的 SuperTrend、依赖 MultiSignal 的 HPTrendHA。
* 18 个进入隔离实跑。HPTrend、Hybrid、SlopeTrend 和 MultiSignal 的 [VWAP](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/indicator.py#L117) 读取独立 turnover 字段，标准 OHLCV 输入报错，未用收盘乘成交量代替。其余 14 个全部通过。
* 对照历史同名规则时保留实际出场状态。不同于 Huo_DonchianBreakout 的单纯前高低退出，TradeBot 持有期间收盘跌破入场止损即退出，达到止盈后还会按当日仓位及金额分批卖出、重设下一止盈及上移止损。BreakoutMomentum 没有通道下破离场，三探针中有 106 次部分减仓。DualThrust 用含本日的最大单根振幅，并非多日最高与最低差。KeltnerHP 使用滚动窗口重估的最后一个趋势值，普通 Keltner 用实际收盘。两者在周期探针成交 7 和 35 笔。HP 只使用逐日到达的历史，窗口内部估计会随新数据改变，不回写过去决策。结构、历史拒收及三行情方向签名都检查过，不能据此推断经济收益互不相关。

## 成本、执行与对照

[配置](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/core/config.py#L24-L29) 默认一股一手，分批最低 1000。[基类](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/basic/basicstrategy.py)和[仓位逻辑](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/basic/movingprofit.py)按可用现金的 80% 除信号收盘价取整。入场需 20 日均量至少 5 万。固定止损或策略退出全卖，跟踪条件触发时若至少 5 股且向下取整的五分之一市值不低于 1000，则卖向上取整的五分之一，否则清仓。止损在收盘判断，次开市价执行，跳空可穿透。多数类的止盈参数是 0.99，实际是上涨超过 99% 才触发，不能视作关闭。

[原版默认](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/backtest/backtest.py#L44-L45)及[经纪商配置](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/backtest/backtest.py#L190-L194)的比例滑点 0.1% 在每次独立回测的 broker 实例上设置。买价取次开乘 1.001 与最高价之小者，卖价取次开乘 0.999 与最低价之大者。原单边佣金 0.1%，平台回放默认 0.05%。保留现金反馈，不同费率下重新算股，不能把平台收益当成原版业绩。

[导入器](../tools/import_daily53.py)只读固定 Git 对象并解析 AST。参考端在 Bubblewrap 和 seccomp 内使用原策略、继承链及所需滤波器，配置由核验过的默认常量提供，日志为空操作，无历史导入、无日期限制、单标的空仓起步。平台端合并继承方法并去掉日志和账户报告。两端均逐日运行，不预加载。未启动原项目行情服务或优化器。

[原版验证](../tools/verify_daily53.py)在 3 个 768 根探针和两档演示上按两种佣金各跑完整及 257、513 根，共 420 次。逐日核对原委托、现金、股数、成交、费用、拒单和权益。平台端独立账本全精度更新现金，输出成交价与费用按 Studio 保留 8 位。探针冻结[原始委托](../tools/web/tests/batch53_orders.txt)，三行情 42 个完整及 84 个截断回放。另以[跳空及窄幅测试](../tools/web/tests/verify_tradebot_edges.py)单独检查日高低裁剪、减仓和拒单。

## 成交与拒单

表中为成交笔数/拒单次数。演示两档合计各 565、608 笔，趋势、周期、冲击合计 1314 笔，常规样本无拒单。BreakoutMomentum 在低资金下频繁触及分批最低金额限制。TripleDenoise 周期样本最低权益约 27724，BollingerMeanReversion 在两档演示最低约 3892 和 38792。DualMomentum 冲击探针仅 2 笔。详情及 Studio 显示逐项证据。合成数据无法证明实盘表现。

| 源类 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [TradeBotDaily_AdaptiveTrendStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/adaptive.py#L6-L106) | 16/0 | 16/0 | 13/0 | 37/0 | 35/0 |
| [TradeBotDaily_ATRTrendStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/atrtrend.py#L37-L132) | 36/0 | 36/0 | 17/0 | 19/0 | 7/0 |
| [TradeBotDaily_ConfluenceStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/confluence.py#L64-L225) | 16/0 | 16/0 | 13/0 | 39/0 | 21/0 |
| [TradeBotDaily_CycleBuyStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/cycle_buy.py#L27-L116) | 12/0 | 12/0 | 8/0 | 22/0 | 18/0 |
| [TradeBotDaily_DonchianStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/donchian.py#L46-L96) | 12/0 | 12/0 | 13/0 | 37/0 | 27/0 |
| [TradeBotDaily_DualMomentumStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/dualmomentum.py#L45-L94) | 16/0 | 16/0 | 21/0 | 7/0 | 2/0 |
| [TradeBotDaily_DualThrustStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/dualthrust.py#L50-L133) | 144/0 | 144/0 | 39/0 | 46/0 | 68/0 |
| [TradeBotDaily_KeltnerChannelStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/keltner.py#L16-L55) | 14/0 | 14/0 | 9/0 | 35/0 | 21/0 |
| [TradeBotDaily_KeltnerHPStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/keltner_hp.py#L19-L93) | 10/0 | 10/0 | 9/0 | 7/0 | 8/0 |
| [TradeBotDaily_TripleDenoiseStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/multi_denoise.py#L36-L160) | 10/0 | 10/0 | 9/0 | 25/0 | 17/0 |
| [TradeBotDaily_ParabolicSARStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/psar.py#L30-L66) | 122/0 | 122/0 | 61/0 | 50/0 | 54/0 |
| [TradeBotDaily_VolatilityBreakoutStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/ai/volbreakout.py#L48-L115) | 80/0 | 80/0 | 53/0 | 58/0 | 88/0 |
| [TradeBotDaily_BreakoutMomentumStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/candidate/bm.py#L9-L33) | 47/0 | 90/0 | 59/0 | 77/0 | 43/0 |
| [TradeBotDaily_BollingerMeanReversionStrategy](https://github.com/breeze101792/TradeBot/blob/da4d6f03e2f113b4e416df6d819f7af34010eaa4/strategy/candidate/bmr.py#L8-L34) | 30/0 | 30/0 | 34/0 | 50/0 | 38/0 |

## 冻结及回归证据

从基线临时目录重新验证耗时 9.5 秒，隔离发布 66.2 秒，目录及分片逐字节一致。独立原版与账本 66.2 秒。另跑 28 个边界样本耗时 98.6 秒。在各规则首次趋势委托后，窄幅样本的买入价和卖出价分别裁到当日最高和最低。上涨超过 99% 后 13 条分批卖出，布林均值回归优先满足自身退出条件而全卖。另一个样本首单向上跳空 40%，14 条均发生资金不足拒单。这些人为压力样本与上表分开。

冻结摘要为 `43fc21a9181fac03cabd1f23b6dde4187e5ff2ee2a3ac86ba31d66b235557382`，三行情委托文件 SHA-256 为 `c517ed015e20b879de772337339e9dcde529bb2345994d9a6a13c446a3b20337`。四槽共用、每入口双路，主清单耗时 109.9 秒。10 万 HTTP 两路 16.7、17.3 秒，两档 Chromium 65.4、64.0 秒，10 万 V2 109.9、106.9 秒。1 万 HTTP 与 V2 按同清单双路补验 101.9、107.3 秒。每档覆盖全部 14 个 ID，V2 每条每档 6 场景，核验版本、前缀与模拟远程隔离执行器。主场景成交分别匹配 565 和 608 笔。

V2 的通用滑点字段仍为空。策略内部固定 0.1% 比例滑点同时作用于基准费率和费用压力下的策略委托，没有额外的全局滑点压力设置。对照买入持有基准时要考虑执行成本不同。无固定跳动、盘口深度、参与率或盘中保护单模拟。

本地云端检查通过 81 项核心测试、CLI 实验复现和 93 项策略与目录回归。Chromium 逐条验证 14 份风险全文在策略详情及 Studio 可见，新建时清空。

## 复现

A 为上述固定版本的 breeze101792/TradeBot Git 目录，D 为临时目录。

```sh
python tools/import_daily53.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 7b7afae tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily53.py "$A" "$D/proofs" --demo
python tools/web/tests/verify_tradebot_edges.py "$A"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-062.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk53
```
