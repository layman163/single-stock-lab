# 第十批 · Gekko 方向信号与 quantstrat 日线策略

从 `8e48908` 的 313 个可运行开源来源追加 9 条，保留旧 ID、参数、撮合、私有远端默认关闭设置和既有报告。统一管理入口可见 29 条原生、322 条开源，共 351 条。开源目录 374 条中，279 条演示成交、43 条演示无成交、52 条排除。沿用之前的同规则合并口径，319 条可运行独立规则中 276 条有演示成交，43 条无演示成交。按此口径距 1000 条仍差 681 条。未计入原生策略、参数变体、排除项和研究候选。

## 来源与信号

[Gekko](https://github.com/askmike/gekko/tree/ff5698f1ae6329bab5729f145c35a74161e82bac) 固定在 ff5698f，MIT，版权归 Mike van Rossum。[第 18 分片](../tools/web/static/opensource-strategies-018.json) 按条目保留源码链接、主要作者、授权通知和策略、指标、配置、基础调度代码及许可原文的 SHA-256。保留版权人姓名和年份，联系地址的 @ 显示为 [at]。下表采用 git 文件历史和原文件署名。数字为成交笔数，演示 1005 根，其余各 768 根。

| 规则 | 主要贡献人 | 演示 | 趋势 | 周期 | 冲击 |
| --- | --- | ---: | ---: | ---: | ---: |
| DEMA | Mike van Rossum、Paulovms | 17 | 10 | 40 | 26 |
| PPO | Christian Eiden / cykedev | 82 | 41 | 39 | 39 |
| TSI | Niklas Buschmann | 11 | 8 | 22 | 12 |
| varPPO | Niklas Buschmann、Paulovms | 35 | 24 | 31 | 23 |
| TMA | Benny Neugebauer | 24 | 11 | 13 | 14 |
| CCI | consp | 11 | 8 | 4 | 6 |
| StochRSI | Samuel Thompson、askmike | 147 | 44 | 41 | 65 |
| UO | Niklas Buschmann | 11 | 8 | 16 | 12 |
| quantstrat SignalZero | Peter Carl、Dirk Eddelbuettel、Brian G. Peterson、Jeffrey Ryan、Joshua Ulrich | 10 | 7 | 37 | 25 |

- Gekko 仅适配策略模块发出的方向建议。使用 config/strategies 的 TOML 默认值和 config/plugins/tradingAdvisor.toml 的 25 根预热。baseTradingMethod 覆盖策略自报的预热长度。原配置每根 60 分钟，移植按日线，收盘更新并检查，下一开盘 long 买一股、short 平仓。重复同向建议不重复下单。
- DEMA 使用 SMA 减双指数均线的绝对差。PPO 取百分比差减信号线，需两次同向越界，中性保留计数。TSI 取两层 EMA 的动量与绝对动量之比。varPPO 用百分比柱值改变 TSI 的上下阈值，重叠时按源码优先判断买入。TMA 在 7、25、99 期均线多头排列时入场，相邻两对均线方向不一致时退出。CCI 采用 90 根典型价格。StochRSI 需要连续三根确认，中性清零。UO 首根前收取零，以 4、2、1 加权三个窗口。
- [Gekko 纸面交易插件配置](https://github.com/askmike/gekko/blob/ff5698f1ae6329bab5729f145c35a74161e82bac/config/plugins/paperTrader.toml) 单独列有 maker/taker 0.25 与 slippage 0.05。这些是模拟账户配置。方向模块本身不指定下单数量及滑点。平台未复刻纸面账户的初始资产、全钱包转换或成本；平台回放每次一股，单边手续费 0.05%，滑点未建模，不能视作原交易所收益或真实零滑点。Sidechair 指定 tick 滑点的策略继续排除。
- [quantstrat demo/macd.R](https://github.com/braverock/quantstrat/blob/1114e4a1a8a3b68d2fb7a62b52d743cbc5e4b39f/demo/macd.R) 使用项目 DESCRIPTION 指定的 GPL-3，原文件带作者和 GPL 通知。[第 19 分片](../tools/web/static/opensource-strategies-019.json) 为日线移植，授权全文见仓库 [LICENSE](../LICENSE)。参照 [TTR 的百分比 MACD](https://github.com/joshuaulrich/TTR/blob/76e5618e4a714f190519ee98da6de3234cf7d8b5/R/MACD.R) 与 [EMA 初始化](https://github.com/joshuaulrich/TTR/blob/76e5618e4a714f190519ee98da6de3234cf7d8b5/src/moving_averages.c)，取 12、26 期 EMA 百分比差的 9 期 EMA。只在严格大于零的布尔值由假变真时买 100 股，小于零同理清仓。与 Gekko PPO 的柱值持续确认不同。原代码注释中的追踪止损不启用。平台按下一开盘成交，原 R 示例的资金和价格选择不随之复现。

## 验证范围

9 条均经 Studio 隔离器复验及 HTTP 回放，演示共 348 笔、零拒单。三种合成行情分别比较 257、513 根前缀与 768 根完整回放，54 对逐日权益和成交一致。独立 pandas 向量计算、次日开盘账本复核 626 笔日期、方向、数量、价格、手续费和 20736 个权益值。原始 JavaScript 和 R 无需执行，不能据此声称复现了原平台的回测。去重同时检查适配器 AST、人工核对信号结构和已有三行情证据中的方向轨迹。历史中未存三行情证据的来源仅可用静态和人工判断。

实际 Chromium 从工作台策略库检索并打开 9 个 Studio 入口，逐条回放与目录成交数一致。临时 HTTPS 环境中，前端禁用本地隔离器，独立拉取进程通过 V2 完成 9 条策略的 54 个场景。每条均核对快照哈希、全区间前缀和缺失滑点标识，私有远端保持关闭。143 条已有来源 SHA-256 的移植均用对应的固定 Git 对象重新生成并核对。

其他固定候选包括 [Pinkfish](https://github.com/fja05680/pinkfish/tree/46e9c69258623d500c1cc5d2898dc5fcf4c83563) 的同收盘成交和区间末强平示例、[Zenbot](https://github.com/DeviaVir/zenbot/tree/52872fb4b5f9d10e2f891d95daec05da0b721ceb) 的 maker 模拟与滑点配置、[StockSharp](https://github.com/StockSharp/AlgoTrading/blob/9f5399bf157389b78e94e2aad916e4e26531dde7/LICENSE) 的专有许可。未计入这些来源。quantstrat 的 bee.R 单独标注 GPL-2，本批也未纳入。

## 复验

在支持 Bubblewrap、seccomp 和 Studio 依赖的 Linux 云端，按上述固定提交准备 Git 源码。前五个源码目录沿用第九批。当前分支的全目录审计还需[第十一批](oss-round11.md)的 AI 和 PTS 目录。发布前的候选检查可用如下命令。输出文件需要是空路径或与本次内容一致的断点。

```sh
python tools/import_gekko_signals.py "$GEKKO" /tmp/g10.json
python tools/import_quantstrat_signals.py "$QUANTSTRAT" /tmp/q10.json
python tools/validate_bulk_strategy_catalog.py validate /tmp/g10.json /tmp/q10.json --results /tmp/round10.jsonl --workers 2
python tools/verify_causal_ports.py /tmp/round10.jsonl
# NAMUAN、CRYPTO49ER 见第十二批固定来源。
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE" "$GEKKO" "$QUANTSTRAT" "$AI" "$PTS" "$NAMUAN" "$CRYPTO49ER"
python tools/verify_fmz_http.py --daily10
python tools/verify_daily_hub.py
node tools/verify_daily_ui.cjs
python -m unittest discover -s tools/web/tests -p test_daily_advice.py -v
```

浏览器脚本需 Playwright 和 Chromium，通过工作台目录中的实际链接打开 Studio 并执行演示回放。V2 脚本使用临时证书和临时库，通过回环 HTTPS 启动独立拉取进程。使用离线演示数据和模拟会话，不访问线上服务。
