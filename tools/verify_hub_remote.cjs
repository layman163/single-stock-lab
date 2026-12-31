// Invoked only by the temporary HTTPS wrapper in test_hub_remote.py.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { origin, cookie, oss, uid } = JSON.parse(
  require("node:fs").readFileSync(0, "utf8"),
);
assert.match(origin, /^https:\/\/127\.0\.0\.1:\d+$/);
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.CHROMIUM || "/usr/bin/chromium",
  });
  try {
    // Allow only this temporary test browser context to use the loopback certificate.
    const ctx = await b.newContext({ ignoreHTTPSErrors: true });
    await ctx.route("**/*", (route) =>
      new URL(route.request().url()).origin === origin
        ? route.continue()
        : route.abort(),
    );
    await ctx.addCookies([
      {
        url: origin + "/",
        name: "__Host-stocklab_session",
        value: cookie.split("=")[1],
        secure: true,
        httpOnly: true,
        sameSite: "Strict",
      },
    ]);
    const p = await ctx.newPage(),
      requests = [];
    p.on("request", (r) => {
      if (r.url() === origin + "/api/hub") requests.push(r.postDataJSON());
    });
    await p.goto(origin + "/strategies");
    await p.waitForFunction(() =>
      document.getElementById("msg").textContent.includes("已同步"),
    );
    assert(await p.locator("#login").isHidden());
    assert.match(await p.innerText("#workerInfo"), /Devsky warm-120 在线/);
    async function open(id) {
      await p.fill("#query", id);
      await p.click(".item button");
      await p.waitForSelector("#editor[open]");
    }
    await open(oss);
    const replay = p.getByText("Studio 回放已保存版本");
    await replay.click();
    await p.waitForSelector("text=Studio 完成");
    assert.equal(requests.filter((r) => r.action === "studio").length, 1);
    await p.click("#dismiss");
    await open(uid);
    p.once("dialog", (d) => d.dismiss());
    await replay.click();
    await p.waitForSelector("text=已取消发送");
    assert.equal(requests.filter((r) => r.action === "studio").length, 1);
    p.once("dialog", (d) => d.accept());
    await replay.click();
    await p.waitForSelector("text=Studio 完成");
    const sent = requests.filter((r) => r.action === "studio");
    assert.equal(sent.length, 2);
    assert.deepEqual(sent[1].remoteConsent, {
      action: "studio",
      target: "Devsky warm-120",
    });
    assert(!("code" in sent[1]));
    console.log("HTTPS session, public replay, private decline and opt-in OK");
  } finally {
    await b.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
