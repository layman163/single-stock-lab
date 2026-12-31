# 单股开源策略隔离验证记录

基线 `2d55da8438f64bfe0393a6a529240942b3ffa4dd`，仓库 `layman163/single-stock-lab`。变更只在独立分支完成。云端 `nproc` 返回 5，cgroup CPU 配额 400000/100000，内存上限 17179869184 字节。GitHub HTTPS 可拉取指定提交。Python 3.12.14、Backtrader 1.9.78.123、NumPy 2.6.0、pandas 3.1.2、TA-Lib 0.8.4，初筛最多 4 个并发工作进程。

默认外层命令环境的 uid_map 只读。在云容器中使用原有 /usr/bin/bwrap 0.12.0 创建独立用户、网络和文件系统命名空间。工作进程清空环境，只读挂载解释器和指定运行依赖，启动后加载 seccomp 允许列表。资源上限为 CPU 23 秒、地址空间 1250 MiB、输出 4 MiB、48 个文件描述符，运行超时 32 秒。回归测试在策略内部确认网络套接字创建被拒绝、宿主工作区与用户目录不可见、宿主环境标记未继承。未启动或连接远端交易服务。

合成样本共 1005 根日线，初始现金 100000，单边费率 0.05%。每个新条目先检查策略类，再执行回测，发布前用记录参数在隔离环境重跑。工作台以 preload=False、runonce=False 顺序送入数据。Freqtrade 每次仅对已收到的行情前缀计算，Pine 和 vn.py 使用当前及过往行情。这里只检验执行和样本成交，不评价收益或等同原引擎的程度。

| 来源 | 初测数 | 有成交 | 无成交 | 执行失败 | 入库 |
|---|---:|---:|---:|---:|---:|
| Freqtrade | 15 | 5 | 4 | 6 | 2 |
| Freqtrade 社区 | 184 | 106 | 36 | 42 | 40 |
| Pine | 9 | 9 | 0 | 0 | 9 |
| vn.py | 3 | 2 | 1 | 0 | 3 |
| 合计 | 211 | 122 | 41 | 48 | 54 |

第一轮 Freqtrade 成功运行的 151 份中，109 份未发布。例子包括已收录的同名策略、只更改指标周期的版本、随机数生成信号、演示订单、空退出条件和许可需单独复核的单文件。未入库的来源没有计入工作台的 52 个历史不兼容条目。筛查规则与重现命令见[目录说明](opensource-strategy-catalog.md)。

本批 54 个新增来源中 44 个有成交，10 个完成但无成交。合并后 231 条记录中 179 条可运行。去除一对完全相同的历史执行体，按 AST 口径有 178 组，其中 147 组有成交、31 组无成交。保留的历史教学样例仍可能在交易含义上重复。不能将 178 视为已证明相互独立的交易思想数。

## 首轮候选明细

每条链接固定到实际审核的上游版本。成交列为对应样本的成交笔数，失败时列出异常类型。暂缓的条目不包含在可执行目录中。

| 来源 | ID | 成交或失败类型 | 处理 |
|---|---|---:|---|
| [FT_BreakEven](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/BreakEven.py) | `5f3ad8e768797a36` | 0 | 暂缓 |
| [FT_GodStra](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/GodStra.py) | `9a6a89593631b28d` | NameError | 失败 |
| [FT_HourBasedStrategy](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/HourBasedStrategy.py) | `42d58f4c57e64e58` | 0 | 暂缓 |
| [FT_Strategy001_custom_exit](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/Strategy001_custom_exit.py) | `bf1c1bab1e35746b` | 3 | 暂缓 |
| [FT_TWAPStrategy](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/TWAPStrategy.py) | `9b18de73ffa134c3` | 7 | 暂缓 |
| [FT_Freqtrade_backtest_validation_freqtrade1](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/berlinguyinca/Freqtrade_backtest_validation_freqtrade1.py) | `8d6d23501624e896` | 12 | 暂缓 |
| [FT_FAdxSmaStrategy](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/futures/FAdxSmaStrategy.py) | `c87b58d8aeba9f92` | 0 | 暂缓 |
| [FT_FOttStrategy](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/futures/FOttStrategy.py) | `b5f9252afab5bb54` | 隔离进程未正常结束，请检查运行环境、时间和内存限制 | 失败 |
| [FT_FSampleStrategy](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/futures/FSampleStrategy.py) | `38be8b36c5009268` | 28 | 入库 |
| [FT_FSupertrendStrategy](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/futures/FSupertrendStrategy.py) | `84cc1eb1a70b9e78` | NameError | 失败 |
| [FT_TrendFollowingStrategy](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/futures/TrendFollowingStrategy.py) | `5dbed7093819f5cf` | 1 | 入库 |
| [FT_VolatilitySystem](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/futures/VolatilitySystem.py) | `b7d85a28065e7895` | NameError | 失败 |
| [FT_GodStraNew](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/lookahead_bias/GodStraNew.py) | `e57087fd0eb3a469` | NameError | 失败 |
| [FT_Zeus](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/lookahead_bias/Zeus.py) | `c780ecff1d94ca83` | AttributeError | 失败 |
| [FT_wtc](https://github.com/freqtrade/freqtrade-strategies/blob/0e5ccccd543c2b1311b6efe829f419237cb5a26f/user_data/strategies/lookahead_bias/wtc.py) | `fed5fc4f493eb38a` | 0 | 暂缓 |
| [FT_ADXMomentum](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ADXMomentum/ADXMomentum.py) | `0c7434d99fb99290` | 12 | 暂缓 |
| [FT_ADX_15M_USDT](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ADX_15M_USDT/ADX_15M_USDT.py) | `cb908f8e57ccc513` | 3 | 入库 |
| [FT_ADX_15M_USDT2](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ADX_15M_USDT2/ADX_15M_USDT2.py) | `22dc1b837e0f8398` | 1 | 暂缓 |
| [FT_ASDTSRockwellTrading](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ASDTSRockwellTrading/ASDTSRockwellTrading.py) | `f87b1ebe59dc8103` | 66 | 暂缓 |
| [FT_AdxSmas](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/AdxSmas/AdxSmas.py) | `6babc7315c5c9965` | 31 | 暂缓 |
| [FT_AlligatorStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/AlligatorStrategy/AlligatorStrategy.py) | `b208902d88f876d4` | AttributeError | 失败 |
| [FT_AlwaysBuy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/AlwaysBuy/AlwaysBuy.py) | `1e0ce59c793005a0` | 1 | 暂缓 |
| [FT_Apollo11](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Apollo11/Apollo11.py) | `14173cafe115be89` | 0 | 暂缓 |
| [FT_AverageStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/AverageStrategy/AverageStrategy.py) | `276faccdcae06125` | 24 | 暂缓 |
| [FT_AwesomeMacd](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/AwesomeMacd/AwesomeMacd.py) | `06e3351f710c1709` | 7 | 暂缓 |
| [FT_BBRSI](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSI/BBRSI.py) | `6bdd9665218dc403` | 1 | 暂缓 |
| [FT_BBRSI2](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSI2/BBRSI2.py) | `2c114a6c943b3375` | 3 | 入库 |
| [FT_BBRSI21](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSI21/BBRSI21.py) | `cac9f95b7cf0e023` | 1 | 暂缓 |
| [FT_BBRSI3366](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSI3366/BBRSI3366.py) | `b1f76b7011476b3d` | 11 | 入库 |
| [FT_BBRSI4cust](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSI4cust/BBRSI4cust.py) | `3fcc07cb003778d4` | 42 | 入库 |
| [FT_BBRSINaiveStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSINaiveStrategy/BBRSINaiveStrategy.py) | `c401d0e137617d10` | 12 | 暂缓 |
| [FT_BBRSIOptim2020Strategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSIOptim2020Strategy/BBRSIOptim2020Strategy.py) | `31ef79899f2e4a0a` | 0 | 暂缓 |
| [FT_BBRSIOptimStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSIOptimStrategy/BBRSIOptimStrategy.py) | `36ec29a129702362` | 1 | 暂缓 |
| [FT_BBRSIOptimizedStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSIOptimizedStrategy/BBRSIOptimizedStrategy.py) | `1c02936799dce7f3` | 0 | 暂缓 |
| [FT_BBRSIoriginal](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSIoriginal/BBRSIoriginal.py) | `2faa723affbc8da3` | 0 | 暂缓 |
| [FT_BBRSIv2](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBRSIv2/BBRSIv2.py) | `e8e733b33a419b45` | 0 | 暂缓 |
| [FT_BB_RSI](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BB_RSI/BB_RSI.py) | `18655d8202e17d9a` | 55 | 入库 |
| [FT_BB_Strategy04](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BB_Strategy04/BB_Strategy04.py) | `1a33a6a8deb07145` | 11 | 入库 |
| [FT_BBands](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBands/BBands.py) | `ffa1ebb4fc4b5ff2` | 146 | 入库 |
| [FT_BBandsRSI](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBandsRSI/BBandsRSI.py) | `20b6e3920385d930` | 11 | 暂缓 |
| [FT_BBlower](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BBlower/BBlower.py) | `ec5ed9d41b49ac88` | 1 | 暂缓 |
| [FT_Babico_SMA5xBBmid](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Babico_SMA5xBBmid/Babico_SMA5xBBmid.py) | `0612e0e13d90df67` | 36 | 暂缓 |
| [FT_Bandtastic](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Bandtastic/Bandtastic.py) | `f93998413bafabbd` | 11 | 暂缓 |
| [FT_BbRoi](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BbRoi/BbRoi.py) | `f6f0704f3d0ef2e6` | 50 | 入库 |
| [FT_BbandRsi](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BbandRsi/BbandRsi.py) | `3d4905d698ff4ae2` | 11 | 暂缓 |
| [FT_BbandRsiRolling](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BbandRsiRolling/BbandRsiRolling.py) | `2ea976f2dd537bf3` | 23 | 暂缓 |
| [FT_BinHV27](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BinHV27/BinHV27.py) | `0830cbb0700146da` | 8 | 暂缓 |
| [FT_BinHV45](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BinHV45/BinHV45.py) | `03a9412a34bd1fb7` | 0 | 暂缓 |
| [FT_BinHV45HO](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BinHV45HO/BinHV45HO.py) | `871b879aafad850f` | 11 | 暂缓 |
| [FT_BreakEven](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BreakEven/BreakEven.py) | `cdc5b294a7de0bc6` | 0 | 暂缓 |
| [FT_BuyAllSellAllStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BuyAllSellAllStrategy/BuyAllSellAllStrategy.py) | `87f3ac4b47601ab3` | 1 | 暂缓 |
| [FT_BuyOnly](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/BuyOnly/BuyOnly.py) | `5b0b24c1fed3a4cb` | 0 | 暂缓 |
| [FT_CMCWinner](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CMCWinner/CMCWinner.py) | `4b44bd1b3a4d83ea` | 0 | 暂缓 |
| [FT_Chandemtwo](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Chandemtwo/Chandemtwo.py) | `906b252860f8bb13` | 1 | 暂缓 |
| [FT_Cluc7werk](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Cluc7werk/Cluc7werk.py) | `d13560f74d78a04c` | 40 | 入库 |
| [FT_ClucMay72018](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ClucMay72018/ClucMay72018.py) | `ccae2d84e3e75c98` | 0 | 暂缓 |
| [FT_CofiBitStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CofiBitStrategy/CofiBitStrategy.py) | `e5264cb2b405827f` | 109 | 暂缓 |
| [FT_CombinedBinHAndCluc](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndCluc/CombinedBinHAndCluc.py) | `538734356e419b09` | 33 | 暂缓 |
| [FT_CombinedBinHAndCluc2021](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndCluc2021/CombinedBinHAndCluc2021.py) | `36d5b4d01af9ff39` | 23 | 暂缓 |
| [FT_CombinedBinHAndClucHyperV0](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndClucHyperV0/CombinedBinHAndClucHyperV0.py) | `d53fec243729a1eb` | NameError | 失败 |
| [FT_CombinedBinHAndClucHyperV3](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndClucHyperV3/CombinedBinHAndClucHyperV3.py) | `6932a2410bd1e82c` | NameError | 失败 |
| [FT_CombinedBinHAndClucV3](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndClucV3/CombinedBinHAndClucV3.py) | `751bae08fa7ccf4a` | 1 | 暂缓 |
| [FT_CombinedBinHAndClucV4](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndClucV4/CombinedBinHAndClucV4.py) | `356f5cf09e9189d6` | 1 | 暂缓 |
| [FT_CombinedBinHAndClucV5](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndClucV5/CombinedBinHAndClucV5.py) | `7d15ee58559cd0a8` | 11 | 暂缓 |
| [FT_CombinedBinHAndClucV5Hyperoptable](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CombinedBinHAndClucV5Hyperoptable/CombinedBinHAndClucV5Hyperoptable.py) | `15ff45050555f7ba` | 11 | 暂缓 |
| [FT_CrossEMAStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/CrossEMAStrategy/CrossEMAStrategy.py) | `c6df0d8fa39d8785` | AttributeError | 失败 |
| [FT_DCBBBounce](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/DCBBBounce/DCBBBounce.py) | `788c106ffd6125c3` | AttributeError | 失败 |
| [FT_DD](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/DD/DD.py) | `1b8df0f101da48a6` | 11 | 暂缓 |
| [FT_DIV_v1](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/DIV_v1/DIV_v1.py) | `19240e00a62b50af` | AttributeError | 失败 |
| [FT_Diamond](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Diamond/Diamond.py) | `9fecbf3eab370e60` | KeyError | 失败 |
| [FT_Divergences](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Divergences/Divergences.py) | `c0ea1b2b8f2f45f8` | 62 | 入库 |
| [FT_EMA50](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EMA50/EMA50.py) | `262dbe48ebdd7361` | 1 | 暂缓 |
| [FT_EMA520015_V17](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EMA520015_V17/EMA520015_V17.py) | `05f9b6038df7031b` | 52 | 暂缓 |
| [FT_EMABBRSI](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EMABBRSI/EMABBRSI.py) | `c3c92354a2a32a70` | 7 | 入库 |
| [FT_EMABreakout](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EMABreakout/EMABreakout.py) | `8059eecae2fef4d1` | 14 | 入库 |
| [FT_EMASkipPump](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EMASkipPump/EMASkipPump.py) | `c950033ac21ecef4` | 35 | 暂缓 |
| [FT_EMAVolume](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EMAVolume/EMAVolume.py) | `0723de4e2d4c0ca4` | 10 | 入库 |
| [FT_EMA_CROSSOVER_STRATEGY](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EMA_CROSSOVER_STRATEGY/EMA_CROSSOVER_STRATEGY.py) | `7e4ae52fb7dea2a1` | AttributeError | 失败 |
| [FT_EXPERIMENTAL_STRATEGY](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/EXPERIMENTAL_STRATEGY/EXPERIMENTAL_STRATEGY.py) | `8977737003f603d9` | 53 | 暂缓 |
| [FT_FRAYSTRAT](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FRAYSTRAT/FRAYSTRAT.py) | `f551c7616719cc45` | 60 | 入库 |
| [FT_FastSupertrendOpt](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FastSupertrendOpt/FastSupertrendOpt.py) | `1129b98bf8d20a35` | NameError | 失败 |
| [FT_FiveMinCrossAbove](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FiveMinCrossAbove/FiveMinCrossAbove.py) | `62c9ef790f886a4e` | 1 | 暂缓 |
| [FT_FrostAuraM115mStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FrostAuraM115mStrategy/FrostAuraM115mStrategy.py) | `aa217b1b2939de98` | 11 | 暂缓 |
| [FT_FrostAuraM11hStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FrostAuraM11hStrategy/FrostAuraM11hStrategy.py) | `73d6c85d155ae366` | 1 | 暂缓 |
| [FT_FrostAuraM21hStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FrostAuraM21hStrategy/FrostAuraM21hStrategy.py) | `9a87fde87c582fdd` | 44 | 入库 |
| [FT_FrostAuraM315mStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FrostAuraM315mStrategy/FrostAuraM315mStrategy.py) | `745f12421525e611` | 0 | 暂缓 |
| [FT_FrostAuraRandomStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/FrostAuraRandomStrategy/FrostAuraRandomStrategy.py) | `089adc9e6e3c64c5` | 3 | 暂缓 |
| [FT_GodCard](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/GodCard/GodCard.py) | `8b5bfb1aec8cba47` | 0 | 暂缓 |
| [FT_GodStraNew](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/GodStraNew/GodStraNew.py) | `6f2270b473d09b0f` | NameError | 失败 |
| [FT_HansenSmaOffsetV1](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/HansenSmaOffsetV1/HansenSmaOffsetV1.py) | `e1a3a4844f48f209` | 11 | 入库 |
| [FT_HarmonicDivergence](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/HarmonicDivergence/HarmonicDivergence.py) | `f514556192529562` | NameError | 失败 |
| [FT_Heracles](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Heracles/Heracles.py) | `13a0b014c1f3b2b9` | NameError | 失败 |
| [FT_HourBasedStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/HourBasedStrategy/HourBasedStrategy.py) | `20ab0d4f0d228c97` | 0 | 暂缓 |
| [FT_HyperStra_GSN_SMAOnly](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/HyperStra_GSN_SMAOnly/HyperStra_GSN_SMAOnly.py) | `4cead0e8774252d3` | NameError | 失败 |
| [FT_INSIDEUP](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/INSIDEUP/INSIDEUP.py) | `9b21ea3a25b2d709` | AttributeError | 失败 |
| [FT_Ichimoku_v12](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Ichimoku_v12/Ichimoku_v12.py) | `f238b26d38db8428` | 1 | 暂缓 |
| [FT_Ichimoku_v30](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Ichimoku_v30/Ichimoku_v30.py) | `5b4b4d90b4e775d4` | 1 | 入库 |
| [FT_Ichimoku_v32](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Ichimoku_v32/Ichimoku_v32.py) | `70412c358d19c84b` | 1 | 入库 |
| [FT_Ichimoku_v33](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Ichimoku_v33/Ichimoku_v33.py) | `d1e548ce8dc759a6` | 12 | 入库 |
| [FT_JustROCR5](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/JustROCR5/JustROCR5.py) | `de4258fbcf44fca4` | 15 | 暂缓 |
| [FT_JustROCR6](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/JustROCR6/JustROCR6.py) | `acd0d3ed4d31e472` | 10 | 暂缓 |
| [FT_KC_BB](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/KC_BB/KC_BB.py) | `d328416514448fd0` | 0 | 入库 |
| [FT_Low_BB](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Low_BB/Low_BB.py) | `54bc14297e3612f9` | 0 | 暂缓 |
| [FT_MAC](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MAC/MAC.py) | `4a9403b68f2839e7` | 7 | 暂缓 |
| [FT_MACDCCI](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MACDCCI/MACDCCI.py) | `05d5384c3e8a48d2` | 1 | 暂缓 |
| [FT_MACDRSI200](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MACDRSI200/MACDRSI200.py) | `25530ebd0e109f6b` | 0 | 入库 |
| [FT_MACDStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MACDStrategy/MACDStrategy.py) | `f7ade909022a87a7` | 10 | 暂缓 |
| [FT_MACDStrategy_crossed](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MACDStrategy_crossed/MACDStrategy_crossed.py) | `2c816b6c855e1d31` | 1 | 暂缓 |
| [FT_MACD_EMA](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MACD_EMA/MACD_EMA.py) | `5cd008ef1999ddef` | 9 | 暂缓 |
| [FT_MACD_TRIPLE_MA](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MACD_TRIPLE_MA/MACD_TRIPLE_MA.py) | `5b6514180e0cd0a5` | 0 | 入库 |
| [FT_MACD_TRI_EMA](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MACD_TRI_EMA/MACD_TRI_EMA.py) | `0fb833e53ae3053b` | 86 | 入库 |
| [FT_Maro4hMacdSd](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Maro4hMacdSd/Maro4hMacdSd.py) | `4ad4164a3b871617` | 17 | 入库 |
| [FT_Martin](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Martin/Martin.py) | `30506579b232bbcf` | 22 | 暂缓 |
| [FT_MiniLambo](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MiniLambo/MiniLambo.py) | `dc0748e692471c61` | NameError | 失败 |
| [FT_Minmax](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Minmax/Minmax.py) | `85b0c70500e00acb` | NameError | 失败 |
| [FT_MomStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MomStrategy/MomStrategy.py) | `b0c4602bd565c398` | 82 | 暂缓 |
| [FT_MontrealStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MontrealStrategy/MontrealStrategy.py) | `218b4563758ebd2d` | 11 | 暂缓 |
| [FT_MostOfAll](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MostOfAll/MostOfAll.py) | `8bffa0ee561e55e3` | AttributeError | 失败 |
| [FT_MultiMa](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/MultiMa/MultiMa.py) | `5ed89b7f6d03fc30` | 运行超时 | 失败 |
| [FT_NormalizerStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/NormalizerStrategy/NormalizerStrategy.py) | `b93a58a7580af7fb` | 0 | 暂缓 |
| [FT_NotAnotherSMAOffsetStrategyLite](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/NotAnotherSMAOffsetStrategyLite/NotAnotherSMAOffsetStrategyLite.py) | `1c2b1eb03147639f` | 33 | 入库 |
| [FT_NotAnotherSMAOffsetStrategyX1](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/NotAnotherSMAOffsetStrategyX1/NotAnotherSMAOffsetStrategyX1.py) | `42bee11ee94270c7` | NameError | 失败 |
| [FT_NowoIchimoku1hV1](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/NowoIchimoku1hV1/NowoIchimoku1hV1.py) | `378fd304697a84ad` | NameError | 失败 |
| [FT_NowoIchimoku1hV2](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/NowoIchimoku1hV2/NowoIchimoku1hV2.py) | `2156f7efd6928766` | NameError | 失败 |
| [FT_ONUR](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ONUR/ONUR.py) | `0ba2aad4d401f709` | 1 | 暂缓 |
| [FT_ObeliskIM_v1_1](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ObeliskIM_v1_1/ObeliskIM_v1_1.py) | `18dfb0893717dc13` | NameError | 失败 |
| [FT_Persia](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Persia/Persia.py) | `5d38710944771f84` | NameError | 失败 |
| [FT_PumpDetector](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/PumpDetector/PumpDetector.py) | `784727a8c0dc31d9` | 运行超时 | 失败 |
| [FT_Quickie](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Quickie/Quickie.py) | `152d4126e11a77b7` | 1 | 暂缓 |
| [FT_RSI](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/RSI/RSI.py) | `ef025743edf8744a` | KeyError | 失败 |
| [FT_RSIBB02](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/RSIBB02/RSIBB02.py) | `cde28bd965bf5988` | 0 | 暂缓 |
| [FT_RSIv2](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/RSIv2/RSIv2.py) | `a2d0d5b89bb6a7c9` | KeyError | 失败 |
| [FT_RaposaDivergenceV1](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/RaposaDivergenceV1/RaposaDivergenceV1.py) | `b615191d6af9c1b3` | NameError | 失败 |
| [FT_Renko](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Renko/Renko.py) | `a46a3d9b63534804` | 运行超时 | 失败 |
| [FT_RobotradingBody](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/RobotradingBody/RobotradingBody.py) | `3353d81487f544ac` | 0 | 入库 |
| [FT_Roth01](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Roth01/Roth01.py) | `bb99c58f7717afcc` | 0 | 暂缓 |
| [FT_Roth03](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Roth03/Roth03.py) | `cc47c2d210407445` | 0 | 入库 |
| [FT_SAR](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SAR/SAR.py) | `d40b955c339d16a5` | 22 | 暂缓 |
| [FT_SMAOffsetProtectOptV1_kkeue_20210619](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SMAOffsetProtectOptV1_kkeue_20210619/SMAOffsetProtectOptV1_kkeue_20210619.py) | `d144281e24cf2474` | 15 | 入库 |
| [FT_SRsi](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SRsi/SRsi.py) | `28737b6b61e75e1a` | 23 | 入库 |
| [FT_STRATEGY_RSI_BB_BOUNDS_CROSS](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/STRATEGY_RSI_BB_BOUNDS_CROSS/STRATEGY_RSI_BB_BOUNDS_CROSS.py) | `486f2bd0950c1f1d` | NameError | 失败 |
| [FT_STRATEGY_RSI_BB_CROSS](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/STRATEGY_RSI_BB_CROSS/STRATEGY_RSI_BB_CROSS.py) | `e4dec48a62f417a9` | NameError | 失败 |
| [FT_Scalp](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Scalp/Scalp.py) | `200784c623a1ec5f` | 93 | 暂缓 |
| [FT_Seb](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Seb/Seb.py) | `d6730977f966527c` | 3 | 暂缓 |
| [FT_Simple](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Simple/Simple.py) | `05e8d2e455b66d67` | 67 | 暂缓 |
| [FT_SlowPotato](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SlowPotato/SlowPotato.py) | `68d0c2e80ca65f64` | 0 | 暂缓 |
| [FT_SmoothOperator](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SmoothOperator/SmoothOperator.py) | `c6a5183e4394be27` | 44 | 暂缓 |
| [FT_SmoothScalp](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SmoothScalp/SmoothScalp.py) | `8461bca97038749c` | 10 | 暂缓 |
| [FT_Strategy001](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Strategy001/Strategy001.py) | `162c18dfd26d5aac` | 3 | 暂缓 |
| [FT_Strategy001_custom_sell](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Strategy001_custom_sell/Strategy001_custom_sell.py) | `fc3a84368cfb192a` | 3 | 暂缓 |
| [FT_Strategy002](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Strategy002/Strategy002.py) | `d139641b1144b31f` | 0 | 暂缓 |
| [FT_Strategy003](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Strategy003/Strategy003.py) | `6991195c76ea271c` | 0 | 暂缓 |
| [FT_Strategy004](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Strategy004/Strategy004.py) | `17fbcca2281f9e52` | 14 | 暂缓 |
| [FT_Strategy005](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Strategy005/Strategy005.py) | `0ec4f4d3fb9fbfeb` | 0 | 暂缓 |
| [FT_SuperTrend](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SuperTrend/SuperTrend.py) | `de89c4ff3a7d20eb` | AttributeError | 失败 |
| [FT_SupertrendStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SupertrendStrategy/SupertrendStrategy.py) | `f8e204007f86d9bc` | AttributeError | 失败 |
| [FT_SwingHigh](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SwingHigh/SwingHigh.py) | `4c013fae887046f1` | 0 | 入库 |
| [FT_SwingHighToSky](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/SwingHighToSky/SwingHighToSky.py) | `b68a7fcdf480a234` | 11 | 暂缓 |
| [FT_TDSequentialStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TDSequentialStrategy/TDSequentialStrategy.py) | `b6ffadbf1f1bffa1` | 20 | 暂缓 |
| [FT_TEMA](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TEMA/TEMA.py) | `b28a299dc93f8250` | 66 | 入库 |
| [FT_TechnicalExampleStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TechnicalExampleStrategy/TechnicalExampleStrategy.py) | `4269dee31e24b1f0` | NameError | 失败 |
| [FT_TemaMaster3](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TemaMaster3/TemaMaster3.py) | `1d26d284e16f83f0` | 1 | 暂缓 |
| [FT_TemaPure](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TemaPure/TemaPure.py) | `90cb5a922191fbd7` | 6 | 入库 |
| [FT_TemaPureNeat](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TemaPureNeat/TemaPureNeat.py) | `7cb44a4a8f77cf8e` | 0 | 暂缓 |
| [FT_TemaPureTwo](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TemaPureTwo/TemaPureTwo.py) | `5a1d2d64357199ff` | 10 | 暂缓 |
| [FT_TenderEnter](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TenderEnter/TenderEnter.py) | `bff056d6485efe4d` | 1 | 暂缓 |
| [FT_TheForce](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TheForce/TheForce.py) | `fd19fd2056ced53a` | 30 | 入库 |
| [FT_TheRealPullbackV2](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TheRealPullbackV2/TheRealPullbackV2.py) | `cae62e15450c4ca5` | NameError | 失败 |
| [FT_Trend_Strength_Directional](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Trend_Strength_Directional/Trend_Strength_Directional.py) | `62e9fa60f305f627` | 1 | 暂缓 |
| [FT_TrixStrategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TrixStrategy/TrixStrategy.py) | `5a2116104be839c7` | AttributeError | 失败 |
| [FT_TrixV15Strategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TrixV15Strategy/TrixV15Strategy.py) | `5bb6238ebc3b93cf` | AttributeError | 失败 |
| [FT_TrixV21Strategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/TrixV21Strategy/TrixV21Strategy.py) | `14b3878bb5a76799` | 4 | 入库 |
| [FT_UltimateMomentumIndicator](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/UltimateMomentumIndicator/UltimateMomentumIndicator.py) | `762b12d38ebd88de` | 1 | 入库 |
| [FT_Uptrend](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/Uptrend/Uptrend.py) | `c99ff64dea35cd05` | 12 | 入库 |
| [FT_UziChan](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/UziChan/UziChan.py) | `1037458e6c48bb69` | NameError | 失败 |
| [FT_XebTradeStrat](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/XebTradeStrat/XebTradeStrat.py) | `20e97c867718984c` | 9 | 暂缓 |
| [FT_YOLO](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/YOLO/YOLO.py) | `278141bbdc71a1e7` | 0 | 暂缓 |
| [FT_adaptive](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/adaptive/adaptive.py) | `7918e0a0de3897a4` | NameError | 失败 |
| [FT_adx_opt_strat](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/adx_opt_strat/adx_opt_strat.py) | `74d100d28afcedde` | 1 | 入库 |
| [FT_adxbbrsi2](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/adxbbrsi2/adxbbrsi2.py) | `ce73dfc53a43e72e` | 0 | 入库 |
| [FT_bb_rsi_opt_new](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/bb_rsi_opt_new/bb_rsi_opt_new.py) | `e6ed4d04941499bd` | 0 | 暂缓 |
| [FT_bbema](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/bbema/bbema.py) | `c3f8b119a4d9ebd5` | 14 | 暂缓 |
| [FT_bbrsi1_strategy](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/bbrsi1_strategy/bbrsi1_strategy.py) | `4cff05fd62624356` | 18 | 暂缓 |
| [FT_bbrsi4Freq](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/bbrsi4Freq/bbrsi4Freq.py) | `3337bb78c987efda` | 0 | 暂缓 |
| [FT_botbaby](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/botbaby/botbaby.py) | `045783259bde3dcc` | 10 | 暂缓 |
| [FT_conny](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/conny/conny.py) | `8e166217bace5a41` | NameError | 失败 |
| [FT_cryptohassle](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/cryptohassle/cryptohassle.py) | `3872b8c7137e365a` | AttributeError | 失败 |
| [FT_e6v34](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/e6v34/e6v34.py) | `c3ce7a567d29dd79` | AttributeError | 失败 |
| [FT_ema](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/ema/ema.py) | `a2151919a8a68af0` | 24 | 暂缓 |
| [FT_epretrace](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/epretrace/epretrace.py) | `66be5d7f74f3620f` | 1 | 暂缓 |
| [FT_hansencandlepatternV1](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/hansencandlepatternV1/hansencandlepatternV1.py) | `579635fc53b3571b` | 0 | 暂缓 |
| [FT_hlhb](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/hlhb/hlhb.py) | `edd75a0b66c58469` | 8 | 暂缓 |
| [FT_mabStra](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/mabStra/mabStra.py) | `b21a68852857a57c` | 5 | 暂缓 |
| [FT_macd_recovery](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/macd_recovery/macd_recovery.py) | `aae72dfc4f73316f` | 2 | 暂缓 |
| [FT_mark_strat](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/mark_strat/mark_strat.py) | `16ed0d7639058cfb` | 11 | 暂缓 |
| [FT_mark_strat_opt](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/mark_strat_opt/mark_strat_opt.py) | `1a7bad2a7a8f2035` | 0 | 入库 |
| [FT_redditMA](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/redditMA/redditMA.py) | `178f8bc91ae3723d` | NameError | 失败 |
| [FT_stratfib](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/stratfib/stratfib.py) | `fe4df1a79ae37f13` | 0 | 入库 |
| [FT_wtc](https://github.com/davidzr/freqtrade-strategies/blob/9623c1f3d8c7f60c8b411010fa26377e6ca99ab9/strategies/wtc/wtc.py) | `b0b2125c804b68e6` | 0 | 暂缓 |
| [Pine_3wdQu7P3](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/alphatrend_strategy_3wdQu7P3.pine) | `c942fd35713ddc5a` | 22 | 入库 |
| [Pine_NsD6sRKu](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/atr_trailing_stoploss_strategy_NsD6sRKu.pine) | `157debdc90222fce` | 116 | 入库 |
| [Pine_FgwP9BhA](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/auto_intelligence_selective_moving_average_ai_ma_FgwP9BhA.pine) | `f7749a31a7c4d5fd` | 47 | 入库 |
| [Pine_AHxkEMXm](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/buying_dip_strategy_with_take_profit_and_stop_loss_racer8_AHxkEMXm.pine) | `266e16aaba6f96cd` | 159 | 入库 |
| [Pine_AbRhwDeX](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/double_exponential_moving_average_8_20_63_strategy_AbRhwDeX.pine) | `9aa96e9304ac9aad` | 20 | 入库 |
| [Pine_ZINSYeR8](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/rsi_sma_crossover_strategy_ZINSYeR8.pine) | `90f42a23586f2680` | 48 | 入库 |
| [Pine_6GeSAYfE](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/support_resistance_strategy_6GeSAYfE.pine) | `5f073e28078a12d2` | 12 | 入库 |
| [Pine_4S9Yz3DB](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/uhl_ma_system_strategy_analysis_4S9Yz3DB.pine) | `f9748bce83b9b187` | 10 | 入库 |
| [Pine_7GmXKfig](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/verified/macd_rsi_rvol_strategy_7GmXKfig.pine) | `2147d91f8361b589` | 7 | 入库 |
| [VN_AtrRsiStrategy](https://github.com/vnpy/vnpy_ctastrategy/blob/da83e29f765fafd919ebb84f66c04614586d0d61/vnpy_ctastrategy/strategies/atr_rsi_strategy.py) | `f28d4f0c466fbd46` | 304 | 入库 |
| [VN_BollChannelStrategy](https://github.com/vnpy/vnpy_ctastrategy/blob/da83e29f765fafd919ebb84f66c04614586d0d61/vnpy_ctastrategy/strategies/boll_channel_strategy.py) | `fd9c338c1aee8b97` | 0 | 入库 |
| [VN_KingKeltnerStrategy](https://github.com/vnpy/vnpy_ctastrategy/blob/da83e29f765fafd919ebb84f66c04614586d0d61/vnpy_ctastrategy/strategies/king_keltner_strategy.py) | `c59fb75f5516aed0` | 474 | 入库 |

## 回放与差异

对基线 125 份可运行代码以原始参数重新执行隔离检查与合成回测，全部完成。124 份的状态、成交数、日线数均复现。唯一差异为 Backtrader [close-daily.py](https://github.com/mementum/backtrader/blob/b853d7c90b6721476eb5a5ea3135224e33db1f14/samples/order-close/close-daily.py) 的 `65994c8ec9858be3`。该示例调用 random.randint，历史 143 笔，本轮 170 笔，均为 1005 根日线。另一份含随机调用的历史适配器 `f1ffbb68272528fb` 本次成交数相同，仍不保证可重复。两份均保留原 ID 与报告。两份 LongShortStrategy 的本次结果均为 145 笔、1005 根日线。

将四个 NumPy 旧别名改为 np.nan 后，对同一批失败项另行复试。DIV_v1 依赖已移除的 fillna(method=...) 调用，SuperTrend 出现字符串和数值类型提升错误，MostOfAll 与 cryptohassle 超时。均未发布，复试未重复计入首轮候选总数。

工作台测试通过 GET 加载合并目录，按 ID 对每个分片首条记录以同源请求 POST 到 /api/studio，核对成交笔数和日线数。Node 测试运行实际列表渲染代码，核对有无隔离能力时的入口。未使用真实浏览器逐一点击，未在用户电脑上运行测试。

## 剩余来源范围

即使把初始 199 份 Freqtrade 候选和 181 份 Pine 初筛结果全部假定为可用且互不重复，加上原 124 组和 3 份 vn.py，也只有 507 组。实际审核必须扣除重复、缺少依赖、模板及不适用的订单模型。仍有 172 份初筛 Pine 来源未完成逐份移植和运行验证。只有逐份复核授权与订单执行语义并通过工作台隔离回测后才可加入。

还调查了 [NautilusTrader](https://github.com/nautechsystems/nautilus_trader) 和 [backtesting.py](https://github.com/kernc/backtesting.py) 的公开项目元数据。其框架许可证分别为 LGPL-3.0 和 AGPL-3.0。尚未完成具体示例的来源、许可与依赖审核，未计入。

### 云端测试命令

- `python -m unittest discover -s tests` 运行 81 项，全部通过。
- `python -m unittest discover -s tools/web/tests -v` 运行 265 项，264 项通过，跳过 1 项仅限 Windows DPAPI 的备份测试。
- `python -m unittest tools.web.tests.test_oss_catalog` 在补充结果一致性校验后单独复跑 5 项，全部通过。
- `python tools/check_public.py` 对 204 个 Git 索引文件检查通过。
