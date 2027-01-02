# 评判诊断与冻结批处理

## 在工作台查看

策略管理页按原流程选择任意来源，点击评判结果中的策略名称，展开「全期基础诊断」。原评判中心在全区间矩阵中点击单元格。两处均可导出 JSON 和带 BOM 的 CSV。诊断只汇总每只股票的全期基础场景，滚动、压力、重复窗口不重复计样。JSON 的 `methodology.diagnostics` 定义名称、单位、公式、样本类型，`rows[].metrics.diagnostics` 存值、样本数、缺失原因。数值比例 0.01 表示 1%。少样本、失败、未闭合及未知不补零。旧报告没有当前指标，原文可读，不回填。

V1 结构版本仍为 1，方法 1.3。管理页报告结构版本仍为 2，方法 3.0。六维权重、资格、基准、基础与高费率及延迟诊断均沿用原口径。全列表只展示探索分数，按相同记账口径筛选后才有名次。不得在旧版 2.2 任务中追加 3.0 成绩。保留旧运行环境完成在途任务，重测另建任务或独立目录。即使价格相同，股息、拆股、仓位及费用舍入仍可改变收益。

## 读数

令 r 为相邻交易日收盘权益的简单收益，b 为共同次开整股持有价格基准的简单收益，e = r − b。基准不含股息，不是外部指数。账户或基准非正时不解释收益率诊断。

|指标|计算与限制|
|---|---|
|CVaR 95%|至少 100 个日收益，取最差 ⌈N/20⌉ 项均值的相反数，允许负值|
|Ulcer Index|每日权益除以截至当日峰值再减一，平方均值开根号|
|Beta、Alpha|至少 60 个收益，Beta 为 cov(r,b)/var(b)，Alpha 为 252 × (均值 r − Beta × 均值 b)，零无风险率，基准方差退化时缺失|
|信息比率|至少 60 个收益，√252 × 均值 e / 样本标准差 e，零跟踪误差缺失|
|盈亏比、Profit Factor|前者为盈利周期平均净利除以平均净亏绝对值，后者为正项之和除以负项绝对值之和。无亏损时不报无穷大|
|平均持仓时间|只计已平周期，平仓与开仓交易日序号差，同日为零|
|资金利用率|绝对收盘持仓市值除以当日权益，再按日平均。未平仓也计入，可超过 100%|
|留出衰减|研究年化超额减留出年化超额。各自从现金重启，用 365.2425 / 实际日历天数作复利指数。正值表示变差|
|超额均值 HAC t|至少 252 日，均值除以 Newey–West 标准误，Bartlett 5 阶。方差退化时缺失。未做多重搜索校正，不能据此断言盈利或样本独立|
|参数敏感性、滑点|指定真实独立回放收益减基础收益，变化为比例差。默认关闭，不进入分数|

原生直接读取逐日账本和交易周期，含分腿、费用、已确认股息与拆股。Studio 以原始有符号成交重建净持仓和余款，逐日核对余款加收盘市值与实测权益。允许浮点误差绝对 1e-5 或相对 1e-9。仓位从零到零构成周期，分批买卖累计，反手按绝对股数分摊真实费用。不能对账时四项交易质量读数均缺失。只含价格回报，未假设借券或保证金。收益路径诊断对照冻结数据，不能证明没有未来函数。

## 可选附加回放

管理页选一条策略，展开「附加诊断」。可传已冻结顶层数值参数名及一个不同的新值，或传 1–100 整数基点不利滑点。原策略和参数不会写回。每项每标的多一次完整和一次前缀，最多 40 次。原生和本地隔离回放使用相同的不利开盘成交假设，买入价为 min(高, 开×(1+s))，卖出价为 max(低, 开×(1−s))，s 为基点除以一万。实际重新计算资金约束、费用与后续交易。原生可能缩量，Studio 可拒单，非市价委托、价格不符、无成交或前缀失败时缺失。远端协议没有这一能力，远端附加请求在入队前明确拒绝，不降级，不外发私有代码。未改动常规远端回放。原评判中心只读附加项状态。未设置扰动的字段缺失，不自动优化或猜测参数。

## 技术指标接口

在项目 Python 与隔离 Studio 内均可 `from stocklab.series import compute, SPECS, PARAMETERS`。示例为 `compute("atr", close, high=high, low=low, period=14)`。各数组等长且按时间递增，只传入已到达历史。返回等长列表，暖机和缺值为 None，非有限输入重置历史。周期 2–4096，分位 q 在 [0,1]。三个 DMI 分量用 plus_di、minus_di、adx。EMA 以首窗均值起步，ATR 使用 Wilder 平滑，NATR、ROC、willr 为百分数，OBV 首项为首日量。HMA 使用整数下取整半窗和平方根窗，quantile 线性插值，zscore 使用总体标准差，常数窗缺失。SPECS 给出首个有效索引。现有规则不自动切换算法。

## 独立离线入口

只处理已发布的公开 UID。使用安装项目及 web 依赖的 Linux 或 WSL2 环境，需要原有 Bubblewrap、seccomp 与允许用户命名空间。Windows 原生进程不替代隔离器。在 WSL2 Linux 文件系统中使用仓库外的私有空目录，勿用共享盘。默认两进程，可在 8 逻辑核上指定 20 个进程，内存和进程限额不足时降低并发。每个工作进程独立加载冻结输入，单进程写 SQLite。未指定快照时仅生成单股演示，不查询供应商。

```sh
python -m tools.web.offline_v3 "$HOME/v3-demo" --uid native:w75 --uid oss:1b3e121a4eadf220 --workers 2
python -m tools.web.offline_v3 "$HOME/v3-board" --snapshot "$SNAPSHOT" --sha256 "$SHA256" --all --workers 20 --behavior --limit 4
python -m tools.web.offline_v3 "$HOME/v3-board" --snapshot "$SNAPSHOT" --sha256 "$SHA256" --all --workers 20 --behavior
```

输入是授权离线副本的 `hub_inputs.freeze` 原始 UTF-8 JSON payload 与独立保存的 inputSha256。不要传 SQLite、历史分数或只有哈希的报告。其他 Windows 工具的私有格式未核实，应先在独立目录转换验证。顶层 scope 含 source、symbols、start、split、end、rolling、reference、version=1，records 按标的存 prices、benchmark、meta。沿用 hub_inputs.parse 逐项验证价格和基准字节摘要、符号、日期和覆盖。选用大盘规则时必须含真实完整基准。合成示例见 test_metrics_v3.synthetic_board。没有原始字节不能复用旧任务。

`--probes` 可指定 JSON 文件，如 `{"native:w75":{"sensitivity":["weight",70],"slippage":10}}`，十股需 `--budget 40`，全批上限 200 次额外执行。CLI 限定 1–20 个进程。重复完全相同命令可续跑，可改变进程数和本轮新增上限。代码摘要、解释器、关键依赖、快照、UID 与版本、权重、资金、股数、行为采集和压力方案变化必须另建目录。完整策略事务只插入一次，中断时未提交的策略下次整条重跑。已持久化的真实错误也保留，重测另建目录。私有 board.db 中保存压缩结果及可选轨迹和 SHA-256，SQLite 上限按默认页约 8 GiB。只分享检查后的 board.json 和 metrics.csv，不分享数据库或输入。离线摘要不含原始行情、代码和日权益。

## 行为筛查与选择风险

`--behavior` 仅接受同一冻结十股板，逐次从同轮 full/base 捕获权益、交易日期序号及有符号数量，网页默认不保存。完整任务才输出配对，先计算所有无序对，再限定双合格、同记账口径、十股完整对齐且至少八只双方都有成交与非恒定收益。双方空仓不加分，单边活跃或成交但收益退化无法过最低相关门槛。逐股计算后对共同活跃标的等权平均。五个下限都要满足。

|比较量|下限|
|---|---:|
|日收益 Pearson 均值与最小值|0.98、0.90|
|日收益样本标准差较小值除以较大值|0.95|
|交易日与方向集合交集大小除以并集大小|0.90|
|全期与留出各自收益、最大回撤共四维，逐维 1 − 绝对差 / max(绝对值和, 1e−12) 后平均|0.90|

按 UID 顺序贪心加入所有成员均通过的首个组，不能通过 A–B 和 B–C 推定 A–C。输出候选及非单元素组，不删记录，不计分。逐股票临时计算矩阵，不持久化全部配对。

同口径至少 20 条有效策略、每条至少八只有效交易、至少 1008 个共同收益间隔才计算分块选择反转率。按共同日期分八个相邻区块，取十股等权区块收益。70 种四选四组合中，以四块平均收益选优，在互补四块低于中位数记一次反转，并列按比例计。退化或覆盖不足返回原因。此为同一历史的探索诊断，选择可能已经使用留出数据，组合重叠且持仓跨区块，不能解释为独立样本或真实过拟合概率。

## 合成验证记录

- 基于 64b3206，对 31 条原生的 10,000 和 100,000 演示初资各生成一次全期基础 `native_trace`。包含权益、逐笔成交及手续费、换手的 62 个摘要与改前一致。另比对 1,000 个开源记录版本哈希，均未变。后者未逐条重新执行。
- `node tools/verify_strategy_hub.cjs --parity` 使用临时库、合成行情和公开策略副本。从实际页面检查混合筛选、报告详情、CSV 及 JSON。10,000 下原生 w75 为 51.81，开源 1b3e121a4eadf220 与测试副本均为 54.07。100,000 下分别为 51.88、53.89、53.89。与前版相同。新诊断不改变资格。
- 两个进程单股三条合成任务实测约 19 秒，包含附加回放。初资 100,000，w75 的 10 bp 压力收益差为 −0.21087 个百分点，权重 75 改为 70 的单次扰动为 −0.09615 个百分点。b64ec597530c8ecb 的 10 bp 回放 145 笔，收益差约 −0.00905 个百分点，周期 15 改为 18 时 109 笔，收益差约 +0.05404 个百分点。1b3e121a4eadf220 的保护单不支持该压力模型，返回缺失。以上都是合成样本。
- `test_metrics_v3.Offline` 构建 10 只合成股票各 140 日。先运行一条，重启后另两条并行，核对 30 条轨迹、3 个配对、首条结果字节不变，资金或快照变更拒绝。另用 1,031 条人工正弦轨迹、10 标的各 140 日测试配对模块，530,965 个可能对，499,965 个同口径可比对，约 2.4 秒，进程峰值约 133 MiB。仅为内存配对探针，不含策略回测及 SQLite 解压，不代表真实十股数据的耗时、重复率或盈利。
- 默认诊断不增加任何行情请求和隔离回放次数，仅增加全期序列统计与交易对账。旧任务没有完整 V3 所需证据，重新取得全量读数需另跑原场景和前缀。未在 Windows、20 进程负载、生产或真实账户上测试。

## WSL2 离线批处理补充

以下命令从固定提交仓库根目录、已安装研究与 Web 依赖的 Linux 虚拟环境执行。准备 Linux 私有目录，先设置环境变量 READY（已有清单所在目录）、START、END（原评测 ISO 起止日期）、PROVIDER、INDEX_PROVIDER（与可信来源记录逐字一致）。BWRAP 是可信 Linux 可执行文件的绝对路径，BWRAP_SHA256 来自独立核准的包清单。使用默认系统隔离器时可省略两个 bwrap 参数。无需 root，未改变宿主配置。不要把密钥写入参数。

```bash
set -eu
umask 077
SNAPSHOT="$HOME/v3-market.json"
BOARD="$HOME/v3-public"
SHA256=$(python -m tools.web.freeze_market "${READY:?}" "$SNAPSHOT" \
  --start "${START:?}" --end "${END:?}" --provider "${PROVIDER:?}" \
  --benchmark-provider "${INDEX_PROVIDER:?}")
printf '%s\n' "$SHA256"
mkdir -p "$BOARD"
python -m tools.web.offline_v3 "$BOARD" --snapshot "$SNAPSHOT" --sha256 "$SHA256" \
  --all --all-pairs --capital 100000 --stake 1 --cpu-limit 8 --workers 20 --nice 10 \
  --reserve-mib 2048 --worker-mib 512 --bwrap "${BWRAP:?}" \
  --bwrap-sha256 "${BWRAP_SHA256:?}" >>"$BOARD/runner.log" 2>&1
```

转换只执行一次，保存打印的摘要。资金和每笔默认股数是示例，开跑前核对原计划。清单按 UTF-8 读取，可带 BOM。支持以代码为键的对象，或 records/stocks/quotes/symbols 下的对象或含 symbol 的行数组。每行必须有 provider、currency（USD）、benchmark_provider、prices_sha256（也接受 price_sha256 或 sha256）和 reference_sha256（也接受 benchmark_sha256）。两个哈希分别对应 market/代码.csv 和 market/代码-benchmark.csv 的原始字节，不自动修复编码、换行或数据。若原清单字段不同，先人工核实映射，不能用待检文件自行补签。没有取用用户的实际文件来推断格式。

仅接受典型股票库十只，使用项目 CSV 字段及原始公司行动，基准代码 SPX。两份序列在区间内逐日等于 NYSE 日历，保留起点前预热，拒绝终点后数据。切分固定 2025-01-01。默认有滚动窗，原任务关闭时加 `--no-rolling`。若声明起止、切分、交易日数 sessions、first/last，须与上述配置及窗口一致。保存清单摘要及各 CSV 摘要，写新文件，转换过程不联网。校验不能独立证明清单本身可信。

- affinity 从当前可用集合取前 N 核，超出即拒绝。nice 只降优先级。限制单进程 BLAS 线程。上限 20，读取 MemAvailable 和可见 cgroup v2 祖先剩余额度取小，以 MiB 计算允许在途数为 min(上限, max(0, floor((可用量 − 保留量)/单任务预算)))。已占用内存也会压低实时准入，保守重复预留。预算是准入估算，不能硬性保证不发生 OOM。内存不足时进入 memory_wait，每两秒检查，不杀已运行作业。隔离器显式路径要求非链接、非 setid、组和其他人不可写，父进程及 spawn 子进程都检查摘要。仅从可信不可被替换的目录加载。
- 另一终端只读 `watch -n 5 cat "$HOME/v3-public/progress.json"`。通过预检并锁定后原子发布，心跳 15 秒。completed 为事务已提交条数，eligible 为合格条数，errors 为失败场景数，error_records 为有失败场景的条数，active 为已发未收的 UID。时间为 UTC，耗时按本次启动。发生强制中断时检查时间戳，SQLite 为准。
- `touch "$HOME/v3-public/STOP"` 停止继续派发。已提交给进程池的策略完整结束并保存，退出后显示 paused。待退出后明确移走 STOP，再用相同摘要重跑离线命令，不重新转换。已开始的导出不强制中断。新旧版本不可混入同一数据库，旧报告仍可读。进度目录只允许专用产物和 runner.log，其他日志放到外部。
- `--all-pairs`（或 `--export-pairs`）包含行为采集，可对同版本已采集行为的完整板直接导出。全部 CSV 带 UTF-8 BOM。all-pairs.csv.gz 流式写出全部无序对，common_active 为空表示未计算，reason 给出不可比原因。duplicate-candidates.csv 和 duplicate-groups.csv 使用原判定与完全连接分组。strategy-nearest-neighbor.csv 仅从可比对按五项 V3 相似度等权平均最高选邻居，同分选 UID 字典序最小，无证据留空，不推断唯一性。仅在进度 complete 后消费整套文件。
- candidate_v3 仍要求两边合格、同口径、十股完整、至少八只有共同有效交易，五项分别 ≥ 0.98、0.90、0.95、0.90、0.90。metric 为原四维。新增 multi_12 对每股全期、留出各取年化超额、最大回撤、Sharpe、波动率、log1p(换手)、log1p(成交数)，绝对差分别除以 0.05、0.05、0.5、0.10、0.5、0.5。两侧 120 项全部有限时取 1/(1+平均标准化绝对差)，否则留空。passes_with_multi_12 仅演示把最后一项替换为 multi_12 后的同门槛结果，既不替换原候选也不计入分数。
- 云端合成 1,031 条、各十股 140 日的导出和逐行读回得到 530,965 对，其中同口径可比 499,965，对应 1,013 行候选、1,031 行最近邻。含配对计算和写出约 10.76 秒，峰值约 139.5 MiB，不含真实回放。Linux 另用 2 核、nice 10 和显式隔离器跑演示，原生 w75 与开源 b64ec597530c8ecb 均合格，零场景错误。没有在真实 Windows WSL 或用户行情上执行。

## V3 定向复测 14 条

原运行时为 232b13750221f01d7069ca66536f39bc163c5c55。新代码仅用于新板。不要在旧任务目录中启动，也不要把诊断结果回填旧排行。已完成的失败情景不会在原目录内被覆盖。六维评分、资格、资金、手续费、撮合和沙盒限制不变。旧报告仍按生成时版本读取。

### 运行和验收

在新的 WSL Linux 工作树中使用核验过的提交和依赖。SNAPSHOT 指向已有的私有冻结 JSON，保留原始字节。复核原参数为资金 100000、默认股数 1。若不一致，先按原板参数核准新的清单，勿直接比较。BWRAP 和 BWRAP_SHA256 沿用已核准的隔离器绝对路径和摘要。以下只给这次复测创建新目录，首次运行时执行一次。

```bash
set -eu
umask 077
BOARD=$(mktemp -d "$HOME/v3-recheck14.XXXXXXXX")
printf '%s\n' "$BOARD"
SHA256=0380b2e5fe32355dd6a51f6e43c2c4f6c76f41b0574d47061253addf085bd13e
python -m tools.web.offline_v3 "$BOARD" \
  --snapshot "${SNAPSHOT:?}" --sha256 "$SHA256" \
  --selection docs/replay-v3-14.json --capital 100000 --stake 1 \
  --cpu-limit 8 --workers 4 --freqtrade-workers 2 --nice 10 \
  --reserve-mib 2048 --worker-mib 512 --behavior \
  --bwrap "${BWRAP:?}" --bwrap-sha256 "${BWRAP_SHA256:?}" \
  >>"$BOARD/runner.log" 2>&1
```

清单按 `oss:16位原ID` 和策略版本 hash 一一匹配，检查总数、重复、快照、初资、默认股数和评分版本。与 --all 或 --uid 互斥。快照本身绑定十股、起止、切分、滚动窗口与所有实际输入。--behavior 保留同板轨迹，局部配对范围仅限这 14 条。--freqtrade-workers 约束在途 Freqtrade 和 Freqtrade 社区策略总数，其他策略可使用空余槽位。省略时等于总进程数。总并发仍受动态内存准入约束。CPU 23 秒、墙钟 32 秒不变。暂停、查看和恢复使用上节流程，路径替换为实际 BOARD，续跑不再执行 mktemp。只对相同运行时、输入与清单续跑。

```bash
python - "$BOARD" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
spec = json.loads(Path("docs/replay-v3-14.json").read_text())
progress = json.loads((root/"progress.json").read_text(encoding="utf8"))
board = json.loads((root/"board.json").read_text(encoding="utf8"))
rows = board["summaries"]
assert progress["state"] == "complete" and board["snapshot"] == spec["snapshot"]
assert board["version"] == spec["version"] and board["complete"] == board["planned"] == 14
assert {u:r["hash"] for u,r in rows.items()} == {r["uid"]:r["hash"] for r in spec["records"]}
for uid,r in rows.items():
    print(uid, r["completed"], r["failureCounts"], r["prefixCounts"], r["eligible"])
assert all(r["expected"] == r["completed"] == 160 and not r["errors"]
           and r["prefixCounts"] == {"consistent":10} for r in rows.values())
PY
```

应检查 14 × 10 × 8 × 2 = 2240 个情景，另有 140 次全期基础前缀。合格条数另列。failureCounts 按运行器错误文本区分 wall_timeout、abnormal_exit_unknown 和 other_error。异常退出不能据持续秒数推断是哪个信号或 OOM。prefixCounts 分别展示 consistent、mismatch、error。若缺测试或失败，保留新板与日志调查，不把失败当零收益。

### 实现与云端合成证据

- TD 仅针对固定源码启用标量递推。比较收盘与四根前收盘，分别连续计数，相等时归零。第八根保存低点标志，第九根按原混合类型行的写前快照仅继承第八根，之后相对索引为 6−n、7−n。卖出计数超过八即退出。每根更新计数，前 29 根或挂单中仍不下单。订单代码保持原样。无全期预计算。测试夹具为旧版适配器原字节分行保存，含作者与许可。
- Linux 现有隔离器在趋势、周期、急跌、跳空、相等及第九根单独突破六类 160 根窗口中，对照旧版实际逐根信号、订单逻辑、持股、现金、成交、手续费、拒单、每日权益和 103 根截断。另在 1505 根全部执行结束后，才用旧向量函数复核已记录的每根信号。测试代码见 tools/web/tests/test_replay_repair.py。
- 单次 400 根合成周期旧版 10.050 秒、新版 0.772 秒，25 笔，输出相同。1505 根旧版 24.93 秒异常退出，原因未确认，新版 1.104 秒、98 笔。长窗未取得旧版完整成交，不能声称长窗旧版实跑结果一致。
- 两条随机示例使用各实例独立的 random.Random，种子字符串为 baseline-v1:原16位ID:标的:窗口首交易日。相同起点的前缀和成本情景共用随机序列起点。目录保留原始归属和之前的适配哈希，离线结果记录实际种子。未设种子的旧轨迹不可追溯，随机基线无投资含义。
- 14 条两路隔离跑合成周期 1505 根和 1003 根，全部前缀一致。其他 11 条 Freqtrade 代码未改，长窗单次 7.94–18.71 秒。另用同一组 UID 与版本、合成快照摘要，从离线 CLI 先存 1 条再续完 13 条，首条摘要不变。单标的 160 根、三个窗口、两费率共 84 情景，错误 0，14 个前缀一致，7 条合格，约 97 秒。未使用真实 Windows 输入，不能据此断言原全量超时已消除。

## 两次固定执行合成一份报告

仅限 232b137 原始全板和 b8bee1b 十四条复测板。它是带逐条执行来源的合成报告，不能当作全量重新执行或续跑数据库。命令在原有 Linux/WSL 评测虚拟环境运行，输入为两个已关闭且可信的私有任务目录和原始冻结文件。输出父目录须存在，目标目录须尚不存在，并位于仓库和两个任务目录之外。

```bash
set -eu
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m tools.compose_v3 \
  --original "${ORIGINAL_BOARD:?}" --repair "${REPAIR_BOARD:?}" \
  --snapshot "${SNAPSHOT:?}" --output "$HOME/v3-complete-verified"
```

- 两个 board.db 使用只读事务和共享锁。逐项核对完整目录摘要、两版运行时、14 条清单、快照与每股来源、Python 与包版本、隔离器配置、资金、默认股数、费用、窗口、基准记账、摘要、逐情景身份和轨迹。只接受保留行为轨迹、没有附加探针的两次指定执行。哈希用于完整性检查，不能证明不可信数据库是真实执行。
- 保留原 1017 条，整条替换 14 条，未按好坏择取个别情景。复核 1744 个确定性重叠成功情景的收益、回撤、换手、夏普、成交数、拒单、空头天数和偿付状态，及 49 份共同完整日期、权益和有符号成交轨迹。两条原未设种子的随机基线不要求新旧轨迹相同。
- 从情景重新计算 V3 资格和六维得分，核对原分数。在同口径合格记录内按得分降序并列排名，未合格留空。从保留和复测的真实十股轨迹重新计算全体相似度、最近邻、候选和完全连接分组。验证最终 167440 个情景、10310 个一致前缀后才发布。原生哈希连带包含整个 Web 模块版本，保留原执行哈希。
- 以 board.json 为完整摘要，composition 记录覆盖及方法，summaries 下每条 execution 包含执行提交、运行时、清单、结果与轨迹集合摘要。rankings.csv 可直接筛选。另有 metrics.csv 和四份配对文件。工作库仅用于临时处理，原数据库、旧报告和行情均不修改。输出不包含源代码、行情或每日权益，仍须保存在私有目录。
- 拒绝校验时先检查输入目录、快照、提交和原评测环境。若无法证实两个输入兼容，请用统一提交和原始快照在全新目录以 --all --all-pairs 和 --freqtrade-workers 2 全量重跑，不修改旧数据库、不放宽检查。
