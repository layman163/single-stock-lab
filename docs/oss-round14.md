# 第十四批单股日线交易系统

基线 `1111306`，只增加[分片 023](../tools/web/static/opensource-strategies-023.json)。新入 22 条，20 条在 1005 根演示数据有成交，资金流反转和顺势吞没仅在其他样本成交。累计 428 条来源记录，52 条排除，376 条可运行。沿用原有 3 对合并，保守计 373 组，其中演示成交 323 组、零成交 50 组。原生另计。合成数据验证的是可执行性，不构成收益或策略质量证据。

## 从 131 个定义到 22 个发布条目

- [Essa Shakeel 的 quant-100](https://github.com/Essa-Shakeel/quant-100/tree/867232b637896097fc461e934878fdc563b70cf4/strategies)，MIT。100 个 signal 函数中，68 个归入组合或外部数据审查，8 个待核交易日历，7 个待核配权或组合信号，5 个常见或近似逻辑，12 个进入原版隔离对照。031 与已有 PyAlgo_RSI2 的多头部分接近，剔除后 11 个。
- [owen9527 与 minibt 贡献者](https://github.com/MiniBtMaster/minibt/tree/fa765e1c89568f8dba9747487265f73bd2c75dce/minibt/tradingsymtem)，Apache-2.0。31 个 SYSTEMS 配方中，3 个三行情无信号，8 个常见或重复，7 个后端算法待核，13 个进入移植对照。cci_zero 在指定后端退化为收盘对 SMA 的交叉，stoch_cross 与已有慢速随机反手仅有平滑窗口和事件细节差别，均剔除。保留 11 个。仅移植交易系统，不分发图形库，保留适用 NOTICE 与[完整许可](licenses/Apache-2.0.txt)。
- 扫描按原 Git 对象记录源 SHA-256，量化函数 AST 隐去数字，配方忽略标题与参数表，用于发现疑似重复。筛选分类是按固定版本复核的白名单，不能由形状哈希单独证明数学等价。发布再比较真实执行代码、指纹与已有带三行情证据的方向日期序列。上下轨突破与标准分反转虽事件日期相同，买卖恰好相反。两者都按原配方持有双向头寸。

## 执行约定

Quant 100 的每日权重源于当前及既往日线。原引擎按收盘到收盘计收益、现金计息并按换手计费。这里用工作台单股价格代替 SPY 或 QQQ，按收盘目标权重下单，下一开盘整股市价撮合，现金不计息。0/1 模型为零则平，为一且空仓时以现金除收盘价取整，未扣预留费用，满仓拒单后只要目标仍为一会再申请。拒单可能显著改变结果。080、086 仅提供九资产中独立一列，单列绝对权重至多 1/9，九列合计不触发总敞口缩放。按本账户每日权益乘带符号权重除收盘价向零取整。并未还原九资产组合。084 的退出按收盘判断，没有模拟盘中止损。

MiniBT 的原版交易系统给出 long_signal 和 short_signal，不指定数量。映射为一股多头、一股空头，零信号保持，反手合为净调仓。阿隆按原 lines=(1,0) 顺序比较，不能换成惯用方向。蜡烛类原版首根强制清零，趋势均线未满期时 rising 为假。所有方向与权重只使用截至当前的观察值。演示初始现金 100000，单边 0.05%，无额外滑点，不复现上游账户收益。

## 逐项验证

下表为成交笔数，拒单列仅针对演示行情。每个条目的说明与源码哈希、共享辅助文件、许可文件哈希、作者和固定源码链接均在分片中。

| 入口 | 演示 | 拒单 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| Quant100_005 | 12 | 33 | 13 | 13 | 2 |
| Quant100_032 | 39 | 121 | 10 | 8 | 0 |
| Quant100_033 | 77 | 181 | 72 | 67 | 67 |
| Quant100_035 | 41 | 100 | 8 | 5 | 0 |
| Quant100_064 | 24 | 90 | 26 | 22 | 10 |
| Quant100_080 | 794 | 0 | 559 | 520 | 518 |
| Quant100_083 | 14 | 218 | 6 | 31 | 12 |
| Quant100_084 | 10 | 196 | 11 | 15 | 9 |
| Quant100_085 | 28 | 80 | 12 | 4 | 0 |
| Quant100_086 | 726 | 0 | 510 | 528 | 504 |
| Quant100_087 | 62 | 227 | 8 | 18 | 33 |
| MiniBT_bbands_break | 12 | 0 | 9 | 34 | 22 |
| MiniBT_willr_reversal | 18 | 0 | 13 | 40 | 32 |
| MiniBT_aroon_trend | 12 | 0 | 11 | 40 | 26 |
| MiniBT_atr_rising | 245 | 0 | 366 | 381 | 312 |
| MiniBT_zscore_band | 12 | 0 | 9 | 34 | 22 |
| MiniBT_obv_trend | 126 | 0 | 62 | 57 | 55 |
| MiniBT_mfi_reversal | 0 | 0 | 15 | 31 | 13 |
| MiniBT_dpo_turn | 149 | 0 | 168 | 77 | 135 |
| MiniBT_roc_cycle | 82 | 0 | 35 | 47 | 74 |
| MiniBT_engulfing_signal | 0 | 0 | 17 | 17 | 15 |
| MiniBT_doji_reversal | 7 | 0 | 11 | 16 | 24 |

## 复现

在 Linux x86-64、CPython 3.12 的已配置隔离环境中，Q、M 分别指向以上固定提交的 Git 仓库，临时文件不要提交。参考程序只在无网络、只读挂载、无宿主凭据的 Bubblewrap 内执行。先应用 Studio 的 seccomp 和资源限制，再加载提取的原始函数、配方与按 SHA-256 锁定的 vector-ta wheel。使用最小行情对象，未启动任何上游交易客户端。三个 768 日样本逐项比较原版信号与逐日适配，绝对容差 1e-12。原版也独立计算 257 和 513 日前缀。测试夹具包含 25 个候选的方向或连续权重，保留三项未发布的对照。

```bash
D=$(mktemp -d)
python tools/import_daily_systems.py "$Q" "$M" "$D/in.json" --inventory "$D/scan.json"
python -m pip download --no-deps --only-binary=:all: vector-ta==0.2.8 -d "$D"
python tools/verify_system_sources.py "$Q" "$M" "$D"/*.whl "$D/tapes"
cmp "$D/tapes" tools/web/tests/daily_tapes.txt
python tools/validate_bulk_strategy_catalog.py validate "$D/in.json" --results "$D/validated.jsonl" --workers 3
python -m unittest discover -s tools/web/tests -p test_daily_systems.py
python tools/verify_fmz_http.py --systems
node tools/verify_daily_ui.cjs --systems
python tools/verify_daily_hub.py --systems
```

相同候选文件可复用按完整候选摘要校验的 JSONL 断点。发布器对已在目录中的条目跳过，新增条目必须重新隔离执行。可在添加新分片时使用 `publish --results "$D/validated.jsonl" --workers 3 --proof-dir "$D/proofs"` 输出本批三行情完整回放。每条在每种行情再从头执行两次截断样本，核对成交和权益。发布不从缓存恢复成绩。独立核算可用 `python tools/web/tests/test_daily_systems.py --proof-dir "$D/proofs"` 读取同轮结果，绑定条目 ID、输入和分片内完整回放摘要，逐项核对费用、数量、价格、时间、拒单和逐日权益。正常单测在有本地隔离器时重新执行，不依赖该目录。

4 vCPU 云端实测，初筛 131 个定义、128 组形状约 0.86 秒。25 个候选与 31 个 MiniBT 配方共用一个参考沙箱，对照约 3.1 秒。首次 Studio 检查与演示回测 16.9 秒，发布前重复验证、75 次完整行情及 150 次截断约 127.5 秒。独立账本用同轮回放复核 22 条约 2 秒。工作台 HTTP 逐条约 42.6 秒。时间受其他并行测试影响。子集采用同一批验证记录，未修改保留项的代码或摘要。

Chromium 逐条打开 25 个候选，分别使用 10000 和 100000 资金，50 次工作台回测共 198.5 秒。过滤后 22 条重新经 HTTP 回测约 37 秒，100000 资金下共 2490 笔成交、1246 次拒单，拒单集中在九个 0/1 权重系统。22 条的同源断点重入耗时 0.39 秒，未重复发布。针对性测试含独立启动的 66 次隔离账本回放，10 项共 92.2 秒。测试环境无网络的策略进程与本机 HTTPS 模拟工作端分开，未连接线上服务。

V2 复核使用本机 HTTPS 会话与独立的已认证拉取进程，25 个候选各 6 行均为 ok，逐项核对冻结版本、首行前缀一致、未声明滑点、私有远端默认关闭，共 363.1 秒。最终保留 22 个版本对应其中 132 行。工作台和 V2 测试并行，耗时不能简单相加。
