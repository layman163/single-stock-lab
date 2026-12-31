# 第六批 Pine 日线策略核验

从 5bc8187 继续，包含 [OCO 开盘成交修复](oco-opening.md) 518e31b。云端工作台在 1005 根 demo 日线上逐条回放 19 个新条目，HTTP 均为 200。17 个有成交，2 个仅在合成行情有成交。共 877 笔成交，105 次拒单或保证金不足。未访问用户电脑、生产数据或历史评测。

总计 337 个来源，其中 52 个排除，285 个可跑（245 个 demo 有成交、40 个无成交）。合并相同可执行 AST 后 284 个，再沿用第五批的两组人工合并，保守计数 **282 个规则，242 个 demo 有成交、40 个无成交**。距 1000 尚差 718。这是当前去重口径，未证明任意市场上都能区分所有规则。

## 固定来源静态复扫

| FMZ 首个命中类别 | 输入 | 第五批语法通过 | 第六批语法通过 | 新增收录 |
|---|---:|---:|---:|---:|
| 外部或时段 | 291 | 0 | 0 | 0 |
| 订单 | 501 | 4 | 6 | 2 |
| 日期 | 148 | 14 | 20 | 3 |
| 状态或函数 | 196 | 6 | 11 | 3 |
| 三元条件 | 72 | 16 | 19 | 0 |
| 其他 | 106 | 50 | 57 | 6 |
| 合计 | 1314 | 90 | 113 | 14 |

[FMZ 固定树](https://github.com/fmzquant/strategies/tree/7853bb2bf262c4567ac238d3552d97f0e50cb801) 通过率从 6.85% 增至 8.60%。23 个新解析结果中，双重平滑 TSI 的同源版本、重复 DEMA 和布林百分位、纯均线变体未计入。两个日期样本全无成交，另三个满仓样本成交过少且拒单密集，暂缓。订单组第一处失败包括 93 个语法错误、55 个不支持的函数体、53 个不支持的三元位置和 46 个选项错误。状态组有 54 个语法错误、43 个不支持的函数体。订单组语法错误中 56 段含 var，76 段含 strategy.exit，两类有重叠。状态组语法错误中 39 段含 var。直接去掉 var 会把跨日持久值错误地重置为每日值。分类只反映首个阻碍，不能用单项数量预测增量。

[新 Pine 存档](https://github.com/trading-developer/tradingview-pine-scripts/tree/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800) 的页面文本常含双空格，归一化后 882 个文件同时有入场调用、MPL 字样与署名。严格限定正文边界、唯一署名、页面作者与源码作者一致后 597 个进入解析，原语法通过 27 个，新语法通过 37 个，收录 5 个。其余包括上一阶段已移植的海龟、通道和相对成交量规则、同源 FMZ 文件、均线变体、无成交或交易稀少的样本。仅移植逐文件明确 MPL-2.0 的脚本正文，仓库根 GPL 文本不作为页面或其他作品的授权依据。保留 MPL 通知、作者、源链接及原始 Git blob 内容的 SHA-256。每条记录可从文末命令重新生成。

另查了四棵 Git 树，按 .pine 或 .txt 中的 strategy.entry 或 strategy.order 筛查，未新增条目。

| 仓库与固定版本 | 含订单的文件 | 审查结果 |
|---|---:|---|
| [casoon/pine-scripts](https://github.com/casoon/pine-scripts/tree/4b0bee278c456b92cca8d48fa1e401d012701b27) | 13 | 12 个外部或时段限制，1 个内部名称冲突 |
| [JoelPasapera/Strategies-in-Pine-Script-v6](https://github.com/JoelPasapera/Strategies-in-Pine-Script-v6/tree/13506e0893f14fa06836347a61ef2422535db209) | 7 | 外部或时段 4，版本 2，语法 1 |
| [theNullP0inter/PineScriptStrategies](https://github.com/theNullP0inter/PineScriptStrategies/tree/c6821225c466494b01eee08f9dd88bf84d2b24ba) | 0 | 指标和扫描脚本未计入 |
| [Salikha003/PineScripts](https://github.com/Salikha003/PineScripts/tree/7eeaed2fdd94b00964f057531684c5308c7cd74c) | 3 | 1 个语法通过，无匹配的逐文件 MPL 署名或已确认的仓库授权 |

## 交易语义

- 受限函数在导入时展开为数值图，最多 32 次调用，每个函数最多 10 行。拒绝递归、局部状态修改、函数内下单、外部序列和盘中时间。只将已审核的默认参数与已实现的节点交给固定工作台模板。没有在宿主执行上游脚本。
- MACD、布林带、DMI 使用各自的三项返回顺序。MacdCover 原作者将第一项命名为 upperBand，实际取的是中轨，按源码索引保留。ADX 从首个可计算的方向变动和真实波幅开始做 Wilder 平滑。HMA 仅处理半周期、平方根周期都精确为整数的情况。
- 市价信号收盘后确定，下一根开盘成交。反手为净目标仓位，反向开仓与同根平旧仓合并处理。日线替代示例周期，按工作台资金、费率和整数股撮合。五个原定 100% 权益仓位的规则保留拒单风险。表内零成交和高拒单条目不代表可盈利或适合交易。
- MacdCover 空仓期间没有成交均价。FrozenAtr 每次开仓后锁定成交均价及成交前的 ATR14。两者都在确认持仓后的收盘才挂出 Stop 与 Limit，下一根起有效。开盘可成交的一侧优先，开盘位于两价之间且同根双触发按止损优先。未模拟入场同根的盘中保护、多档部分退出、跟踪止损或未成交限价单改价。
- 三种确定性行情各跑 768 根，对照 257 和 513 根的完整成交前缀和权益前缀，共 114 次相等检查。发布阶段对已记录轨迹的 106 条移植规则比较三组交易方向与日期签名，另查默认参数无关的结构和已知历史策略。合成轨迹不同仍需人工识别同一策略家族。独立公式和撮合复算见 [专项测试](../tools/web/tests/test_pine_functions.py)。

## 逐条结果

表中成交为撮合笔数。最后一列按趋势、周期、冲击排列。源链接固定到实际读取的 commit。

| 来源与规则 | 署名 | demo 成交 | 拒单 | 三种合成行情成交 |
|---|---|---:|---:|---:|
| [Pine_Archive_DonchianMiddle](https://github.com/trading-developer/tradingview-pine-scripts/blob/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800/Donchian%20Channels%20System%20%5Bracer8%5D.pine) 收盘突破前20根高低点开仓，越过当期区间中点平仓 | racer8 | 53 | 0 | 27/77/50 |
| [Pine_Archive_ThreeRsi](https://github.com/trading-developer/tradingview-pine-scripts/blob/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800/Triple%20RSI%20strategy.pine) RSI7、14、21同步上穿30或下穿70时反手 | Trade_by_DB | 7 | 0 | 6/2/1 |
| [Pine_Archive_T3Lag](https://github.com/trading-developer/tradingview-pine-scripts/blob/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800/T3%20crossover%20strategy.pine) 三次广义双指数平滑后，T3与两根前的自身交叉时反手 | DynamicSignalLab | 146 | 0 | 48/45/80 |
| [Pine_Archive_BreakSma](https://github.com/trading-developer/tradingview-pine-scripts/blob/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800/ChBrkOutStrategySMA.pine) 七日高低点突破配合实体方向与SMA9、21排列，均线反向交叉平仓 | anshuanshu333 | 27 | 0 | 15/50/49 |
| [Pine_Archive_RsiPulse](https://github.com/trading-developer/tradingview-pine-scripts/blob/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800/FMC.pine) RSI2低于10开多，高于70平仓，绘图均线未参与下单 | oliverbadaoui | 149 | 0 | 54/45/70 |
| [Pine_FMZ_RsiCciBias](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E7%A7%BB%E5%8A%A8%E5%B9%B3%E5%9D%87%E7%BA%BF%E4%BA%A4%E5%8F%89%E6%8C%87%E6%A0%87%E4%B8%8E%E5%8F%8D%E8%BD%AC%E6%8C%87%E6%A0%87%E7%BB%84%E5%90%88%E7%AD%96%E7%95%A5Moving-Average-Crossover-and-Reversal-Indicator-Combination-Strategy.md) RSI14与其50期均线比较，配合CCI14正负反手，反向开仓与平旧仓合为净目标 | SuchitRaju | 37 | 0 | 23/38/36 |
| [Pine_FMZ_HullDip](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%9F%BA%E4%BA%8E%E7%BA%BF%E6%80%A7%E5%9B%9E%E5%BD%92%E5%88%86%E6%9E%90%E5%92%8C%E5%9D%87%E7%BA%BF%E6%8C%87%E6%A0%87%E7%9A%84%E7%9F%AD%E7%BA%BF%E4%BA%A4%E6%98%93%E7%AD%96%E7%95%A5Linear-Regression-Channel-Strategy.md) 站上HMA400且低于55期线性回归值的98%开多，高于回归值平仓，原日期门恒真 | TradingAmmo | 17 | 27 | 8/2/6 |
| [Pine_FMZ_MomentumEma](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A4%9A%E9%87%8D%E5%8A%A8%E9%87%8F%E7%BA%BF%E6%80%A7%E5%9B%9E%E5%BD%92%E4%BA%A4%E5%8F%89%E7%AD%96%E7%95%A5-Multi-Momentum-Linear-Regression-Crossover-Strategy.md) EMA5与20交叉且RSI14在50同侧时反手 | ivoelio | 35 | 0 | 8/39/37 |
| [Pine_FMZ_DirectionalVolume](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/ADX-Average-Directional-Index-%E5%92%8C%E4%BA%A4%E6%98%93%E9%87%8F%E8%B6%8B%E5%8A%BF%E5%8A%A8%E6%80%81%E8%B7%9F%E8%B8%AA%E7%AD%96%E7%95%A5-ADX-Average-Directional-Index-and-Volume-Dynamic-Trend-Tracking-Strategy.md) ADX21高于26且成交量超过20日均量1.8倍，按DI强弱反手，反向开平合并 | traderhub | 0 | 0 | 9/3/8 |
| [Pine_FMZ_CloudSpan](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E4%BA%91%E7%AB%AF%E5%B8%83%E6%9E%97%E9%80%9A%E9%81%93%E4%BA%A4%E5%8F%89%E5%8F%8C%E5%9D%87%E7%BA%BF%E9%87%8F%E5%8C%96%E8%B6%8B%E5%8A%BF%E7%AD%96%E7%95%A5-Cloud-Based-Bollinger-Bands-Double-Moving-Average-Quantitative-Trend-Strategy.md) 9与26期区间中点的均值穿越52期区间中点时反手，不采用绘图偏移 | mrbakipinarli | 11 | 0 | 8/28/19 |
| [Pine_FMZ_CloudVsCross](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%8A%A8%E6%80%81%E4%BA%91%E5%B1%82%E7%AA%81%E7%A0%B4%E9%87%8F%E5%8C%96%E4%BA%A4%E6%98%93%E7%AD%96%E7%95%A5-Dynamic-Kumo-Breakout-Quantitative-Trading-Strategy.md) 收盘上穿当期云顶做多，SMA14下穿28做空，原云底退出变量未下单 | SwissyTrader | 12 | 0 | 11/36/27 |
| [Pine_FMZ_RankSwing](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%9F%BA%E4%BA%8E%E5%8F%82%E6%95%B0%E4%BC%98%E5%8C%96%E7%9A%84%E8%B6%8B%E5%8A%BF%E8%B7%9F%E8%B8%AA%E5%9E%8B%E9%87%8F%E5%8C%96%E7%AD%96%E7%95%A5Parameter-Optimized-Trend-Following-Quantitative-Strategy.md) 收盘相对此前十根的百分位上穿80或下穿20时反手，反向开平合并 | Alex_Dyuk | 83 | 0 | 25/40/52 |
| [Pine_FMZ_DoubleTsi](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%8A%A8%E6%80%81%E5%8F%8C%E9%87%8D%E6%8C%87%E6%95%B0%E5%B9%B3%E6%BB%91%E5%9D%87%E7%BA%BF%E4%BA%A4%E6%98%93%E7%AD%96%E7%95%A5Dynamic-Dual-Exponential-Moving-Average-Trading-Strategy.md) 价格变化和绝对变化依次做12与9期EMA，按两者比值与其12期EMA交叉开平多仓 | shankardey7310 | 146 | 0 | 53/37/53 |
| [Pine_FMZ_RegressionSpread](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%8F%8C%E7%BA%BF%E6%80%A7%E5%9B%9E%E5%BD%92%E8%B6%8B%E5%8A%BF%E8%B7%9F%E8%B8%AA%E7%AD%96%E7%95%A5Bilinear-Regression-Trend-Following-Strategy.md) 2017年12月17日起13与55期回归差上穿零且收盘高于EMA200做多，下穿零平仓 | TradingAmmo | 8 | 7 | 4/0/0 |
| [Pine_FMZ_EmaGuard](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A4%9A%E6%8C%87%E6%95%B0%E7%A7%BB%E5%8A%A8%E5%B9%B3%E5%9D%87%E4%B8%8E%E6%96%B9%E5%90%91%E6%80%A7%E8%B6%8B%E5%8A%BF%E8%BF%87%E6%BB%A4%E4%BA%A4%E6%98%93%E7%B3%BB%E7%BB%9F-Multi-Exponential-Moving-Average-with-Directional-Trend-Filter-Trading-System.md) EMA5穿越8反手，价格回到EMA13另一侧退出，原ADX开关默认关闭 | sebamarghella | 83 | 41 | 20/40/52 |
| [Pine_FMZ_AtrRegime](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/ATR%E8%B6%8B%E5%8A%BF%E8%BF%BD%E8%B8%AA%E7%AD%96%E7%95%A5ATR-Trend-Following-Strategy.md) 按EMA528分方向，收盘穿越EMA26不对称ATR外轨逆向入场，原日期门恒真，同趋势穿对侧轨退出 | Investoz | 3 | 9 | 3/7/5 |
| [Pine_FMZ_TsiVortex](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%8F%8C%E6%BC%A9%E6%B6%A1%E6%8C%87%E6%A0%87%E7%BB%93%E5%90%88%E7%9C%9F%E5%AE%9E%E5%BC%BA%E5%BA%A6%E6%8C%87%E6%A0%87%E7%9A%84%E8%B6%8B%E5%8A%BF%E8%BF%BD%E8%B8%AA%E7%AD%96%E7%95%A5Trend-Tracking-Strategy-Based-on-Dual-Vortex-Indicator-Combined-with-True-Strength-Index.md) TSI和漩涡指标同步交叉反手，下一根收盘发出平仓信号 | hydrelev | 0 | 0 | 0/22/22 |
| [Pine_FMZ_MacdCover](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E8%B6%85%E7%BA%A7%E4%B8%89%E6%8C%87%E6%A0%87RSI-MACD-BB%E5%8A%A8%E9%87%8F%E5%8F%8D%E8%BD%AC%E7%AD%96%E7%95%A5-Super-Triple-Indicator-RSI-MACD-BB-Momentum-Reversal-Strategy.md) RSI超70、MACD弱于信号线且收盘高于布林中轨时做空，原脚本取元组首项，止损3%止盈6% | lassgamer401 | 52 | 0 | 24/0/0 |
| [Pine_FMZ_FrozenAtr](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E4%B8%89EMA%E5%8F%89%E5%8A%A0Stochastic-RSI%E7%AD%96%E7%95%A53EMA-with-Stochastic-RSI-Strategy.md) EMA8、14、50多头排列且随机RSI金叉做多，以成交前ATR14冻结三倍止损和两倍止盈 | FreddieChopin | 8 | 21 | 12/1/6 |

## 复现

准备五个克隆目录，分别检出目录清单中固定的 Git 版本。以下命令在本批提交上读取 [分片 12](../tools/web/static/opensource-strategies-012.json) 和 [分片 13](../tools/web/static/opensource-strategies-013.json) 的已发布记录。需要启用原有 Bubblewrap 和 seccomp 工作进程，不能跳过隔离。

```sh
python tools/scan_pine_subset.py "$PYNE" "$FMZ" /tmp/scan6.json --functions "$ARCHIVE" --candidates /tmp/candidates6.json
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE"
python tools/validate_bulk_strategy_catalog.py validate /tmp/candidates6.json --workers 3 --results /tmp/demo6.jsonl
python - <<'PY' >/tmp/published6.jsonl
import json
from pathlib import Path
for index in (12, 13):
    shard = Path(f"tools/web/static/opensource-strategies-{index:03d}.json")
    for row in json.loads(shard.read_text(encoding="utf8"))["entries"]:
        print(json.dumps(row))
PY
python tools/verify_causal_ports.py /tmp/published6.jsonl
python tools/verify_fmz_http.py --functions
python -m unittest discover -s tests -v
python -m unittest discover -s tools/web/tests -v
```

首次录入分两组执行 validate 和 publish，17 条表达式策略与 2 条保护单策略分别落盘。publish 从隔离回测重新取得结果并比较前缀，已存在的 ID 不会重复添加。静态扫描输出的 syntax pass only 仅代表语法通过，不直接进入目录。

本批云端实测通过核心 81 项。工作台完整复跑发现 290 项，289 项通过，Windows DPAPI 专项在 Linux 跳过。完整发现之后补入的 T3 与 TSI 交叉验证随专项文件单独执行，8 项全通过。只读界面和工作台都已加入新仓库的固定版本源码链接。回环测试 56483fb 等待 HTTP 响应后设置的停止事件，未改变服务端行为。
