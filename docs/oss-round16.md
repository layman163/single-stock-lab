# 第十六批日线规则与独立回放

基于 `0be3b10` 的[分片 025](../tools/web/static/opensource-strategies-025.json) 新增 24 条，17 条在 1005 日演示成交，7 条仅在其他合成行情成交。开源目录共 501 个来源，52 个排除，449 个可运行。沿用之前合并三组重复项的统计，保守计 446 组，386 组演示成交、60 组演示无成交。原生另计。三类行情的成交日期和方向不能证明任意行情上的数学独立性。

## 许可与实际执行

[Yeon Lee 的交易函数](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/strategies/talib_indicators.py) 使用 [MIT](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/MIT_LICENSE.txt)。每份代码保留通知、作者、固定链接和修改说明。原文件 SHA-256 为 `f980cfb0fe82dd6f29720fdbb61d6e5a554874a72bdf8f801330578d8f59df4d`，另存许可及[仓位配置](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/control.py#L217)摘要。导入器仅静态截取函数。原版与适配器分别在 Bubblewrap、seccomp 和资源限制下执行。

每根仅输入已收到的 OHLCV。每个买卖判定与上游 simulate_strategy 一起使用，买量取现金与净值 10% 按收盘价折整股的较小值，卖出已有股数的一半向下取整且至少一股。可连续加减仓。形态值为正买、负卖、零等待，未增加趋势过滤，未按信号强度改变股数。下一开盘工作台市价撮合，单边费率 0.05%，不预留费用及跳空资金。没有模拟组合排名、实盘路由或额外滑点，不代表上游历史收益。SAR 的零加速值按原文保留，方差绝对阈值对价格单位敏感。

## 分流与去重

195 个固定函数中已有 49 个发布，21 个因之前的依赖、资源、数值或样本问题不重试。这次逐日隔离检查其余 125 个。28 个三行情无成交，29 个仅单向成交，10 个有早期缺值或过早交易疑问，6 个方向等价，2 个稀疏，24 个近似或未选。26 条完成初验后，发布器又挡下 RSI 和 TRIX 两个与旧入口忽略大小写后重名的实现，保留旧 ID。最终 24 个入选，均在三行情合计有买有卖。保留一份十日变化方向，排除四个收益率别名。PPO 与 APO 同向，回归角与斜率同向。剔除均线替换、MACD 近似版本及相近的形态变种。三内、三外分别要求后续实体确认，与两根孕线、吞没的触发时点和判据不同。十字星需要跳空，内包假突破另有确认路径。每条与既有可比方向轨迹比对，并检查全部 73 条同源规则的三行情委托不重复。

演示初始资金 100000，合计 3514 笔，7 条规则合计拒单 41 次。下表末三列为每种 768 日行情的成交数。独立账本按[逐日整股委托](../tools/web/tests/ampyfin_followup.txt)重建现金、持仓、成交日、股数、价格、费用、拒单和每日权益。每行依次是原函数主名、行情和 768 个有符号股数，空字段表示零。每次完整回放再核对 257 和 513 日两个前缀。

| 函数 | 规则 | 演示成交 | 拒单 | 趋势 | 周期 | 冲击 |
|---|---|---:|---:|---:|---:|---:|
| BBANDS | 二十日布林外轨反转分批调仓 | 87 | 0 | 81 | 141 | 116 |
| SAR | 零加速抛物线转向位上下调仓 | 33 | 0 | 22 | 43 | 36 |
| APO | 十二与二十六日简单均价差方向 | 145 | 5 | 124 | 408 | 320 |
| AROONOSC | 十四日近高近低时距差方向 | 204 | 2 | 166 | 424 | 390 |
| MACD | 指数差相对信号线的柱值方向 | 603 | 5 | 359 | 435 | 414 |
| MFI | 量价资金流低于20买高于80卖 | 0 | 0 | 107 | 307 | 76 |
| MINUS_DI | 负向动向值低于20买高于25卖 | 219 | 4 | 136 | 404 | 257 |
| MOM | 十日收盘净变化方向 | 538 | 10 | 215 | 448 | 490 |
| PLUS_DI | 正向动向值高于25买低于20卖 | 197 | 7 | 152 | 375 | 269 |
| STOCH | 五日随机慢K低于20买高于80卖 | 660 | 0 | 128 | 413 | 215 |
| ULTOSC | 三窗口买压低于30买高于70卖 | 124 | 0 | 52 | 116 | 45 |
| WILLR | 十四日威廉值低于负80买高于负20卖 | 130 | 0 | 108 | 449 | 288 |
| CDL3INSIDE | 三内升降确认后分批调仓 | 0 | 0 | 5 | 9 | 2 |
| CDL3OUTSIDE | 三外升降确认后分批调仓 | 13 | 0 | 29 | 25 | 38 |
| CDLBELTHOLD | 捉腰带线方向分批调仓 | 0 | 0 | 50 | 44 | 38 |
| CDLDOJISTAR | 跳空十字星反转分批调仓 | 0 | 0 | 13 | 13 | 18 |
| CDLENGULFING | 实体吞没方向分批调仓 | 13 | 0 | 61 | 49 | 73 |
| CDLHARAMI | 孕线反转分批调仓 | 0 | 0 | 57 | 45 | 43 |
| CDLHIKKAKE | 内包线假突破与确认分批调仓 | 36 | 0 | 94 | 64 | 81 |
| CDLLONGLINE | 长实体短影线方向分批调仓 | 0 | 0 | 88 | 92 | 76 |
| CDLSPINNINGTOP | 纺锤线实体方向分批调仓 | 130 | 0 | 206 | 172 | 200 |
| CDLXSIDEGAP3METHODS | 缺口三法方向分批调仓 | 1 | 0 | 3 | 5 | 11 |
| LINEARREG_INTERCEPT | 收盘相对十四日回归起点 | 381 | 8 | 197 | 431 | 430 |
| VAR | 五日价格方差高于20买低于10卖 | 0 | 0 | 9 | 0 | 110 |

云端原版筛查 76.98 秒，26 条首次工作台验证 24.20 秒，24 条全新发布回放 166.71 秒，含 72 次完整回放和 144 次截断核验。独立账本使用本轮新生成的完整回放，校验请求、策略 ID 和回放内容哈希。最终三种入口使用同一清单、每种两路、共享四个工作槽，不跑基准。

## 重现方式

在包含这批提交的独立工作树上，令 A 为上游固定 SHA 的 Git 仓库，D 为空的私有临时目录。核对分片前，发布步骤需要在基线目录副本上执行，避免在已经包含新分片的目录重复发布。最终分流清单 SHA-256 为 `f916774b5521e82be8557fedf5e83a80b1f2133e7e4a55e5a34617a530edd211`。移除 --followup 保留第十五批命令行选择。统一审计工具覆盖两批。

```sh
python tools/import_ampyfin.py "$A" "$D/intake.json" --followup --inventory "$D/inventory.json"
python tools/validate_bulk_strategy_catalog.py validate "$D/intake.json" --results "$D/v.jsonl" --workers 3
git archive 0be3b10 tools/web/static | tar -x -C "$D"
python tools/validate_bulk_strategy_catalog.py publish --root "$D/tools/web/static" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/release_batch.py freeze "$D/plan.json" "$D/tools/web/static/opensource-strategies-025.json" --inventory "$D/inventory.json"
python tools/verify_ampyfin.py "$A" "$D/refs" --followup --scan --manifest "$D/plan.json" --proof-dir "$D/proofs"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```

## 其他来源

[July Backtester](https://github.com/zachisit/july-backtester/tree/eceaa51a9b2e5c756a7d64b7c5d1d6b20048f472) 为 MIT。可继续研究量权 RSI、均线反弹、通道收缩等日线插件。[默认配置](https://github.com/zachisit/july-backtester/blob/eceaa51a9b2e5c756a7d64b7c5d1d6b20048f472/config.py) 含 5 基点滑点、每股 0.002 佣金、成交量上限和入场止损检查，暂不适配。[LambdaForge](https://github.com/vishwakt/LambdaForge/blob/21390da7b82458a42fc8717f2a393024cb228c63/tools/backtest.py) 按成交时开盘价折股，未直接移植。上批 Finance 的下一开盘分数股和 CrazyAlgo 的连续目标权重也不能直接替换成收盘价折股。这些项目仅作后续研究，均未计数。
