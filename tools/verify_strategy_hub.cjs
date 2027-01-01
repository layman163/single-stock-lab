// Run from the repository root, with Playwright available to Node. Uses only a temporary personal library.
const { chromium } = require("playwright"),
  crypto = require("crypto"),
  { spawn } = require("child_process"),
  assert = require("assert/strict");
const key = crypto.randomBytes(32).toString("hex"),
  s = spawn(
    process.env.PYTHON || "python",
    [
      "-c",
      'import server,tempfile\nwith tempfile.TemporaryDirectory() as d,server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler) as h:\n h.hub_root=d;server.evaluation.REPORTS=server.Path(d)/"reports";print(h.server_port,flush=True);h.serve_forever()\n',
    ],
    {
      env: {
        ...process.env,
        PYTHONPATH: "tools/web",
        STOCKLAB_HUB_TOKEN_SHA256: crypto
          .createHash("sha256")
          .update(key)
          .digest("hex"),
      },
    },
  );
s.stderr.pipe(process.stderr);
let started = false;
s.once("exit", () => {
  if (!started) process.exitCode = 1;
});
s.stdout.once("data", async (port) => {
  started = true;
  let b;
  try {
    b = await chromium.launch({
      executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
      headless: true,
    });
    const url = "http://127.0.0.1:" + String(port).trim() + "/strategies";
    async function connect() {
      const p = await (await b.newContext()).newPage();
      p.setDefaultTimeout(12000);
      p.on("pageerror", (x) => console.log("pageerror", x.message));
      await p.goto(url);
      await p.waitForFunction(() =>
        document.querySelector("#msg").textContent.includes("只读"),
      );
      await p.fill("#token", key);
      await p.click("#connect");
      await p.waitForSelector("#login", { state: "hidden" });
      return p;
    }
    const p = await connect();
    const batches = [
      ["--risk67", ["MingCeFinal", "OzsoyFinal", "QSPFinal", "ViprasolTargetsFinal"], 18],
      ["--risk66", ["XiaoSignals"], 29],
      ["--risk65", ["StocksXMore", "ViprasolTargets"], 24],
      ["--risk64", ["StocksXClasses"], 22],
      ["--risk63", ["LiangTargets", "LudoonSignals"], 17],
      ["--risk62", ["StocksXRecords", "LiangDailyRecords", "LudoonRecords"], 8],
      ["--risk61", ["SwingOffline"], 5],
      ["--risk60", ["StockDaily"], 3],
      ["--risk59", ["QRDaily"], 2],
      ["--risk58", ["QuantVol", "NiftyCash"], 2],
      ["--risk57", ["TradeLab"], 4],
      ["--risk56", ["Dolinska", "Emmadi", "RavenDaily", "LiuDaily"], 5],
      ["--risk55", ["TradeBotResearch", "NexusDaily", "AcademyDaily", "HimDaily"], 8],
      ["--risk54", ["Duckling"], 13],
      ["--risk53", ["TradeBotDaily"], 14],
      ["--risk52", ["WCSignals","BTWeb"], 4],
      ["--risk51", ["WCClassic"], 5],
      ["--risk50", ["CrazyAlgo"], 3],
      ["--risk49", ["TrendLab"], 9],
      ["--risk48", ["BLLResearch"], 2],
      ["--risk47", ["LudoonCalendar","LabFlow","GordeWeights"], 4],
      ["--risk46", ["Ludoon","LabGuards"], 8],
      ["--risk45", ["LabTargets"], 9],
      ["--risk44", ["LiangDaily"], 5],
      ["--risk43", ["MingCe"], 12],
      ["--risk42", ["QuantSim","StocksXSignal"], 14],
      ["--risk41", ["StocksXRules"], 21],
      ["--risk40", ["StocksXDaily"], 22],
      ["--risk39", ["FinlibDaily","StocksX"], 23],
      ["--risk38", ["Finlib","OrchDaily"], 13],
      ["--risk37", ["Rohith","Gowda"], 20],
      ["--risk36", ["Saraid","HackDaily"], 15],
      ["--risk35", ["Ozsoy","QSP","QuantiHack"], 25],
      ["--risk34", ["XiaoDaily"], 18],
      ["--risk33", ["XiaoResearch"], 23],
      ["--risk32", ["Xiao"], 20],
      ["--risk31", ["Monagan", "HuyQuant", "Voleti"], 10],
      ["--risk30", ["TGTBT", "WRG"], 2],
      ["--risk29", ["QuantApp", "StratPy", "Falsify"], 5],
      ["--risk28", ["SysStrat"], 11],
    ];
    const riskBatch = batches.find(([flag]) => process.argv.includes(flag));
    if (riskBatch) {
      const [flag, frameworks, expected] = riskBatch;
      const catalog = await (await p.request.get(new URL("/opensource-strategies.json", url).href)).json();
      const rows = catalog.entries.filter(r => frameworks.includes(r.framework));
      assert.equal(rows.length, expected);
      if (flag === "--risk39") {
        rows.push(...catalog.entries.filter(r => r.framework === "Finlib" || r.id === "99d6c54687edb6a3"));
        assert.equal(rows.length, expected + 9);
      }
      const studio = p, notices = new Map();
      for (const row of rows) {
        await p.fill("#query", "oss:" + row.id);
        await p.click(".item button");
        const notice = p.locator("#fields .oss-risk");
        await notice.waitFor({state: "visible"});
        const shown = await notice.innerText();
        if (row.id === "99d6c54687edb6a3") {
          assert.match(shown, /历史验收值 308 笔.*修复版 309 笔.*不重复扣费/);
          assert.ok(shown.endsWith(row.note));
        } else if (row.framework === "Finlib") {
          assert.match(shown, /旧账本历史验收值.*修复版已记录/);
          assert.ok(!shown.includes("可能漏记"));
        } else assert.equal(shown, row.note);
        if (flag !== "--risk28") assert.match(row.note, /标准化研究回放.*原成本及收益不可直接比较.*不代表可投资业绩/);
        else assert.match(row.note, /不模拟借券.*强平.*持续偏离目标.*不能当作可投资业绩/);
        await p.click("#dismiss");
        notices.set(row.id, shown);
      }
      await p.fill("#query", "native:w75");
      await p.click(".item button");
      await p.waitForSelector("#editor[open]");
      assert.equal(await p.locator("#fields .oss-risk").count(), 0);
      for (const row of rows) {
        const shown = notices.get(row.id);
        await studio.goto(new URL("/studio?opensource=" + row.id, url).href);
        const banner = studio.locator("#ossRisk");
        await banner.waitFor({state: "visible",timeout:12000});
        assert.equal(await banner.innerText(), shown);
        await studio.click("#new");
        assert.equal(await banner.isVisible(), false);
        console.log("Visible", row.entry);
      }
      if (flag === "--risk39") {
        await studio.goto(new URL("/#opensource", url).href);
        await studio.fill("#search", "QSP_ts_momentum");
        const summary = studio.locator(".python-row .library-summary");
        await summary.waitFor({ state: "visible", timeout: 12000 });
        assert.match(await summary.innerText(), /历史验收 308 笔.*修复版 309 笔/);
        assert.match(await summary.getAttribute("title"), /不重复扣费/);
        console.log("Visible", await summary.innerText());
      }
      return;
    }
    if (process.argv.includes("--parity")) {
      const source = "oss:1b3e121a4eadf220";
      async function checkProfiles(page, selector, table, count) {
        const all = async () => {
          assert.match(await page.innerText("#scoreHeading"), /探索性评分/);
          assert.doesNotMatch(await page.innerText(table), /第\s*\d+\s*名/);
          assert.equal(await page.locator(table + " tr").count(), count);
        };
        await all();
        for (const basis of ["实际股数含股息", "折算股数仅价格"]) {
          await page.selectOption(selector, basis);
          const rows = await page.locator(table + " tr").allInnerTexts();
          assert.equal(rows.length, basis === "实际股数含股息" ? 1 : count-1);
          assert(rows.every(row => row.includes(basis) && row.includes("第 1 名")), rows.join());
        }
        await page.selectOption(selector, "");
        await all();
      }
      for (const cash of ["10000", "100000"]) {
        await p.fill("#capital", cash);
        await p.click("#clear");
        for (const uid of ["native:w75",source,"private:"]) {
          await p.fill("#query", uid);
          await p.locator(".item input").check();
          await p.click(".item button");
          await p.getByText("回放已保存版本").click();
          await p.waitForSelector("text=演示完成");
          assert.match(await p.innerText("#fields"),new RegExp(cash+" 初资"));
          if (uid === source && cash === "10000") {
            await p.getByText("分叉为私有副本").click();
            await p.waitForSelector("text=保存新版本");
          }
          await p.click("#dismiss");
        }
        assert.match(await p.innerText("#selected"),/^已选 3 /);
        await p.click("#run");
        await p.waitForFunction(() => document.querySelector("#progress").textContent.includes("已完成") &&
          document.querySelectorAll("#scores button").length===3,null,{timeout:120000});
        assert.equal(await p.inputValue("#ranking"),"");
        assert.match(await p.innerText("#accountingWarning"),/不可直接比较/);
        assert.match(await p.innerText("#scores"),/实际股数含股息/);
        assert.match(await p.innerText("#scores"),/折算股数仅价格/);
        const scores=await p.locator("#scores tr").evaluateAll(rows=>rows.map(r=>[r.cells[1].innerText,r.cells[r.cells.length-1].innerText]));
        assert(scores.every(x=>x[1]==="0"));
        const valid=scores.filter(x=>x[0]!=="—").map(x=>Number(x[0]));
        assert.deepEqual(valid,[...valid].sort((a,b)=>b-a));

        console.log("mixed",cash,scores);
        for (const item of await p.locator("#scores button").all()) {
          await item.click();
          await p.click("#fields details summary");
          assert.match(await p.innerText("#fields"), /CVaR 95%/);
          assert.match(await p.innerText("#fields"), /Profit Factor/);
          const download=p.waitForEvent("download");
          await p.getByText("导出诊断 CSV").click();
          const csv=require("fs").readFileSync(await (await download).path(),"utf8");
          assert.equal(csv.trim().split("\n").length,14);
          assert(!/import backtrader|equity|prices_sha256/.test(csv));
          await p.click("#dismiss");
        }
        await checkProfiles(p, "#ranking", "#scores", 3);
        await p.selectOption("#ranking","折算股数仅价格");
        assert.equal(await p.locator("#scores button").count(),2);
        const pair=await p.locator("#scores tr").evaluateAll(rows=>rows.map(r=>r.cells[1].innerText));
        assert.equal(pair[0],pair[1]);
      }
      await p.click("#clear");
      await p.fill("#query","native:w75");
      await p.locator(".item input").check();
      await p.getByText("附加诊断（可选，不计分）").click();
      await p.fill("#slipBp","10");
      await p.fill("#probeName","weight");
      await p.fill("#probeValue","70");
      await p.click("#run");
      await p.waitForFunction(() => document.querySelector("#progress").textContent.includes("已完成 · 1 / 1"));
      await p.click("#scores button");
      const exported=p.waitForEvent("download");
      await p.getByText("导出单策略报告").click();
      const reportBody=JSON.parse(require("fs").readFileSync(await (await exported).path(),"utf8"));
      const diag=reportBody.rows.find(r=>r.window==="full" && r.scenario==="base").metrics.diagnostics;
      assert.equal(diag.slippage.bp,10);
      assert.equal(diag.sensitivity.changed,70);
      assert.equal(reportBody.summaries[0].score,51.88);
      assert(!JSON.stringify(reportBody).includes("import backtrader"));
      console.log("probes",diag.slippage.value,diag.sensitivity.value);
      await p.goto(new URL("/evaluation", url).href);
      await p.waitForSelector("#strategyList input");
      await p.selectOption("#dataSource", "demo");
      await p.uncheck("#rolling");
      for (const id of ["w75",source.slice(4)]) {
        await p.fill("#strategySearch",id);
        await p.locator("#strategyList input").check();
      }
      await p.click("#startEvaluation");
      await p.waitForSelector("text=评判已完成", { timeout: 90000 });
      await checkProfiles(p, "#engineFilter", "#scoreTable tbody", 2);
      await p.locator("#matrixTable .matrix-cell").first().click();
      await p.click("#cellDetail summary");
      assert.match(await p.innerText("#cellDetail"),/Ulcer Index/);
      assert.equal(await p.locator("#diagExport button").count(),1);
      // Re-render an in-memory legacy shape without changing the saved report.
      await p.evaluate(() => {
        const old = structuredClone(report);
        delete old.methodology.scored_scenarios;
        delete old.methodology.diagnostics;
        for (const row of old.summaries) delete row.basis;
        render(old);
      });
      assert.equal(await p.locator("#scoreTable tbody tr").count(),1);
      assert.match(await p.innerText("#scoreTable tbody"), /第 1 名/);
      assert.equal(await p.locator("#engineFilter option:disabled").count(),1);
      assert.equal(await p.locator("#diagExport button").count(),0);
      console.log("mixed, filtered, cleared and legacy views OK");
      return;
    }
    await p.fill("#query", "native:w75");
    await p.click(".item button");
    await p.getByText("分叉为私有副本").click();
    await p.waitForSelector("text=保存新版本");
    const a = await connect();
    await a.selectOption("#source", "private");
    await a.click(".item button");
    await a.waitForSelector("text=保存新版本");
    await p.getByLabel("名称", { exact: true }).fill("同步测试");
    await p.getByText("保存新版本").click();
    await p.waitForSelector("text=查看上一版本");
    await a.getByText("保存新版本").click();
    await a.waitForSelector("text=版本冲突", { timeout: 4000 });
    await a.click("#dismiss");
    await a.click("#sync");
    await a.waitForSelector("text=同步测试");
    console.log("sync and stale write OK");
    await p.click("#dismiss");
    const uploaded = [];
    p.on("request", (r) => {
      if (r.url().endsWith("/api/hub") && r.postDataJSON()?.action === "save")
        uploaded.push(r.postDataJSON());
    });
    await p.evaluate(() =>
      localStorage.setItem(
        "stocklab.studio.v1",
        JSON.stringify([
          {
            name: "旧策略",
            kind: "strategy",
            id: "abc",
            versions: [
              {
                entry: "Buy",
                version: 1,
                code: "import backtrader as bt\nfrom stocklab.custom import Positive as signal\nclass Buy(bt.Strategy):\n    def next(self):\n        if not self.position and signal(self.data.close[0]):\n            self.buy()",
              },
            ],
          },
          {
            kind: "indicator",
            id: "indicator:Positive",
            name: "Positive",
            versions: [
              { version: 7, code: "def Positive(price):\n    return price>0" },
            ],
          },
          ...Array.from({ length: 32 }, (_, i) => ({
            kind: "indicator",
            name: "Unused" + i,
            versions: [
              { version: 1, code: "def Unused" + i + "():\n    return 5" },
            ],
          })),
        ]),
      ),
    );
    assert(
      await p.evaluate(() => {
        const lib = JSON.parse(localStorage.getItem("stocklab.studio.v1"));
        const first = StockLabDependencies.resolve(["Positive"], lib);
        lib[2].versions[0].code = "unrelated";
        const same = StockLabDependencies.resolve(["Positive"], lib);
        lib[1].versions[0].code = "changed";
        const prior = StockLabDependencies.resolve(["Positive"], lib, first);
        return (
          JSON.stringify(first) === JSON.stringify(same) &&
          JSON.stringify(prior) === JSON.stringify(first)
        );
      }),
    );
    const legacy = await p.context().newPage();
    legacy.setDefaultTimeout(30000);
    await legacy.goto(new URL("/studio#saved=abc", url).href);
    await legacy.selectOption("#source", "demo");
    const runReply = legacy.waitForResponse(
      (r) =>
        r.url().endsWith("/api/studio") &&
        r.request().postDataJSON().action === "run",
    );
    await legacy.click("#run");
    const replay = await runReply;
    assert.deepEqual(Object.keys(replay.request().postDataJSON().modules), [
      "Positive",
    ]);
    assert.equal((await replay.json()).fills.length, 1);
    await legacy.goto(new URL("/evaluation", url).href);
    await legacy.waitForSelector("#strategyList input");
    await legacy.selectOption("#dataSource", "demo");
    await legacy.uncheck("#rolling");
    await legacy.click("#clearStrategies");
    await legacy.click('button[data-type="saved"]');
    await legacy.click("#selectVisible");
    const batch = legacy.waitForRequest(
      (r) =>
        r.url().endsWith("/api/evaluation") &&
        r.postDataJSON().action === "start",
    );
    await legacy.click("#startEvaluation");
    const selected = (await batch).postDataJSON().strategies;
    assert.equal(selected.length, 1);
    assert.deepEqual(Object.keys(selected[0].modules), ["Positive"]);
    await legacy.waitForSelector("text=评判已完成", { timeout: 60000 });
    await legacy.close();
    console.log(
      "legacy Studio and V1 both sent exactly one imported dependency",
    );
    await p.click("#migrate");
    assert(
      (await p.locator("#info").innerText()).includes("1 条策略 / 33 个指标"),
    );
    assert(
      (await p.locator("#info").innerText()).includes(new URL(url).origin),
    );
    p.once("dialog", (d) => d.accept());
    const download = p.waitForEvent("download");
    await p.getByText("导出本浏览器私有文件").click();
    const file = await (await download).path();
    await a.click("#migrate");
    assert((await a.locator("#fields").innerText()).includes("其他设备"));
    await a.locator('input[type="file"]').setInputFiles(file);
    await a.waitForSelector("text=旧策略 · v1");
    assert(
      (await a.locator("#info").innerText()).includes("1 条策略 / 33 个指标"),
    );
    await a.click("#dismiss");
    console.log("explicit transfer into empty second profile OK");
    await p.getByText("旧策略 · v1").click();
    p.once("dialog", (d) => d.dismiss());
    await p.getByText("确认导入").click();
    await p.waitForTimeout(200);
    assert(await p.locator("#editor").isVisible());
    assert.equal(uploaded.length, 0);
    p.on("dialog", (d) => d.accept());
    await p.getByText("确认导入").click();
    await p.waitForSelector("text=保存新版本");
    await p.click("#dismiss");
    assert(
      await p.evaluate(() => !!localStorage.getItem("stocklab.studio.v1")),
    );
    assert.deepEqual(Object.keys(uploaded[0].modules), ["Positive"]);
    assert.equal(uploaded[0].moduleVersions.Positive, 7);
    await a.click("#sync");
    await a.fill("#query", "旧策略");
    await a.click(".item button");
    await a.waitForSelector("text=原历史依赖未知");
    await a.getByText("回放已保存版本").click();
    await a.waitForSelector("text=演示完成");
    assert((await a.locator("#fields").innerText()).includes("1 笔成交"));
    await a.click("#dismiss");
    console.log("1/33 migration, independent authenticated Studio OK");
    await p.fill("#query", "");
    await p.selectOption("#source", "private");
    await p.click("#all");
    await p.click("#run");
    await p.click("#cancel");
    await p.waitForFunction(() =>
      document.querySelector("#progress").textContent.includes("已暂停"),
    );
    await p.evaluate(() => {
      const lib = JSON.parse(localStorage.getItem("stocklab.studio.v1"));
      lib[1].versions[0] = {
        version: 8,
        code: "def Positive(price):\n    return False",
      };
      lib[2].versions[0].code = "unrelated edit";
      localStorage.setItem("stocklab.studio.v1", JSON.stringify(lib));
    });
    await p.click("#resume");
    await p.waitForFunction(
      () => document.querySelector("#progress").textContent.includes("已完成"),
      null,
      { timeout: 60000 },
    );
    assert.match(await p.locator("#meta").innerText(), /行情快照 [a-f0-9]{16}/);
    for (const k of ["studio", "native"]) {
      await p.selectOption("#ranking", k === "studio" ? "折算股数仅价格" : "实际股数含股息");
      assert.equal(await p.locator("#scores button").count(), 1);
      console.log(k, "result OK");
      await p.click("#scores button");
      await p.waitForSelector("text=导出单策略报告");
      if (k === "studio")
        assert((await p.locator("#fields").innerText()).includes("成交 1"));
      await p.click("#dismiss");
    }
    console.log("UI OK");
  } catch (e) {
    console.log(e);
    process.exitCode = 1;
  } finally {
    await b?.close();
    s.kill();
  }
});
