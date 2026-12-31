# 第三十六批 · 单股事件委托与目标方向

从 [604bbf6](https://github.com/layman163/single-stock-lab/commit/604bbf60542b5eed89d0082bbb0455bf75c7e6c7) 开始。[分片 045](../tools/web/static/opensource-strategies-045.json) 新增 15 条，两档演示均成交。目录共 704 条，其中 574 条在默认演示成交、78 条演示无成交、52 条排除。652 条可回测，合并已知三对历史重复后保守计 649 组。历史上未保留三行情签名或未覆盖的路径仍可能漏判。

**满仓回放有严重的执行偏差。** 10 万演示的 553 次拒单均来自 HackDaily。s11 有 418 次拒单、58 笔成交，1 万演示最低权益约 4,389。s03 和 s29 两档演示的成交轨迹相同，前者在三种行情分别有 10、12、8 次目标切换，后者有 32、14、18 次，实际成交签名也不同。s48 在周期及冲击中只有拒单。s03 在冲击中权益降至约 32,682。没有样本出现非正权益，不保证未来资金充足。策略详情与 Studio 均展示逐项成交、拒单、最低权益及稀疏风险。

## 候选与排除

- 复用前一批 101 棵树中 51 库的 322 条静态记录。它们包含已审条目、指标、重复函数和辅助代码。复核 Ozsoy 与 QSP 剩余的常见均线、收盘通道、布林、外部因子和组合接口，没有把调参或多资产改写算作新增。QuantiHack 继续排除多标的、依赖未来月末、仅隔夜收益等规则。6 条进入隔离对照，s41 的 Hurst 过滤在三种探针都没有持仓，剔除。
- 新检索缓存 60 棵树，59 棵进入函数筛查，42 库命中 270 条静态记录。另按事件类入口发现 Saraid10。其 25 个策略文件里，买入持有、无退出 ATR、与随机位置等价的 Williams 及前值滚动窗口不足的 8 条交叉规则未进入动态验证。14 条动态对照后再剔除布林、唐奇安、随机位置及资金流极值这 4 个已有相近规则。两库合计动态复核 20 条，保留 15 条。未审记录不计数。
- Saraid10 未命中原来的纯函数筛查。补查两轮缓存中的策略类，按事件、行情更新及信号方法名和委托关键词共命中 61 库 387 个方法，含本次 Saraid10 的 25 个方法。余下 362 个含基类、辅助代码、盘中和模型依赖，未经逐项验证。
- 保留的 OBV 以空仓和多头切换，不反手做空。MACD、TRIX、DEMA 与 TEMA 都从有限的当前窗口重启递推，分别判断指数差与信号线、三重平滑变动率、二重及三重去滞后趋势。PSAR 第二根只初始化趋势，之后日终反转才发事件。三行情成交日期与方向联合签名与已有探针逐项去重。

## 固定源与差异

[导入器](../tools/import_daily36.py) 验证 Git 对象和许可哈希，保留 MIT 通知、作者、修改声明和逐文件 SHA-256。公开源只在已有 Bubblewrap 与 seccomp 隔离器内执行。以下均为标准化研究回放，次开市价、单边 0.05%、不模拟滑点，不代表原收益或可投资业绩。

- [Saraid10 · MIT](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/LICENSE) 的 10 条使用[组合类](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/backtest/portfolio.py)默认 2%，网页滑块默认 5%。原版当日收盘零费成交。其下单所用 current_holdings.total 仅扣佣金，逐日盯市另存。因此按初始资金 2% 除以收盘价取整，原现金可买量封顶，至少 1 股。保留独立的原版现金、持股及信号状态，平台拒单不补发，退出仅平实际多仓。[对照器](../tools/verify_daily36.py) 跑原数据流、队列、策略、组合与执行器，逐日核验事件、成交时间、股数、金额、零佣金和收盘权益。每种行情另用 1 万初资对照 257 根。
- [LolStar123 · MIT](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/LICENSE) 的 5 条仅用单一 SPY，替换为当前标的。[对照器](../tools/verify_daily36_alt.py) 从固定文件抽取函数并记录传给 bt_single 的原目标。核对次日收盘收益、当日目标变化扣 1 基点及 0、200 基点压力分支。平台按收盘权益和 0/1 权重每日取整目标，未缩减仓位。s03 只取量价代理，s11 按源码次日生效，s12 为固定日期近似，不引入外部日历或盘中交易。

## 成交与拒单

每格为成交笔数 / 拒单次数。三种合成行情各 768 根，初资 10 万。

| 原文件 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Saraid_AroonIndicator](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/aroon_indicator_strategy.py) | 12/0 | 12/0 | 11/0 | 39/0 | 27/0 |
| [Saraid_KeltnerChannel](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/keltner_channel_strategy.py) | 42/0 | 42/0 | 19/0 | 37/0 | 21/0 |
| [Saraid_MARibbon](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/ma_ribbon_strategy.py) | 64/0 | 64/0 | 13/0 | 0/0 | 22/0 |
| [Saraid_MACD](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/macd_strategy.py) | 132/0 | 132/0 | 31/0 | 27/0 | 38/0 |
| [Saraid_OnBalanceVolume](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/on_balance_volume_strategy.py) | 124/0 | 124/0 | 60/0 | 56/0 | 54/0 |
| [Saraid_ParabolicSAR](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/parabolic_sar_strategy.py) | 122/0 | 122/0 | 75/0 | 52/0 | 64/0 |
| [Saraid_RSI](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/rsi_strategy.py) | 11/0 | 11/0 | 10/0 | 40/0 | 24/0 |
| [Saraid_Trix](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/trix_strategy.py) | 32/0 | 32/0 | 21/0 | 33/0 | 19/0 |
| [Saraid_DEMACrossover](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/dema_crossover_strategy.py) | 8/0 | 8/0 | 3/0 | 5/0 | 5/0 |
| [Saraid_TEMACrossover](https://github.com/Saraid10/Comprehensive-Stock-Backtester/blob/da3cdda81a1846ab5acfa53178fda92c7a110816/strategies/tema_crossover_strategy.py) | 6/0 | 6/0 | 3/0 | 14/0 | 6/0 |
| [HackDaily_s03_wiki_edit_proxy](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L389-L398) | 1/3 | 2/11 | 18/13 | 19/25 | 16/16 |
| [HackDaily_s11_intraday_momentum](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L567-L573) | 272/177 | 58/418 | 158/221 | 137/231 | 80/260 |
| [HackDaily_s29_stealth_vol](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L968-L977) | 1/3 | 2/11 | 40/22 | 22/25 | 18/29 |
| [HackDaily_s48_kurtosis_premium](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L1320-L1329) | 39/7 | 26/46 | 3/2 | 0/17 | 0/36 |
| [HackDaily_s12_fomc_drift](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L580-L592) | 70/20 | 11/67 | 18/40 | 22/38 | 11/46 |

## 验证证据

- 最终 15 条隔离初验 17.115 秒。全新发布 135.690 秒，趋势、周期、冲击各 768 根及截断 257、513 根，共 45 次完整与 90 次截断。三情景共 1,391 笔成交、1,021 次拒单。两档演示分别为 936/210、652/553。
- 独立原版与账本验证 84.521 秒。以 [原委托记录](../tools/web/tests/batch36_orders.txt) 重建平台成交日、方向、股数、开盘价、手续费、拒单、空头天数与逐日权益。45 组均匹配新隔离回放。记录的 LF 文本 SHA-256 为 `f9a1f6b7917590045eecefcc572c9d0a8f79a2f4e75d592f827dc6d28bc054c4`。
- 清单摘要 `cae9cce9dd4d4969a22de93d0578ea13e06ca9ee865bc102bcba906cd85e7e23`，共享四槽用时 212.678 秒。HTTP 两路 32.351 / 30.478 秒，Chromium 两路 149.701 / 129.197 秒，隔离 HTTPS 测试站及鉴权拉取执行器两路 212.667 / 190.756 秒。三入口默认演示各 652 笔，浏览器另跑 1 万档，V2 每条 6 个场景合计 90 个通过。滑点未建模，私有远端默认关闭。

- 风险说明实测首次与核心回归并行时，等待管理页首项提示超过 12 秒。原命令保持时限重跑 106.987 秒，15 条在管理页和 Studio 均逐字匹配。云端另通过 81 项核心、38 项专项回归、CLI 复现和两个固定源共 26 条归属复核（含上批 11 条）。

## 复现

A、B 依次指上述固定版本的 Saraid10、LolStar123 Git 目录，D 指临时目录。

```sh
python tools/import_daily36.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 604bbf6 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily36.py "$A" "$B" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-045.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk36
```
