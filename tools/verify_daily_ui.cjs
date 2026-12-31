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
      assert.equal(selected.length, systems ? 22 : scale ? 4 : users || research ? 14 : 9);
    }
    for (const r of selected) {
      await p.fill("#search", r.entry);
      const anchor = p.locator('#cards a[href*="' + r.id + '"]');
      const u = new URL(await anchor.getAttribute("href"), url);
      assert.equal(u.origin, url);
      assert.equal(u.pathname, "/studio");
      const q = await ctx.newPage();
      try {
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
          assert.equal(response.status(), 200);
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
          if (budget !== standard) continue;
          assert.equal(result.rejected, r.rejected);
          assert.equal(result.fills.length, r.fills);
        }
        if (manifest) console.log("PASS " + JSON.stringify({id:r.id,budgets:[...budgets],fills:r.fills,rejected:r.rejected}));
      } finally {
        await q.close();
      }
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
