// Invoked by verify_capacity.py against its authenticated, temporary loopback hub.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");

async function exercise(browser) {
  const { port, token, count, limit } = JSON.parse(readFileSync(0, "utf8"));
  const p = await browser.newPage();
  const origin = "http://127.0.0.1:" + port;
  await p.route("**/*", (route) =>
    new URL(route.request().url()).origin === origin
      ? route.continue()
      : route.abort(),
  );
  p.setDefaultTimeout(540000);
  let requests = 0, submitted, job, started, near;
  p.on("request", (r) => {
    if (r.method() !== "POST") return;
    const body = r.postDataJSON();
    if (body.action === "start") {
      requests++;
      submitted = body;
      console.log("start bytes", Buffer.byteLength(r.postData()));
    }
    if (body.action === "status") started = performance.now();
  });
  await p.goto(origin + "/strategies");
  await p.waitForFunction(() => document.querySelector("#msg").textContent.includes("只读"));
  await p.fill("#token", token);
  await p.click("#connect");
  await p.waitForSelector("#login", { state: "hidden" });
  async function all(n) {
    await p.click("#all");
    assert.equal(await p.locator("#list input:checked").count(), n);
    assert.equal(await p.innerText("#selected"), "已选 " + n + " / " + limit);
  }
  await all(count);
  await p.selectOption("#market","ticker");
  await p.fill("#symbols", "AAA BBB CCC DDD EEE FFF GGG HHH III JJJ");
  await p.fill("#start","2005-01-01");
  await p.check("#rolling");
  const t = performance.now();
  await p.click("#run");
  await p.waitForFunction(n => document.querySelector("#bar").max === n, count);
  console.log("submit to first status ms", Math.round(performance.now()-t));
  assert.equal(submitted.selection.length,count);
  assert.equal(new Set(submitted.selection.map(s => s.uid)).size,count);
  assert.deepEqual([...new Set(submitted.selection.map(s => s.uid.split(":")[0]))].sort(),["native","oss","private"]);
  job = await p.inputValue("#history");
  await p.waitForFunction(() => document.querySelector("#bar").value === 20);
  await p.click("#cancel");
  await p.waitForFunction(() => document.querySelector("#progress").textContent.includes("已暂停"));
  assert.equal(await p.inputValue("#history"),job);
  await p.click("#resume");
  await p.waitForFunction(n => document.querySelector("#bar").value === n-1,count);
  near = performance.now()-started;
  console.log("near-final status request to DOM ms", Math.round(near));
  await p.waitForFunction(() => document.querySelector("#progress").textContent.includes("已完成"));
  assert.equal(await p.inputValue("#history"),job);
  assert.equal(await p.locator("#bar").evaluate(e=>e.value),count);
  console.log("elapsed through pause and resume ms",Math.round(performance.now()-t));
  await p.waitForFunction(n => document.querySelectorAll("#list input").length===n,limit+1);
  await all(limit+1);
  await p.click("#run");
  await p.waitForFunction(() => document.querySelector("#msg").textContent.includes("单批上限"));
  assert.equal(requests,1);
  const tooMany = await p.evaluate(async ({token,submitted})=>{
    const selection=[...chosen].map(([uid,hash])=>({uid,hash}));
    const r=await fetch("/api/hub",{method:"POST",headers:{"Content-Type":"application/json","X-StockLab-Hub":"2",Authorization:"Bearer "+token},body:JSON.stringify({...submitted,selection})});
    return [r.status,(await r.json()).error];
  },{token,submitted});
  assert.deepEqual(tooMany,[400,await p.innerText("#msg")]);
  console.log("overflow",tooMany);
}
(async()=>{
  const b=await chromium.launch({executablePath:process.env.CHROMIUM||"/usr/bin/chromium"});
  try{await exercise(b);}finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
