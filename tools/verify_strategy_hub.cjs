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
      'import server,tempfile\nwith tempfile.TemporaryDirectory() as d,server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler) as h:\n h.hub_root=d;print(h.server_port,flush=True);h.serve_forever()\n',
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
s.stdout.once("data", async (port) => {
  let b;
  try {
    b = await chromium.launch({
      executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
      headless: true,
    });
    const url = "http://127.0.0.1:" + String(port).trim() + "/strategies";
    async function connect() {
      const p = await b.newPage();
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
                code: "import backtrader as bt\nclass Buy(bt.Strategy):\n    def next(self):\n        if not self.position:\n            self.buy()",
              },
            ],
          },
        ]),
      ),
    );
    await p.click("#migrate");
    await p.click("#fields button");
    p.once("dialog", (d) => d.dismiss());
    await p.getByText("确认导入").click();
    await p.waitForTimeout(200);
    assert(await p.locator("#editor").isVisible());
    p.once("dialog", (d) => d.accept());
    await p.getByText("确认导入").click();
    await p.waitForSelector("text=保存新版本");
    await p.click("#dismiss");
    assert(
      await p.evaluate(() => !!localStorage.getItem("stocklab.studio.v1")),
    );
    console.log("migration OK");
    await p.fill("#query", "");
    await p.selectOption("#source", "private");
    await p.click("#all");
    await p.click("#run");
    await p.click("#cancel");
    await p.waitForFunction(() =>
      document.querySelector("#progress").textContent.includes("已暂停"),
    );
    await p.click("#resume");
    await p.waitForFunction(
      () => document.querySelector("#progress").textContent.includes("已完成"),
      null,
      { timeout: 60000 },
    );
    for (const k of ["studio", "native"]) {
      await p.selectOption("#ranking", k);
      assert.equal(await p.locator("#scores button").count(), 1);
      console.log(k, "result OK");
      await p.click("#scores button");
      await p.waitForSelector("text=导出单策略报告");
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
