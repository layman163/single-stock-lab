// Exercise the workbench links and isolated Studio runs using only local demo data.
const { chromium } = require("playwright"),
  { spawn } = require("child_process"),
  assert = require("assert/strict");
const s = spawn(
  process.env.PYTHON || "python",
  [
    "-c",
    'import server,tempfile,sys\nif len(sys.argv)>1:\n from release_batch import checked\n checked(sys.argv[1])\nwith tempfile.TemporaryDirectory() as d, server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler) as h:\n h.hub_root=d; print(h.server_port,flush=True); h.serve_forever()',
    ...(process.argv.includes("--manifest") ? [process.argv[process.argv.indexOf("--manifest") + 1]] : []),
  ],
  { env: { ...process.env, PYTHONPATH: ["tools/web", "tools"].join(require("node:path").delimiter) } },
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
    const url = "http://127.0.0.1:" + String(port).trim();
    b = await chromium.launch({
      executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
    });
    const ctx = await b.newContext();
    await ctx.route("**/*", (r) =>
      new URL(r.request().url()).origin === url ? r.continue() : r.abort(),
    );
    const p = await ctx.newPage();
    ctx.on("weberror", (e) => {
      console.error(e.error().message);
      process.exitCode = 1;
    });
    if (process.argv.includes("--partial-ledger")) {
      await p.goto(url + "/studio?source=csv");
      await p.waitForSelector(".CodeMirror");
      const code = `import backtrader as bt
class Flip(bt.Strategy):
    def next(self):
        if len(self)==1: self.sell(size=5)
        if len(self)==2: self.buy(size=14)
`;
      await p.locator(".CodeMirror").first().evaluate((el, text) => el.CodeMirror.setValue(text), code);
      await p.click("#inspect");
      await p.waitForFunction(() => document.querySelector("#entry").value === "Flip");
      await p.selectOption("#source", "csv");
      await p.fill("#cash", "1000");
      await p.fill("#fee", "0.05");
      for (const open of [120, 100]) {
        const csv = ["Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate",
          ...[100,100,open,125].map((v,i) => `AB,2024-03-0${4+i},${v},${v},${v},${v},20,1,0,`)].join("\n");
        await p.setInputFiles("#csv", { name: "flip.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
        const reply = p.waitForResponse(r => r.url().endsWith("/api/studio") && r.request().postDataJSON().action === "run");
        await p.click("#run");
        const response = await reply;
        assert.equal(response.status(), 200);
        const result = await response.json();
        const gap = open === 120;
        assert.deepEqual(result.fills, [[1,-5,100,0.25,"Market"], [2,gap ? 5 : 14,open,gap ? 0.30 : 0.70,"Market"]]);
        assert.equal(result.rejected, Number(gap));
        assert.equal(result.equity.at(-1), gap ? 899.45 : 1224.05);
        await p.waitForFunction(n => document.querySelector("#trades tr:nth-child(2) td:nth-child(3)")?.textContent === String(n), gap ? 5 : 14);
        assert.equal(await p.innerText("#count"), "2");
        assert.match(await p.innerText("#metrics"), gap ? /0\.55/ : /0\.95/);
        assert.equal((await p.innerText("#warn")).includes("1 笔订单被拒绝"), gap);
        console.log(open, result.fills, result.rejected, result.equity.at(-1));
      }
      return;
    }
    await p.goto(url);
    await p.click("#libTab");
    await p.click('[data-cat="开源策略"]');
    await p.waitForSelector('#cards a[href*="opensource="]');
    const data = await (
      await p.request.get(url + "/opensource-strategies.json")
    ).json();
    const research = process.argv.includes("--research");
    const scale = process.argv.includes("--scale");
    const users = process.argv.includes("--users");
    const systems = process.argv.includes("--systems");
    const arg = process.argv.indexOf("--manifest");
    const manifest = arg < 0 ? null : JSON.parse(require("node:fs").readFileSync(process.argv[arg + 1], "utf8"));
    const frameworks = systems
      ? ["quant-100", "minibt"]
      : users
        ? ["Fary Huo", "maverick-mcp", "AI-Strategies-StockMarket"]
        : scale
          ? ["trading-utils", "Gekko-Strategies"]
          : research
            ? ["ai_quant_trade", "py-trade-signal"]
            : ["Gekko", "quantstrat"];
    let selected;
    if (manifest) {
      assert.deepEqual(data.verification, manifest.verification);
      const ids = new Set(manifest.items.map((x) => x.id));
      assert(ids.size && ids.size === manifest.items.length);
      selected = manifest.items.map((x) => {
        const r = data.entries.find((v) => v.id === x.id);
        assert.equal(r.entry, x.entry);
        assert.deepEqual(r.params, x.params);
        assert.equal(require("node:crypto").createHash("sha256").update(r.code).digest("hex"), x.code);
        return r;
      });
    } else {
      selected = data.entries.filter((r) => frameworks.includes(r.framework));
      assert.equal(selected.length, systems ? 27 : scale ? 4 : users || research ? 14 : 9);
    }
    const links = [];
    for (const r of selected) {
      await p.fill("#search", r.entry);
      const anchor = p.locator('#cards a[href*="' + r.id + '"]');
      const u = new URL(await anchor.getAttribute("href"), url);
      assert.equal(u.origin, url);
      assert.equal(u.pathname, "/studio");
      links.push([r,u]);
    }
    const q = p;
    for (const [r,u] of links) {
        await q.goto(u.href);
        await q.waitForFunction(
          (x) => document.querySelector("#entry").value === x,
          r.entry,
        );
        await q.selectOption("#source", "demo");
        await q.click('#range [data-years="0"]');
        const initial = await q.inputValue("#cash");
        const standard = String(data.verification.cash);
        const budgets =
          manifest || systems || users || scale || research
            ? new Set([initial, standard])
            : [standard];
        for (const budget of budgets) {
          await q.fill("#cash", budget);
          const reply = q.waitForResponse(
            (res) =>
              res.url().endsWith("/api/studio") &&
              res.request().postDataJSON().action === "run",
          );
          await q.click("#run");
          const response = await reply;
          if (response.status() !== 200) {
            // Optional evidence only for this local ephemeral demo server.
            const dir = process.env.STOCKLAB_UI_FAILURE_DIR;
            if (dir && manifest) {
              const fs = require("node:fs");
              const root = fs.mkdtempSync(require("node:path").join(dir, "ui-failure-"));
              fs.writeFileSync(require("node:path").join(root, "response.bin"), await response.body(), {mode: 0o600});
              fs.writeFileSync(require("node:path").join(root, "case.json"),
                JSON.stringify({id: r.id, budget, status: response.status()}), {mode: 0o600});
            }
            const failure = await response.json().catch(() => ({}));
            assert.fail(`${r.entry} ${budget}: HTTP ${response.status()} ${String(failure.error || "unknown").slice(0, 200)}`);
          }
          const result = await response.json();
          const sent = response.request().postDataJSON();
          assert.equal(sent.entry, r.entry);
          if (manifest) assert.deepEqual(sent.params, r.params);
          assert.equal(sent.code.trim(), r.code.trim());
          for (const [k, v] of Object.entries({
            ...data.verification,
            cash: Number(budget),
          }))
            assert.equal(sent[k], v, k);
          console.log(r.entry, budget, result.fills.length, result.rejected);
          assert.equal(result.rows.length, 1005);
          if (manifest && budget === "10000") {
            const low = r.note.match(/1万、10万演示及趋势、周期、冲击的成交\/拒单分别为(\d+)\/(\d+)/);
            if (r.framework === "Duckling") assert.ok(low, r.entry);
            if (low) {
              assert.equal(result.fills.length, Number(low[1]));
              assert.equal(result.rejected, Number(low[2]));
            }
          }
          if (budget !== standard) continue;
          assert.equal(result.rejected, r.rejected);
          assert.equal(result.fills.length, r.fills);
        }
        if (manifest) console.log("PASS " + JSON.stringify({id:r.id,budgets:[...budgets],fills:r.fills,rejected:r.rejected}));

    }
    console.log(selected.length, "Chromium OK");
  } catch (e) {
    console.error(e);
    process.exitCode = 1;
  } finally {
    if (b) await b.close();
    s.kill();
  }
});
