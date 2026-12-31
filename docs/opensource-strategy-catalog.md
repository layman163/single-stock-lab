# 开源策略目录

[第四十三批 MingCe](oss-round43.md) 记录原账户含税费整手算股、低资金零成交及次开回放差异。

[第四十二批 QuantSim 与 StocksX](oss-round42.md) 记录目标权重、收盘止损、成本差异、成交稀疏与高拒单。

[第四十一批 StocksX 日线规则](oss-round41.md) 记录实际输入、账户模型排除原因、双预算及低权益风险。

[第四十批 StocksX 日线目标](oss-round40.md) 记录实际量价输入、仅探针成交、低权益及拒单风险。

[第三十九批日线目标](oss-round39.md) 记录修复版部分成交、双预算账本及旧演示计数的显示口径。

[第三十八批收盘方向与全额持仓](oss-round38.md) 记录原版方向和交易核对、双预算拒单与最低权益。

[第三十七批单股事件策略](oss-round37.md) 记录原版收盘账本、部分卖出费用、仅探针成交与双预算验证。

[第三十六批事件委托与日线权重](oss-round36.md) 记录原版收盘算股、次开执行、稀疏样本及满仓拒单。

[第三十五批三库目标权重](oss-round35.md) 记录原始成本、整股映射、拒单与低权益风险。

[第三十四批日线残差与量价规则](oss-round34.md) 记录单股计算边界、原始费用、样本稀疏和逐笔验收。

[第三十三批日线统计与量价方向](oss-round33.md) 记录三档成本对照、双预算、稀疏样本和独立账本。

[第三十二批日线多空方向](oss-round32.md) 记录原引擎仓位和费用对照、两档演示及三行情成交。

[第三十一批原始委托与方向](oss-round31.md) 记录三库原版验证、低资金拒单及三行情账本。

[第三十批日线目标权重](oss-round30.md) 记录原版成本对照、标准化整股回放与拒单。

[第二十九批日线方向](oss-round29.md) 记录原版信号、日周时点及成本映射。

[第二十八批 SysStrat 初始资金目标股数](oss-round28.md) 记录目标股数与实际持仓的偏差、拒单及负权益场景。

[第二十七批 Quant Tools 仓位函数](oss-round27.md) 记录费用独立性与标准化研究回放。

[第二十六批 Pine 动量与目标波动率](oss-round26.md) 记录原信号、仓位与费用差异。

[第二十五批每日持仓与开盘反手](oss-round25.md) 记录研究方向、反手双笔委托和逐日账本。

[第二十四批 StockForge 日线权重](oss-round24.md) 记录原版权重、整股映射及满仓拒单。

[第二十三批日线形态规则](oss-round23.md) 记录双向触发对照、稀疏成交与原股数账本。

[第二十二批 MiniBT 双向信号](oss-round22.md) 记录五个配方的后端对照与独立账本。

[第二十一批 pandas 日线目标](oss-round21.md) 记录原版对照、拒单和受阻来源上限。

[第二十批的七个 MIT 来源](oss-round20.md) 记录跨库复筛、定额加仓与分批卖出验证。

[第十九批的六个 MIT 来源](oss-round19.md) 记录缓存复用、原始仓位、无成交样本和三类行情逐笔对照。

[第十八批的四个 MIT 来源](oss-round18.md) 记录跨仓库清点、小数股、空头、拒单与独立逐笔核对。

[第十七批的 Backtrader 日线规则](oss-round17.md) 记录两个 MIT 来源、仓位差异及原版委托复核。

[第十六批的二次筛选与日线委托](oss-round16.md) 记录 125 个原版函数的分流及 24 条新规则的逐笔对照。

[第十五批的 AmpyFin 交易规则及通用分批验证流程](oss-round15.md) 记录原版逐笔对照、筛选和多路实测。

[第十四批的日线系统、原版信号与缓存复验](oss-round14.md) 记录两套新来源的筛查、数量和执行差异。

[第十三批的用户交易规则与独立账本](oss-round13.md) 记录三份 MIT 来源、逐项成交和拒单。

[第十二批的分批建仓、独立订单和 Gekko 信号](oss-round12.md) 记录两种资金档的实际成交。

[第十一批的单股订单、方向信号与资金限制](oss-round11.md) 涵盖 ai_quant_trade 与 py-trade-signal。

[第十批的来源、成交、授权与复验说明](oss-round10.md) 记录了 Gekko 与 quantstrat 两组日线移植。

策略选择器的「开源策略」分类和 Python 策略编辑器的「开源策略库」读取同一个静态目录。可以按框架、策略类名、原始文件或兼容性搜索，逐个打开，或者将所有可运行策略一次性导入当前浏览器的「我的 Python」库。批量导入不会覆盖已经存在的策略版本，也不会启动交易或自动修改默认策略。

在未提供 Python 安全隔离的部署环境中，开源策略分类仍显示完整目录、来源及验证结果，但所有条目只链接原始源码，不显示执行或导入入口。原生规则和独立回测保持可用。

## 来源和许可证

| 来源 | 固定版本 | 范围 | 许可证 |
| --- | --- | --- | --- |
| [Backtrader](https://github.com/mementum/backtrader/tree/b853d7c90b6721476eb5a5ea3135224e33db1f14) | b853d7c | 官方 samples 下的 Python 文件和 backtrader/strategies 下的策略类：86 个文件、73 个策略类 | GPL-3.0-or-later |
| [Freqtrade strategies](https://github.com/freqtrade/freqtrade-strategies/tree/0e5ccccd543c2b1311b6efe829f419237cb5a26f) | 0e5cccc | 官方社区仓库的 34 个不同类型、可尝试单标的迁移的策略示例 | GPL-3.0-only |
| [QuantConnect LEAN](https://github.com/QuantConnect/Lean/tree/ea76fb1daa8687c7ea61be6a4dbef8e83d1b4827) | ea76fb1 | 三个不同的 Python 算法规则（日线移植）：延迟均线带、归一化 MACD、非对称容差 EMA | Apache-2.0 |
| [Freqtrade technical / QTPyLib](https://github.com/freqtrade/technical/blob/f843a2eee3e3d4dca72ddc023c85cae2f1961b4b/technical/vendor/qtpylib/indicators.py) | f843a2e | Freqtrade 移植需要的 QTPyLib 指标子集（不是独立策略） | Apache-2.0 |

每条目录记录包含原始源码的永久链接、许可证、策略类、迁移说明和验证状态。Backtrader 与 Freqtrade 的 GPL 源码保留其原许可证；Backtrader 原作者及版权声明随提取的源码保留。Freqtrade 策略版权归各原作者所有。LEAN 原始算法 Copyright 2014 QuantConnect Corporation；QTPyLib 指标原始版权 Copyright 2016-2018 Ran Aroussi，Freqtrade/technical 贡献者随后修改。本项目再次修改/移植以适配单标的回测。Apache-2.0 全文见 [许可证副本](licenses/Apache-2.0.txt)，GPL-3.0 全文见仓库 LICENSE。Apache-2.0 组件保留原始许可证及声明。

## 兼容性和验证

第一批固定版本合计 110 条：55 条产生合成成交，16 条完成但无成交，共 71 条可导入；39 条仅保留来源。第二批增加 67 条，其中 49 条有成交、5 条无成交，新增 54 条可导入；合计 177 条来源记录，104 条有成交、21 条无成交，共 125 条可导入；52 条未兼容。

- 「已验证」：真实调用平台现有 Bubblewrap + seccomp 隔离工作器，在同一组合成日线、初始资金 100,000、佣金 0.05% 下完成回测且有成交。
- 「无成交示例」：同一个隔离回测成功，样本上未成交，不代表策略有效或无效；仍可打开和导入，用其他数据研究。
- 「未兼容」：保留来源及具体原因，不提供可运行代码。多标的、实盘、专用经纪商、非日线和依赖特殊执行模型的示例不能直接迁移；原先的回测机制和默认策略保持不变。
- Freqtrade 移植只保留历史指标及开/平仓信号，每根已到达日线使用截至当时的数据；收盘止损和仓位调整并非原生交易所的 ROI、追踪止损、期货、杠杆和逐笔成交行为。LEAN 算法也不等同于完整的原引擎执行语义。所有记录不代表盈利能力，合成测试不构成收益比较或实盘就绪证明。
- 任何开源代码只允许通过现有隔离执行器运行；不运行原始启动器，不访问交易所 API，不自动下单，不绕过沙箱。

## 重建目录

在支持原有编辑器隔离运行的 Linux 上安装项目 studio 依赖，分别检出上表的四个固定版本，在仓库根目录运行：

```sh
python tools/import_backtrader_catalog.py /path/to/backtrader --workers 2
python tools/import_community_catalog.py /path/to/freqtrade-strategies /path/to/Lean /path/to/technical --workers 3
python -m unittest discover -s tools/web/tests -p 'test_opensource_catalog.py'
```

输出为 tools/web/static/opensource-strategies.json。生成器仅解析源码，运行验证在应用的隔离工作器内进行。无安全运行环境时拒绝发布未验证的策略；Backtrader 的 --inventory-only 仅用于枚举来源。

## 第二批：社区、高关注项目与股票实用策略

选取知名开源项目的具体策略逻辑，而不是参数微调刷数量。GitHub 关注度作为来源筛选线索，不是胜率、收益或风险证明；以下 Star 为 2026-12-31 核对的网页近似显示值。包含成熟框架示例、社区作者策略和可用单标的信号组件。

| 来源 | 固定提交 | 选择理由 / 范围 | 许可证 |
| --- | --- | --- | --- |
| [je-suis-tm/quant-trading](https://github.com/je-suis-tm/quant-trading/tree/611b73f2c3f577ac5b28aaa19ac8c43d3236c7a5) | 611b73f | 约 11.5k Star；AO、Heikin-Ashi、PSAR、RSI、Dual Thrust 等独立项目 | Apache-2.0 |
| [gbeced/pyalgotrade](https://github.com/gbeced/pyalgotrade/tree/273371c89d361cac58bf28f318cc41086c16b100) | 273371c | 约 4.7k Star；事件驱动股票策略，RSI2、VWAP、布林线 | Apache-2.0 |
| [fasiondog/hikyuu](https://github.com/fasiondog/hikyuu/tree/14f0a591bd29a01876e15c99128b816504c801dc) | 14f0a59 | 约 3.9k Star；国内量化框架的海龟、金叉斜率过滤、波动过滤信号组件 | Apache-2.0 |
| [jesse-ai/example-strategies](https://github.com/jesse-ai/example-strategies/tree/7c91e0a37bf62165790120d730442e4f6eb00364) | 7c91e0a | 官方与社区贡献的 11 个不同类型示例 | MIT |
| [davidzr/freqtrade-strategies](https://github.com/davidzr/freqtrade-strategies/tree/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9) | 9623c1f | 约 564 Star；从 465 个候选脚本挑选 21 个不同信号，不批量复制近似变体 | GPL-3.0-only |
| [jasgin/backtrader-backtests](https://github.com/jasgin/backtrader-backtests/tree/773f8cc476184acce3fed9347720a65715ca29f0) | 773f8cc | ADX 过滤布林回归、随机指标配合支撑阻力 | MIT |
| [codfish-zz/cn-trader](https://github.com/codfish-zz/cn-trader/tree/95e6604480750f33aaeda58fb16b08419964c69c) | 95e6604 | 针对国内股票的 ENE 轨道与量能新高结合 | Apache-2.0 |

此外补充原第一批已固定版本的 Freqtrade 官方策略与 LEAN 算法。Jesse 指标默认值与 MA 类型参考 [jesse-ai/jesse 固定版本](https://github.com/jesse-ai/jesse/tree/f7c5c46a97def114abe6a34c371f998f3f3b9620)，不安装或运行其环境。Freqtrade technical 自有 CMF 与 Ichimoku 指标子集依据 GPL-3.0；其 vendored QTPyLib 部分依据 Apache-2.0，后者的 Keltner/VWAP 等公式保留原实现口径。

版权与许可证：Jesse 示例 Copyright (c) 2020 jesse-ai，具体作者例如 Gabriel Weich、FengkieJ、Connor McDonald、matty5690；[MIT 全文](licenses/Jesse-MIT.txt)。Backtrader 社区示例 Copyright (c) 2020 Jason Gin，[MIT 全文](licenses/Jason-Gin-MIT.txt)。PyAlgoTrade Copyright 2011-2018 Gabriel Martin Becedillas Ruiz，[原版权与许可声明](licenses/PyAlgoTrade-Notice.txt)。Hikyuu 源码作者 fasiondog 及项目贡献者、quant-trading 原作者 je-suis-tm、cn-trader Copyright 2020-present BigFish；各 Apache-2.0 组件的全文见 [Apache-2.0](licenses/Apache-2.0.txt)。每条策略源码保留作者/来源及修改声明；原作者的完整署名和原始文件保留在固定版本链接中。社区 Freqtrade 策略归各原作者，保留源仓库 GPL-3.0 许可及原文件署名。

重要差异：信号组件（如 Hikyuu）明确选择可运行指标实例及平台仓位，并非复制整个交易系统；部分外汇、加密货币策略改为单股票日线、收盘判断止损或现金约束。射击之星原脚本引用下一根 K 线及全样本均值，修正版改为下一根确认后才产生信号、仅使用已到达历史均值。含未来形态搜索、多标的、期权或专用撮合而未完成安全适配的条目仅展示来源和原因，不开放运行。

第二批重建（先执行第一批两个生成器，再执行以下命令，各路径均为上面的固定提交）：

```sh
python tools/import_expanded_catalog.py /path/to/freqtrade-strategies /path/to/technical \
  /path/to/davidzr-freqtrade-strategies /path/to/jesse-examples /path/to/jesse \
  /path/to/PyAlgoTrade /path/to/quant-trading /path/to/jasgin-backtrader \
  /path/to/cn-trader /path/to/hikyuu /path/to/Lean --workers 4
```

生成器保留第一批记录及 ID，第二批通过 expansion=2 标记并支持重建而不重复。标准数据验证仍在原隔离工作器执行。

## 第三批与复核口径

工作台从同源接口 `/opensource-strategies.json` 读取合并目录。磁盘上的同名文件保留最初的 177 条来源及原 ID，并记录后续分片的 SHA-256。分片不得有重复 ID 或待验证条目。每份最多 1,000,000 字节，最多 32 份。单独复制主文件会遗漏新策略。

`summary` 按来源统计，`rules` 按去除注释、空白和位置信息的可执行 Python AST 统计。原始 Backtrader annual-return 和 writer 示例分别保留 `b64ec597530c8ecb` 与 `61ae17106dc51034`，两份默认参数相同、各 145 笔，规则数只计一次。原 125 条可运行记录对应 124 组 AST。AST 差异不能证明交易逻辑独立。新导入还做按数值归一化的 Freqtrade 信号指纹筛查，并人工比对开平仓条件和依赖。历史示例中的相似均线、订单演示和随机交易仍可访问，因此规则数只代表此口径的上限。

- [Freqtrade 官方](https://github.com/freqtrade/freqtrade-strategies/tree/0e5ccccd543c2b1311b6efe829f419237cb5a26f)和[社区](https://github.com/davidzr/freqtrade-strategies/tree/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9)沿用上述 GPL 单股信号适配。首轮 15 + 184 份候选在工作台实际验证。后续工具会提前拦截单文件另列许可的来源，已有目录也会参与去重，因此再次扫描时待测数量会下降。
- [PyneCore 策略库](https://github.com/theonetrade/pynecore-strategies/tree/13f6388d7d95144bb828f8881bede77cf2008ea7) 的 449 份原始 Pine 文件中有 242 份匹配 MPL 标记。排除外部数据请求、导入、lookahead 并要求存在 entry 或 order 调用后剩 181 份。这个文本筛查仅用于排队。9 份人工选取的原始脚本按默认信号逐根移植，保留作者和 [MPL-2.0](licenses/MPL-2.0.txt) 声明。采用工作台的预热、指标初始化、下单和成交规则，未运行上游编译器、脚本或插件，未核对 TradingView 逐笔一致性。
- [vn.py CTA](https://github.com/vnpy/vnpy_ctastrategy/tree/da83e29f765fafd919ebb84f66c04614586d0d61) 的 ATR/RSI、布林通道、King Keltner 用最近 100 根已到达日线及 Backtrader 的限价、停止和 OCO 订单移植。各适配文件含 MIT 全文。布林通道在本次样本上没有成交。

### 在隔离工作台复核

在已安装 studio 依赖和 Bubblewrap 的 Linux 环境运行。所有上游路径指向表中固定提交的干净检出。候选文件和检查点留在仓库外。不要在已有分片的目录直接运行前两批的重建脚本，以免覆盖主文件。

```sh
python tools/import_pine_signals.py /path/to/pynecore-strategies /tmp/pine.json
python tools/import_vnpy_signals.py /path/to/vnpy_ctastrategy /tmp/vn.json
python tools/import_bulk_freqtrade_catalog.py --source /path/to/davidzr \
  --repo https://github.com/davidzr/freqtrade-strategies --prefix strategies \
  --technical-commit f843a2eee3e3d4dca72ddc023c85cae2f1961b4b --output /tmp/community.json
python tools/import_bulk_freqtrade_catalog.py --source /path/to/freqtrade-strategies \
  --repo https://github.com/freqtrade/freqtrade-strategies --prefix user_data/strategies \
  --technical-commit f843a2eee3e3d4dca72ddc023c85cae2f1961b4b --output /tmp/official.json
python tools/validate_bulk_strategy_catalog.py validate /tmp/pine.json /tmp/vn.json \
  /tmp/official.json /tmp/community.json --results /tmp/intake.jsonl --workers 2
python -m unittest discover -s tools/web/tests -p 'test_*catalog.py'
```

检查点包含候选摘要。只有相同输入可续跑。逐项核验许可、署名、信号差异、历史前缀和执行语义，将通过审核的完整行单独写入 reviewed.jsonl。使用 `python tools/validate_bulk_strategy_catalog.py publish --results /tmp/reviewed.jsonl` 在独立分支创建分片。发布会再次执行 inspect 和 run，核对状态、参数、成交笔数和日线数。发布工具不能替代人工许可或信号复核。

详见[云端实测记录](oss-intake-audit.md)。

后续新增来源、逐条交易规则映射、分行情验证及未纳入候选见[第二批云端复核](oss-round2.md)。
