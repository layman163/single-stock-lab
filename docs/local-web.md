# 本地网页版与行情监控

查看[本地特征库、离线回测和美股夜盘](feature-library.md)，了解自动采集、财报与文本、时段口径和本地补充数据。

网页版在本机运行。打开股票代码模式时会请求外部行情。若只想离线使用合成数据，运行 `python -m stocklab demo` 或使用终端菜单。无需为命令行安装行情依赖。

## macOS 启动

安装 Python 3.11 或更高版本，在仓库根目录双击以下任一启动器。

- `启动网页版.command` 首次运行会建立或复用仓库里的 `.venv`，安装项目与行情日历依赖，并打开 [本地工作台](http://127.0.0.1:8765/)。
- `启动单股回测.command` 打开终端菜单，支持合成行情和本地 CSV。

首次安装需要联网。保留网页版的终端窗口，按 Control+C 停止服务。更新代码后重启服务并刷新网页。若使用 ZIP 下载，确认解压后脚本仍有执行权限，也可以从项目根目录运行 `zsh 启动网页版.command`。

## 手动部署

在仓库根目录操作。以下命令适用于 macOS 和 Linux。Windows 可使用 `.venv\Scripts\python.exe` 替换 `.venv/bin/python`。使用支持的 Python 版本创建环境。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[web]"
.venv/bin/python -I tools/web/server.py --port 8765
```

打开 [回测工作台](http://127.0.0.1:8765/) 或 [行情监控](http://127.0.0.1:8765/#monitor)。默认服务仅监听本地回环地址。不要把它通过反向代理暴露到公网。端口被占用时，换用其他端口并相应修改网页地址。只运行一份监控服务。需要另外开一个回测窗口且保留原监控时，可使用 `python -I tools/web/server.py --port 8766 --backtest-only`，打开[仅回测工作台](http://127.0.0.1:8766/)。

### 离线看图与可选指标库

服务启动后可直接打开[合成行情的 K 线信号](http://127.0.0.1:8765/?source=demo&view=signals&rules=ma200,macd,rsi,band,cmf)。这个入口使用示例价格，图表脚本从本机加载。默认入口仍使用股票代码模式。若改了端口，请同时更新链接里的端口。

在运行服务的同一虚拟环境执行 `python -m pip install -e ".[web,research]"` 并重启服务，即可在「回测指标计算」中选择 TA-Lib。选择后重新运行回测，结果顶部会显示 TA-Lib。未安装时仍可使用内置算法和全部图表。行情监控继续用内置算法。参见[色带与相关性](web-strategies.md#色带与相关性)和[开源组件的分工](open-source.md)。

## 手机访问

仅在可信的家庭或专用局域网中启用。连接使用 HTTP，配对码、行情文件、策略参数和回测结果在局域网上传输时没有加密。请勿使用公共 Wi-Fi、路由器端口转发或公网隧道。

1. 先停止正在运行的网页版。在仓库根目录创建虚拟环境并安装或更新 `.[web]`，其中包含本地生成二维码的依赖。
2. 查看电脑连接该网络的 IPv4 地址和子网前缀长度。示例中的 `192.168.1.23/24` 代表电脑地址 `192.168.1.23` 和子网掩码 `255.255.255.0`。请替换为自己的实际值，避免选中 VPN 或虚拟网卡。
3. 在下方两组命令中选择一组。只在首次使用时需要创建虚拟环境。

Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[web]"
Get-NetIPAddress -AddressFamily IPv4 | Format-Table InterfaceAlias,IPAddress,PrefixLength
.\.venv\Scripts\python.exe -I -X utf8 tools/web/lan.py 192.168.1.23/24
```

macOS 或 Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[web]"
.venv/bin/python -I tools/web/lan.py 192.168.1.23/24
```

在电脑上打开终端显示的[配对页](http://127.0.0.1:8765/phone)。手机接入同一局域网后，用相机扫码，或在手机浏览器输入配对页显示的局域网地址和 8 位配对码。手机上的 `127.0.0.1` 指向手机自身。使用 `--port` 修改端口时，以终端显示的地址为准。

服务同时监听电脑回环地址和指定的私有 IPv4 地址，仅接受所选子网的手机连接。启动器不会更改防火墙。若访问超时，请检查设备隔离设置和电脑防火墙，仅向可信网卡和对应子网放行所用的 TCP 端口。电脑 IP 改变后，用新地址重启并重新扫码。

配对后可以回测、下载报告和管理同一份监控任务。手机端不能读写 Alpaca 设置。请在[电脑本机工作台](http://127.0.0.1:8765/)配置行情密钥。策略偏好保存在各自浏览器中，回测报告、行情缓存和监控状态保存在运行服务的电脑上。

请勿分享二维码或配对码。在电脑配对页更换配对码会立即撤销旧会话。会话与浏览器和设备 IP 绑定，最长保留 30 天。服务重启或手机 IP 改变后需要重新配对。关闭浏览器不会停止监控，请保持电脑唤醒并保留终端窗口。可以在电脑配对页停止服务，也可以在终端按 Control+C。

## 行情与凭据

- 美股可在页面右上角连接 Alpaca。只访问行情和公司行动接口，不查询券商账户或提交订单。可选 macOS 钥匙串、仅保存在当前服务内存，或启动前提供环境变量 `APCA_API_KEY_ID` 和 `APCA_API_SECRET_KEY`。设置了环境变量时优先使用它们。不要把密钥写入源码、命令历史或分享的回测文件。
- 美股分时回测依赖 Alpaca。监控默认使用 IEX 单交易所数据，可选 SIP 综合行情。SIP 分时检查从 K 线收盘后 15 分 5 秒开始，数据源更新、网络和任务排队可能增加等待时间。同一策略在不同数据源上可能产生不同信号。日线和月末日线确认另外预留收市后约 30 分钟。
- 沪深和港股日线优先使用腾讯财经。沪深分钟线使用新浪财经，港股分钟线使用东方财富。可用历史、分红信息和请求额度因数据源而异，分时历史通常短于日线。页面显示实际来源和可用区间。请遵守各行情服务的使用条款。
- 回测支持代码、示例或本地 CSV。分时回测使用已完成的常规交易日。工作台按 20 组展示 24 个内置方案，可分别设置每个周期的参数并比较同组方案。参见[网页策略与组合](web-strategies.md)，了解信号计算、票数和加权目标仓位。收盘判断，下一根开盘模拟成交。整股模拟未涵盖各交易所的全部交易、税费和结算限制。

### 连接 Alpaca 模拟账户

在 [Alpaca 官网](https://app.alpaca.markets/signup)注册并验证邮箱。进入 [Paper Trading](https://docs.alpaca.markets/us/docs/paper-trading) 后，在 [Dashboard](https://app.alpaca.markets/dashboard/overview) 的 API Keys 区域生成模拟密钥。Secret 仅首次显示，请妥善保存。重新生成会使旧密钥失效。回测无需实盘开户或入金。

在[电脑本机的行情设置](http://127.0.0.1:8765/?source=demo#alpaca)填写 Key ID 和 Secret Key。点击「验证并连接」会验证历史日线与公司行动权限。工作台只向 `data.alpaca.markets` 发送 Alpaca 凭据。历史 SIP 可用不代表拥有实时 SIP 权限。IEX 的成交笔数和量价只覆盖单一交易所。

在配置了 OneDrive 的 Windows 电脑上，也可先点「加密备份到 OneDrive」，再点「从 OneDrive 连接」。文件为 `OneDrive/key/Alpaca-Paper.dpapi`。首次备份会校验能否解密，不覆盖已有文件。工作台通过 [Windows DPAPI](https://learn.microsoft.com/zh-cn/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) 在写入前加密两项值，通常只能在同一台电脑上用同一 Windows 账户还原。云端同步由本机 OneDrive 客户端负责。默认启动不读取密钥文件。重新启动服务后，点「从 OneDrive 连接」即可载入。启动 server.py 时显式指定 `--restore-paper` 也可在本次启动时连接。断开只清除本次连接，保留加密文件。

## 市场数据与导出

回测完成后，在「绩效对比」旁选择「市场数据」。可直接打开[美股示例](http://127.0.0.1:8765/?ticker=AAPL&view=market)或[A 股示例](http://127.0.0.1:8765/?ticker=600519&view=market)。表格默认按时间倒序，点列名排序。市场成交笔数统计行情源记录的交易，策略成交笔数统计模拟订单。切换到「K 线信号」，移动光标可逐根核对成交量、市场成交笔数和成交量加权均价（VWAP）。

| 市场 | 可用数据 | 日期和覆盖范围 |
| --- | --- | --- |
| 全部 | K 线、成交量、拆股倍数、每股分红 | 仅回测区间，不含指标预热。价格与图表采用相同的公司行动处理方式。 |
| 美股 · Alpaca | 成交笔数、VWAP、逐笔成交、买一卖一价格与数量、交易场所 | 1 小时数据由常规时段的 30 分钟线合并，笔数求和，VWAP 按成交量加权。逐笔与报价各取回测结束日常规时段最后一页，最多 200 条，使用纽约时间。报价量在 2025 年 11 月 3 日前按整手，此后按股。[报价字段](https://docs.alpaca.markets/us/reference/stockquotesingle-1) |
| 美股 · 公开披露 | Nasdaq 空头持仓、[SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) 公司财报 | 空头持仓按结算日列出来源提供的近期记录。美元 US GAAP 财报按 10-Q 和 10-K 原始提交日筛选。一个报告只合并同一期间的流量，资产负债取期末值。 |
| 沪深 A 股 · 东方财富 | 融资余额、融资买入与偿还、融券余量、融券卖出与偿还、股东户数、业绩公告 | 两融按交易日，股东户数与业绩按公告日。报告期末和统计日另列。 |
| 港股 | [香港证监会](https://www.sfc.hk/en/Regulatory-functions/Market/Short-position-reporting/Aggregated-reportable-short-positions-of-specified-shares)须申报淡仓、港交所股票期权持仓与成交量 | 淡仓取区间内最近 6 期周报，仅包含达到申报门槛的持仓。期权取回测结束日的日报，认购、认沽分别列示。 |

额外表格在点选时查询。公开数据源只接收查询所需的证券标识、日期或报表请求。示例行情与本地 CSV 不触发额外在线查询。统计日和结算日可能早于公开时间。工作台不会推断主动买卖方向、完整委托簿或撤单，也不会把这些观察数据用于策略、仓位或提醒。

「下载 CSV」导出当前表格的全部已获取记录，分页不影响导出。缺失值在网页中显示为「—」，在 CSV 中留空。`market.csv` 按时间升序列出本次回测 K 线。其余表格按时间降序，带来源和获取时间。获取成功后，「导出结果」会增加对应的 CSV，「全部回测文件」也会包含这些文件。已下载的 ZIP 不会自动更新。数据源不可用时可以单独重试，不需要重跑回测。

## 监控和本地数据

在「行情监控」中填入一个或多个代码，选择 K 线周期、日期范围、每日时段和策略，点击「开始监控」。时段按各上市地的收盘时间筛选。日历会排除已知的休市时段。历史 K 线用于指标预热，启动前的信号不会推送。策略独立估计模拟目标仓位，首次检查可能产生建仓提示。提醒没有考虑实际账户、成交、手续费或交收。

关闭网页后，只要电脑保持唤醒、服务仍在运行，就能继续监控。网页保留提醒，macOS 还支持桌面通知，可用「发送测试通知」确认系统是否允许显示。暂停、恢复和移除只作用于指定任务。已有任务的参数固定在创建时，调整工作台不会改变这些任务。

行情缓存位于 `cache/`，回测报告位于 `runs/web/`，监控状态和提醒位于 `private/monitor/`。浏览器本地存储保存策略偏好。以上数据均留在本机，不要将这些目录、原始行情或凭据提交到仓库。

## 离线测试

在已安装网页依赖的环境中运行。测试使用合成行情和模拟接口，不需要 Alpaca 账户。

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest discover -s tools/web/tests -v
.venv/bin/python tools/check_public.py
```
