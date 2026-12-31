# 开源策略目录

策略选择器的「开源策略」分类和 Python 策略编辑器的「开源策略库」读取同一个静态目录。可以按框架、策略类名、原始文件或兼容性搜索，逐个打开，或者将所有可运行策略一次性导入当前浏览器的「我的 Python」库。批量导入不会覆盖已经存在的策略版本，也不会启动交易或自动修改默认策略。

## 来源和许可证

| 来源 | 固定版本 | 范围 | 许可证 |
| --- | --- | --- | --- |
| [Backtrader](https://github.com/mementum/backtrader/tree/b853d7c90b6721476eb5a5ea3135224e33db1f14) | b853d7c | 官方 samples 下的 Python 文件和 backtrader/strategies 下的策略类：86 个文件、73 个策略类 | GPL-3.0-or-later |
| [Freqtrade strategies](https://github.com/freqtrade/freqtrade-strategies/tree/0e5ccccd543c2b1311b6efe829f419237cb5a26f) | 0e5cccc | 官方社区仓库的 34 个不同类型、可尝试单标的迁移的策略示例 | GPL-3.0-only |
| [QuantConnect LEAN](https://github.com/QuantConnect/Lean/tree/ea76fb1daa8687c7ea61be6a4dbef8e83d1b4827) | ea76fb1 | 三个不同的 Python 算法规则（日线移植）：延迟均线带、归一化 MACD、非对称容差 EMA | Apache-2.0 |
| [Freqtrade technical / QTPyLib](https://github.com/freqtrade/technical/blob/f843a2eee3e3d4dca72ddc023c85cae2f1961b4b/technical/vendor/qtpylib/indicators.py) | f843a2e | Freqtrade 移植需要的 QTPyLib 指标子集（不是独立策略） | Apache-2.0 |

每条目录记录包含原始源码的永久链接、许可证、策略类、迁移说明和验证状态。Backtrader 与 Freqtrade 的 GPL 源码保留其原许可证；Backtrader 原作者及版权声明随提取的源码保留。Freqtrade 策略版权归各原作者所有。LEAN 原始算法 Copyright 2014 QuantConnect Corporation；QTPyLib 指标原始版权 Copyright 2016-2018 Ran Aroussi，Freqtrade/technical 贡献者随后修改。本项目再次修改/移植以适配单标的回测。Apache-2.0 全文见 [许可证副本](licenses/Apache-2.0.txt)，GPL-3.0 全文见仓库 LICENSE。Apache-2.0 组件保留原始许可证及声明。

## 兼容性和验证

本次固定版本合计 110 条：55 条隔离回测产生实际合成成交，16 条完成回测但无成交，共 71 条可导入；39 条仅保留来源和未兼容原因。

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
