# 第十五批日线策略与批量验收

从 `a5ad99d` 增加[目录分片 024](../tools/web/static/opensource-strategies-024.json)。49 条均在隔离环境执行。46 条在默认演示数据成交，均价折价、振幅比和卡尔曼偏离仅在其他样本成交。目录累计 477 个来源记录，52 个排除，425 个可运行。沿用既有三组合并口径，保守计 422 组，其中 369 组演示成交、53 组无成交。原生策略另计。该口径不能证明所有市场上数学意义的独立性。

## 来源和边界

[Yeon Lee 的 AmpyFin](https://github.com/yeonholee50/ampyfin/tree/6c324e9ae386ea59bd230ff813cc68661c95dc40) 使用 [MIT 许可](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/MIT_LICENSE.txt)。导入器检查固定提交、许可和仓位设置文件。每份代码保留完整许可、作者和永久链接，目录保存原文件 SHA-256。仅抽取经过审阅的函数及其必要数量逻辑，无下载器、密钥、数据库、券商客户端或未经检查的启动器。

- 30 个来自上游标明停用的 [v2](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/strategies/archived_strategies/trading_strategies_v2.py) 与 [v2.1](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/strategies/archived_strategies/trading_strategies_v2_1.py)。原样使用返回动作和股数，包括强弱信号不对称的加减仓、卖出四分之一、半仓或全部。买量常以当日权益的 10% 为基数，部分强信号按 15% 计算。名称容易误导，例如 pairs_trading 实际用单股日收益标准分，phase_change 直接用收益和差分的反正切，Hull 实现使用简单平均，跨度使用当下可见的历史高低点。均按实际程序保留。
- 19 个来自[单策略模拟入口及买卖函数](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/strategies/talib_indicators.py)。每个包含具体方向判定、Hold 分支与原版 simulate_strategy。买单上限取当前现金与净值 10% 中的较小值，按收盘价折整股。卖单为现有股数的一半向下取整，至少一股。持续买信号可多次加仓。使用[交易端系数](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/control.py#L217)，不使用训练系数。高低价格贝塔在同一股票内部计算。未移植组合排名、跨股票资金约束、实盘执行或历史收益。
- 每根收盘更新一次，仅传入已到达的 OHLCV。11 个函数因取前一根、滚动窗口或整数转换，在明确的最初若干天没有定义。以原版逐根异常位置为准等待足够历史。参考端对任何其他异常或时间位置不符均拒绝验收，适配端不捕获运行错误。使用平台下一开盘市价成交、单边 0.05% 费用、不预留跳空资金。没有另加滑点。绝对阈值和高换手逻辑对单位、费用、极端值和零波幅敏感，合成样本通过不能保证任意行情或更长区间可用。

## 分流

三份源文件共 195 个命名实现。按文件与函数保存摘要和分流理由，可从固定仓库重新生成。61 个统一形态族、11 个外部依赖或高代价循环及 43 个重复或未选信号先不进入隔离初试。其余 80 个逐项在独立沙箱中用历史前缀调用。两个超出资源限制，两个三行情零成交，12 个缺失值或过早信号待查，四个单边或稀疏，三个窗口或数值边界待查，六个近似或不优先。51 个进入 Studio 演示回测。MIDPRICE 与 AVGPRICE 因靠近其他中点规则剔除。筛选按固定来源语义审阅，规则指纹、成交日期与方向再去重。未采用声明专有许可的 StockSharp 合集，未将其他引擎的短周期模板直接折为日线。

## 原始订单与回放

三种 768 日行情逐日运行上游代码，交易日历索引与适配端位置索引分开。原程序只在应用 Studio 的 Bubblewrap、seccomp、只读挂载和资源限制后执行。参考账本独立登记下一开盘成交、预审与跳空拒单、现金和持仓。[原始逐日委托](../tools/web/tests/ampyfin_orders.txt) 每行依次为函数、行情、768 个有符号整股数，空字段为零。额外从委托重建账本，核对 147 次完整隔离回放中的成交日、股数、价格、费用、拒单及每日权益。每次再运行 257 与 513 根，核对 294 个截断前缀。演示样本 1005 日、初始现金 100000，共 20314 笔成交。22 个规则合计 109 次拒单。

| 原函数主名 | 规则 | 演示成交 | 拒单 | 趋势 | 周期 | 冲击 |
|---|---|---:|---:|---:|---:|---:|
| rsi | 简单涨跌均值 RSI14 分级反转 | 124 | 0 | 71 | 232 | 132 |
| bollinger_bands | 双层标准差通道分级反转 | 148 | 0 | 102 | 339 | 207 |
| momentum | 十日与五十日均价比打分 | 106 | 3 | 82 | 127 | 102 |
| mean_reversion | 相对二十日均价的百分比折价 | 0 | 0 | 64 | 222 | 144 |
| triple_moving_average | 三均线方向与交叉分级调仓 | 146 | 0 | 103 | 316 | 210 |
| volume_price_trend | 量价趋势线对十五日均线分级 | 469 | 0 | 394 | 440 | 471 |
| keltner_channel | 真实波幅通道中线内外分层反转 | 360 | 0 | 168 | 461 | 387 |
| dual_thrust | 开盘价与四日双向区间评分 | 36 | 2 | 68 | 45 | 114 |
| hull_moving_average | 简单均线组合及其斜率分级 | 982 | 0 | 649 | 490 | 611 |
| dema | 双指数均线斜率与偏离联合评分 | 510 | 2 | 227 | 453 | 395 |
| price_channel | 前二十日中轨加减仓与下破清仓 | 305 | 4 | 117 | 288 | 286 |
| mass_index | 双平滑振幅比阈值穿越 | 0 | 0 | 38 | 0 | 0 |
| ultimate_oscillator | 七、十四、二十八日买压分段评分 | 249 | 4 | 83 | 235 | 131 |
| trix | 三重指数变动相对九日信号线的区间评分 | 146 | 1 | 240 | 383 | 290 |
| williams_vix_fix | 高点回撤对自身均值和上轨分级 | 947 | 0 | 550 | 567 | 522 |
| dpo | 滞后收盘偏离历史最大幅度归一化 | 784 | 0 | 229 | 395 | 206 |
| schaff_trend_cycle | 指数差双重区间归一化 | 279 | 1 | 161 | 232 | 220 |
| volume_weighted_macd | 成交量加权价的指数差交叉 | 14 | 0 | 35 | 41 | 29 |
| relative_vigor_index | 实体与振幅均值之比穿越信号线 | 988 | 0 | 742 | 571 | 744 |
| kauffman_efficiency | 二十日方向效率阈值分级 | 436 | 0 | 245 | 467 | 144 |
| phase_change | 收益与一阶差的相角变化叠加动量 | 117 | 0 | 77 | 55 | 79 |
| volatility_breakout | 波幅通道突破与放量判别 | 144 | 4 | 101 | 358 | 191 |
| momentum_divergence | 十四日价格与强弱指标背离反转 | 119 | 2 | 63 | 13 | 15 |
| bollinger_band_width | 标准差通道内相对位置顺势分级 | 149 | 7 | 67 | 196 | 170 |
| force_index | 价差乘量平滑后按绝对力度分级 | 282 | 21 | 179 | 199 | 205 |
| ichimoku_cloud | 区间转换线、基准线与跨度分级 | 307 | 0 | 194 | 367 | 357 |
| euler_fibonacci_zone | 二十日区间取模分区反转 | 244 | 0 | 76 | 255 | 222 |
| pairs_trading | 单股日收益标准分分级反转 | 376 | 0 | 222 | 255 | 145 |
| kalman_filter | 卡尔曼估计偏离百分比 | 0 | 0 | 15 | 44 | 61 |
| simple_trend_reversal | 连续两日或三日同向后分级反转 | 557 | 0 | 261 | 297 | 306 |
| HT_TRENDLINE | 收盘相对希尔伯特瞬时趋势线 | 398 | 1 | 130 | 383 | 300 |
| KAMA | 收盘相对考夫曼自适应均线 | 519 | 5 | 221 | 422 | 314 |
| MAMA | 收盘相对梅萨自适应均线 | 567 | 2 | 339 | 486 | 534 |
| ADX | 趋势强度高于25加仓低于20减仓 | 127 | 8 | 11 | 46 | 152 |
| AROON | 阿隆上下线分别越过70，上线优先 | 196 | 6 | 157 | 409 | 345 |
| BOP | 开收盘力量正负调仓 | 1003 | 0 | 754 | 726 | 767 |
| CCI | 典型价顺势指标突破正负100 | 140 | 5 | 126 | 384 | 237 |
| CMO | 钱德动量突破正负50 | 128 | 6 | 97 | 77 | 20 |
| STOCHRSI | 随机强弱快线低于20买入高于80卖出 | 897 | 0 | 520 | 459 | 538 |
| AD | 累计资金流向正负分批调仓 | 115 | 0 | 62 | 109 | 54 |
| ADOSC | 资金流向快慢指数差正负调仓 | 919 | 5 | 347 | 478 | 450 |
| OBV | 累计能量潮相对零轴调仓 | 97 | 1 | 21 | 111 | 54 |
| HT_DCPHASE | 希尔伯特主周期相位正负调仓 | 523 | 14 | 268 | 277 | 325 |
| HT_PHASOR | 希尔伯特同相分量正负调仓 | 971 | 0 | 449 | 463 | 632 |
| HT_SINE | 希尔伯特正弦线正负调仓 | 940 | 0 | 382 | 399 | 490 |
| MEDPRICE | 收盘相对当日高低中点 | 1002 | 0 | 758 | 732 | 767 |
| BETA | 五日高低价贝塔值相对一调仓 | 994 | 0 | 314 | 321 | 412 |
| LINEARREG | 收盘相对线性拟合终点 | 989 | 0 | 723 | 560 | 720 |
| LINEARREG_SLOPE | 线性回归斜率正负调仓 | 465 | 5 | 193 | 437 | 419 |

## 共用清单的验收命令

以下命令在仓库根目录执行。需要已安装 Studio 依赖、Chromium 和 Playwright 的 Linux 环境与可用的 Bubblewrap。A 指向上述固定提交的 Git 仓库。临时队列、私有缓存和回放文件保留在仓库外。已入库 ID 会被发布器跳过，不能据此声称重新产生了回放。

```bash
D=$(mktemp -d)
python tools/import_ampyfin.py "$A" "$D/candidates.json" --inventory "$D/review.json"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates.json" --workers 3 --results "$D/daily.jsonl"
python tools/release_batch.py freeze "$D/plan.json" tools/web/static/opensource-strategies-024.json --inventory "$D/review.json"
python tools/release_batch.py run "$D/plan.json" "$D/result.json" --workers 4 --hub 2 --ui 2 --http 2
python -m unittest discover -s tools/web/tests -p test_release_batch.py
```

要从干净位置重建第十五批证据，可用当前已钉住新来源的清单和前 23 个分片建立临时副本，仅在副本中去掉最后一个分片的引用并还原此前计数。发布器要求来源已登记，禁止覆盖旧文件。

```bash
mkdir "$D/replay"
python - "$D/replay" <<'PY'
import json, shutil, sys
from pathlib import Path
src = Path("tools/web/static")
dest = Path(sys.argv[1])
name = "opensource-strategies.json"
catalog = json.loads((src/name).read_bytes())
catalog["chunks"] = catalog["chunks"][:23]
catalog["summary"] = dict(total=428, validated=326, noTrades=50, excluded=52)
for part in catalog["chunks"]:
    shutil.copyfile(src/part["file"], dest/part["file"])
(dest/name).write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$D/replay" --results "$D/daily.jsonl" --workers 3 --proof-dir "$D/proofs"
cmp "$D/replay/opensource-strategies-024.json" tools/web/static/opensource-strategies-024.json
python tools/verify_ampyfin.py "$A" "$D/refs" --manifest "$D/plan.json" --proof-dir "$D/proofs"
```

- `freeze` 可同时接收多个已发布分片，核对每条目录内容，拒绝空集、重复 ID、排除项和任意差异。可选队列提供逐项来源、筛选原因及拟入库 ID，必须与清单覆盖一致。源文件、适配代码、参数、演示设置、股票引擎、工作台、验证器、Python 及计算库版本共同决定能否复用。版本摘要用于一致性检查，不能代替软件签名。
- `run` 使用一个有界工作池。HTTP、浏览器和 V2 分别按清单分片，记录耗时、失败、版本或运行计数，核对每阶段无重复、遗漏或多余 ID。原来的框架选项继续可用。后续新来源直接传清单，三个入口无需再补框架名及数量。独立账本仍需按来源实现原版信号与数量的核对。
- 每个 V2 进程建立回环 HTTPS 会话、单独的临时库及认证拉取进程，按每组至多六条的任务运行，逐条核对版本、六个成功结果、第一行前缀和未支持的滑点。每个浏览器进程建立独立服务，复用自己的浏览器和上下文，每条重新打开策略页，核对入口、源码、参数及两档资金的实际响应，标准档再核对成交、拒单。请求只走回环地址。
- 可选 `--benchmark 10` 对按清单摘要确定的相同十条先各一路后各两路实跑。仅复用本进程第二轮通过的相同条目，剩余项继续实跑，HTTP 覆盖全部。基准报告写在结果旁边。默认不做重复基准。JSONL 断点只供初筛，旧版断点或运行环境变化需使用新路径。发布仍强制全新演示和完整截断回放。账本缓存只复用同轮完整结果，读取前重验 ID、合成输入和回放 SHA-256，不能代替发布验证或最终 CI。

## 后续来源队列

以下只完成静态筛查，未纳入任何可运行计数。避免下一轮重复检索。

- [Shashank Vemuri / Finance](https://github.com/shashankvemuri/Finance/tree/20799035c34de202818afdefd13600d2594dbcd8/src/finance/strategies)，MIT。优先核对 lag_reversal 的双向目标、ribbon_trend 的两组均线完全分离和 ichimoku_trend 的滞后云层。需保留无信号时目标归零的语义。
- [CrazyAlgo / technical-analysis-strategies](https://github.com/CrazyAlgo/technical-analysis-strategies/tree/49497e6183f8d6278365457a631fbeb87ba14fb3/src/technical_analysis/strategies)，MIT。优先核对整根跳空和累计 VWAP 回踩。需核准原始仓位解释及累计起点，排除常见交叉变体。

## 四核云端实测

单路组让 V2 与 Chromium 各运行一路，双路组各两路。两组使用同一份十条清单，每条均含 V2 六行和 Chromium 双资金档。按并发分片最慢一路的墙钟时间计，启动、真实回测和清理均在内。两次逐 ID 返回的摘要字段完全相同。前后各测一次，受机器负载影响，不推断所有来源都能达到同样收益。

| 验收 | 单路秒 | 双路秒 | 耗时减少 | 单路条/分钟 | 双路条/分钟 |
|---|---:|---:|---:|---:|---:|
| V2 | 192.263 | 131.269 | 31.7% | 3.12 | 4.57 |
| Chromium | 107.365 | 73.731 | 31.3% | 5.59 | 8.14 |

两阶段并行的整组时间从 192.265 秒降至 131.278 秒。双路实测有收益，本批沿用。正式执行时可省略基准，两路直接跑完整清单。此次保留双路的十条验收，余下 39 条分成 20 和 19 条，HTTP 另验 49 条。每个阶段完成后校验预期 ID 集与实测 ID 集相等。共用池上限为四，不改生产端并行数或 worker 协议。

原始筛查 80 项约 95.6 秒，51 条首次隔离检查和演示约 71.7 秒。49 条新鲜发布回放约 344.9 秒。独立账本连同固定源校验约 9.2 秒。单条断点重入 0.325 秒，首次检查 3.509 秒，改动来源摘要后旧断点被拒绝。旧版参考程序重新生成上批订单夹具，逐字节一致。
