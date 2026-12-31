# 第 35 批 · 三库单股目标权重

基于 [2b9456b](https://github.com/layman163/single-stock-lab/commit/2b9456b4940ef121f0061acf941b18c0dd31630c)。[分片 044](../tools/web/static/opensource-strategies-044.json) 新增 25 条，23 条演示有成交，两条仅在合成行情成交。689 项中演示成交 559 条、演示无成交 78 条、排除 52 条。637 条可回测。合并三对历史重复后保守计 634 组，其中 556 组演示成交。距 1,000 组尚差 366 组。

**满仓拒单是本批主要限制。** 10 万演示中 13 条拒单多于成交。QSP 的 RSI 反转在 1 万演示最低权益约 544，10 万演示约 5,094。QuantiHack 的高低价波动切换在周期行情最低约 4,958，初始 10 万。样本没有零或负权益，未模拟强平、借券或滑点，空头可能产生负权益。成交稀疏及严重偏离目标的策略只宜用于研究，不能据此推断可投资收益。

## 筛选及排除

- 复核上批 23 个缓存入口。AURORA 的命令行均线、突破、RSI 等与已有信号接近，规则引擎仍需指定配置。另有回测图表与笔记、参数矩阵、集成条件、机器学习及缺乏独立委托的信号片段等，本次未从这些入口入库。Wenhao Xiao 的 [HurstExponent](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/hurst_exponent.py) 用原版逐一隔离计算三组 768 根行情，三路合计 11.564 秒，非零信号均为零。未调阈值，未纳入 ML 模块。
- GitHub 针对策略库规模、日线信号和目标仓位的 MIT Python 检索，去掉既有缓存后得到 201 个仓库名。初筛后读取 101 棵源树，51 库命中 322 条静态函数记录，包括重复、指标和辅助代码。没有把搜索结果直接当成有效规则。
- 选中三个项目，29 个不同候选进入动态核验。Ozsoy 的通道高低点单向规则与历史 Huo 通道过近，不计。QSP 的 efficiency_regime 虽通过目标权重核对，但三组独立账本预计拒单 207、231、165 次，实际为 216、114、179 次，原因尚未查明，整条排除。QuantiHack 的 s42 三行情全无成交，s35 只有周期情景 3 笔且接近既有高点动量，均未纳入。其他需多资产、外部指数、预知月底或连续模型依赖的候选未移植。
- 本批保留不同入场、退出与状态逻辑。Ozsoy 的 ATR 用昨日简单均价及简单平均振幅，仅做多，跌破前中线退出。Keltner 采用指数中线和递推振幅。QSP 的 ATR 上下轨允许直接反手，退出改看当日中线。QSP 的收盘通道则先判断双向长窗反手，再判断短窗平仓。QuantiHack 的弱势缩量、放量超卖和资金流背离虽共用持仓状态机，量价条件与退出各异。没有把相同信号的参数网格拆开计数。三行情成交日期与方向签名对本批和已有签名去重，历史缺签名条目仍有漏判可能。

## 固定来源与执行口径

[导入器](../tools/import_daily35.py) 校验 Git 提交及许可文件哈希。每份移植代码保留完整 MIT 授权、作者、修改声明与固定原文件链接。分片记录相关文件 SHA-256。[原版验证器](../tools/verify_daily35.py) 只在 Bubblewrap 和 seccomp 隔离内执行源代码。

| 来源及授权 | 数量 | 真实原版语义 |
| --- | ---: | --- |
| [Enes Taha Ozsoy · MIT](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/LICENSE) | 8 | 保留策略模块和 [backtester.py](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/backtester.py) 的收益、现金利率及回测函数，按语法树跳过下载和注册表。多头或空仓，次日生效并按持仓变化扣 10 基点。波动定额使用连续 target_position，未降为二值。 |
| [ludoonchart · MIT](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/LICENSE) | 6 | 执行原模块和 [qsp/core.py](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/core.py)，多空权重，预热缺值为空仓，次日收益，目标变化当日计费，默认零成本。OU 模型逐日拟合可见的 120 个对数价格。 |
| [LolStar123 · MIT](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/LICENSE) | 11 | [原始单文件](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py) 按语法树提取选中函数及依赖，跳过联网和绘图。在 bt_single 入口记录目标再调用原函数，次日收益，当日变化扣 1 基点，首日差分为零。只取原来仅使用 SPY 的规则，以所选标的替换同一输入。只移植实际量价与日期判断，不赋予新闻或真实资金流含义。 |

三类行情均对照原版 768 根及 257、513 根独立截断，逐日比较流式目标。完整行情比较原版默认、零成本及 200 基点压力，QSP 默认即为零，另测 10 基点。成本只进入收益核算，未参与信号决策。原版均按收盘收益，平台按收盘权益乘权重除以价格向零取整，下一开盘按差额执行，单边 0.05%。未预留现金、降低目标或隐藏拒单。实际仓位可能持续偏离目标。原版与平台收益不可直接比较。

日周双趋势仅到周五或后续交易周才使用已结束周期。s10 从放量日之后三根暂停，s14 沿用最近可见周五收益，周一给目标后次开执行，s39 按每月观察顺序计数。指标计算时未取未来行情。不同计算库的浮点边界仍可能改变样本之外的临界判断。

## 成交与拒单

每格为成交笔数 / 拒单次数。两档演示分别合计 2,866 / 248 和 2,774 / 3,134。趋势、周期、冲击初始各 10 万，三类共 7,541 / 5,275。s28 与 s30 两档演示无成交，s30 的冲击情景有 10 次拒单且无成交。

| 规则和原文件 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Ozsoy_adx](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/adx.py) | 35/17 | 18/179 | 12/173 | 49/70 | 31/59 |
| [Ozsoy_atr_long](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/atr_breakout.py) | 50/23 | 17/336 | 9/176 | 50/133 | 28/86 |
| [Ozsoy_keltner](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/keltner.py) | 34/18 | 15/269 | 6/164 | 51/73 | 15/145 |
| [Ozsoy_cci](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/cci.py) | 33/8 | 36/106 | 24/9 | 36/199 | 12/265 |
| [Ozsoy_stochastic](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/stochastic.py) | 18/7 | 24/23 | 17/7 | 57/59 | 21/261 |
| [Ozsoy_multi_timeframe_trend](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/multi_timeframe_trend.py) | 22/4 | 17/164 | 14/28 | 49/29 | 29/44 |
| [Ozsoy_regime_filtered_trend](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/regime_filtered_trend.py) | 16/4 | 18/114 | 17/19 | 45/42 | 26/13 |
| [Ozsoy_volatility_targeted_momentum](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/volatility_targeted_momentum.py) | 416/0 | 486/0 | 298/0 | 301/0 | 272/0 |
| [QSP_ts_momentum](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/trend.py) | 298/4 | 308/160 | 406/62 | 505/9 | 483/28 |
| [QSP_donchian_breakout](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/trend.py) | 391/6 | 387/340 | 332/154 | 229/5 | 239/61 |
| [QSP_zscore_reversion](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/mean_reversion.py) | 218/3 | 261/23 | 224/6 | 278/41 | 207/171 |
| [QSP_rsi_reversion](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/mean_reversion.py) | 253/2 | 393/4 | 264/0 | 184/206 | 150/189 |
| [QSP_atr_breakout](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/regime.py) | 441/36 | 417/392 | 349/213 | 383/174 | 302/171 |
| [QSP_ou_reversion](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/mean_reversion.py) | 55/2 | 57/22 | 44/9 | 156/11 | 308/8 |
| [QuantiHack_s08_media_pessimism_reversal](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L497-L512) | 73/17 | 27/101 | 3/4 | 6/18 | 0/5 |
| [QuantiHack_s10_attention_decay](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L541-L555) | 1/3 | 2/11 | 28/17 | 27/27 | 19/13 |
| [QuantiHack_s14_monday_reversal](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L618-L630) | 98/35 | 18/75 | 40/48 | 22/64 | 16/66 |
| [QuantiHack_s27_amihud_premium](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L935-L943) | 3/0 | 3/0 | 15/34 | 17/54 | 3/134 |
| [QuantiHack_s28_odd_lot_proxy](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L951-L961) | 0/0 | 0/0 | 27/17 | 55/37 | 14/247 |
| [QuantiHack_s30_vol_weighted_rsi](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L984-L992) | 0/0 | 0/0 | 6/0 | 3/3 | 0/10 |
| [QuantiHack_s31_mfi_divergence](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L998-L1007) | 29/2 | 27/27 | 15/12 | 0/21 | 0/0 |
| [QuantiHack_s32_range_compression](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L1014-L1022) | 2/0 | 3/8 | 3/1 | 2/3 | 4/19 |
| [QuantiHack_s34_parkinson_regime](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L1049-L1069) | 165/11 | 70/352 | 93/88 | 81/33 | 50/160 |
| [QuantiHack_s38_round_number](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L1140-L1149) | 104/19 | 95/274 | 107/123 | 87/95 | 84/60 |
| [QuantiHack_s39_payday_effect](https://github.com/LolStar123/markets-backtesting/blob/c2096e8ef7a4b7b5d7ae53152152a13b316a9492/quantihack_alt_data_50.py#L1155-L1164) | 111/27 | 75/154 | 71/91 | 41/134 | 90/65 |

## 验收记录

- 披露定稿后初验 25.306 秒，发布时从头隔离重放 197.411 秒。75 条完整轨迹及 150 条截断轨迹核对逐笔成交与权益前缀。原版复跑及 75 组独立整股账本核对用时 11.598 秒，比较成交日、开盘价、方向、股数、费用、拒单、空头天数和逐日权益。[委托序列](../tools/web/tests/batch35_orders.txt) SHA-256 与初筛保留子集一致。
- 清单摘要 `8cb40782bf2d0615e785e267ff47d535fac15a096ec801bef09af310dd2d38cd`。四槽执行 326.122 秒，含命令初始化 332.057 秒。两路分别为 13 条和 12 条，HTTP 58.396 / 55.105 秒，Chromium 双预算 50 场 214.354 / 200.839 秒，V2 冻结版本 150 场 326.106 / 315.115 秒。三入口逐条覆盖，默认演示各汇总 2,774 笔。
- 三库原文件及移植源码审计分别通过 8、6、11 条。81 项核心测试、35 项专项和目录测试、CLI 实验复现通过。新测试覆盖委托序列与目标整股复算、周五休市时最近可见收益、月中起点、放量暂停期、年度动量跳月及 OU 预热。
- Chromium 在管理详情与 Studio 逐条确认 25 条完整风险说明可见且和目录原文一致，切换原生或新建策略后不残留。

## 复现

A、B、C 依次指上述固定版本的 Ozsoy、QSP、QuantiHack Git 目录，D 指临时目录。

```sh
python tools/import_daily35.py "$A" "$B" "$C" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 2b9456b tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily35.py "$A" "$B" "$C" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-044.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk35
```
