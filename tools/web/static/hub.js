"use strict";
const $ = (id) => document.getElementById(id),
  node = (tag, text) => {
    const e = document.createElement(tag);
    if (text != null) e.textContent = text;
    return e;
  };
let credential = "",
  base = [],
  owned = [],
  available = false,
  job = null,
  timer = null;
const chosen = new Map(),
  names = { native: "原生", oss: "开源", private: "私有" },
  labels = {
    annual: "年化超额",
    risk: "风险",
    robustness: "稳定性",
    holdout: "留出",
    stress: "压力",
    reliability: "可靠性",
  };
const status = {
  builtin: "内置",
  configured: "参数已核验",
  validated: "演示已成交",
  no_trades: "演示无成交",
  unverified: "未验证",
};
const fmt = (n) => (n == null ? "—" : n.toFixed(2)),
  pct = (n) => (n == null ? "—" : fmt(100 * n) + "%");
function notice(text) {
  $($("editor").open ? "warning" : "msg").textContent = text;
}
function safe(fn) {
  return async () => {
    notice("");
    try {
      await fn();
    } catch (e) {
      notice(e.message);
    }
  };
}
function button(text, fn) {
  const b = node("button", text);
  b.onclick = safe(fn);
  return b;
}
async function api(action, args = {}) {
  const headers = { "Content-Type": "application/json", "X-StockLab-Hub": "2" };
  if (credential) headers.Authorization = "Bearer " + credential;
  const res = await fetch("/api/hub", {
    method: "POST",
    headers,
    body: JSON.stringify({ ...args, action }),
    cache: "no-store",
    redirect: "error",
  });
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "无法连接");
  return data;
}
function visible() {
  const q = $("query").value.toLowerCase();
  return [...owned, ...base].filter(
    (r) =>
      (!$("source").value || r.origin === $("source").value) &&
      (!$("engine").value || r.engine === $("engine").value) &&
      [r.uid, r.title, r.source, r.hash, ...r.tags]
        .join(" ")
        .toLowerCase()
        .includes(q),
  );
}
const runnable = (r) => r.engine === "native" || available;
function draw() {
  const list = $("list"),
    rows = visible();
  list.replaceChildren();
  $("count").textContent = rows.length + " 条";
  $("selected").textContent = "已选 " + chosen.size;
  for (const r of rows) {
    const line = node("div"),
      c = node("input"),
      d = node("div");
    line.className = "item";
    c.type = "checkbox";
    c.disabled = !runnable(r);
    c.checked = chosen.has(r.uid);
    c.setAttribute("aria-label", r.title);
    c.onchange = () => {
      if (c.checked) chosen.set(r.uid, r.hash);
      else chosen.delete(r.uid);
      $("selected").textContent = "已选 " + chosen.size;
    };
    d.append(
      node("b", r.title),
      node(
        "span",
        [
          names[r.origin],
          r.engine,
          "v" + r.revision,
          r.hash.slice(0, 10),
          runnable(r)
            ? r.lastRun
              ? "上次 " +
                r.lastRun.fills +
                " 笔 / " +
                r.lastRun.errors +
                " 错误"
              : status[r.status]
            : "隔离环境不可用",
          ...r.tags,
        ].join(" · "),
      ),
    );
    line.append(
      c,
      d,
      button("管理", () => openRow(r.uid)),
    );
    list.append(line);
  }
}
function dialog(title, info) {
  $("title").textContent = title;
  $("info").textContent = info;
  $("warning").textContent = "";
  $("fields").replaceChildren();
  if (!$("editor").open) $("editor").showModal();
  return $("fields");
}
function field(parent, text, value, rows = 0) {
  const l = node("label", text),
    input = node(rows ? "textarea" : "input");
  if (rows) input.rows = rows;
  input.value = value;
  l.append(input);
  parent.append(l);
  return input;
}
async function openRow(uid, revision) {
  const { row: r, records } = await api("get", { uid, revision });
  const area = dialog(
    r.title,
    [
      uid,
      "v" + r.revision,
      "代码 " + r.codeHash,
      "版本 " + r.hash,
      r.source,
      r.license,
      r.parent,
    ]
      .filter(Boolean)
      .join(" · "),
  );
  const editable = r.origin === "private" && revision === undefined;
  if (r.revision > 1)
    area.append(button("查看上一版本", () => openRow(uid, r.revision - 1)));
  const title = field(area, "名称", r.title),
    tags = field(area, "标签（逗号分隔）", r.tags.join(", ")),
    params = field(area, "参数 JSON", JSON.stringify(r.params, null, 2), 4);
  let entry, code;
  if (r.engine === "studio") {
    entry = field(area, "入口类", r.entry);
    code = field(area, "源代码", r.code, 10);
  }
  const controls = [title, tags, params, entry, code].filter(Boolean);
  controls.forEach((e) => (e.readOnly = !editable));
  async function save(fork) {
    const data = await api("save", {
      from: uid,
      base: r.hash,
      fork,
      title: fork ? title.value.slice(0, 110) + " 副本" : title.value,
      tags: tags.value
        .split(/[,，]/)
        .map((x) => x.trim())
        .filter(Boolean),
      params: JSON.parse(params.value),
      entry: entry?.value,
      code: code?.value,
    });
    chosen.delete(uid);
    await sync();
    await openRow(data.uid);
  }
  if (r.origin === "native") {
    const stored = JSON.parse(
      localStorage.getItem("single-stock-lab:params:v1:1Day:" + r.rule) ||
        "null",
    );
    if (stored) {
      area.append(node("p", "浏览器日线参数 · " + JSON.stringify(stored)));
      area.append(
        button("按本机参数分叉", async () => {
          if (!confirm("仅复制这些日线参数并保留原始记录？")) return;
          const data = await api("save", {
            from: uid,
            base: r.hash,
            fork: true,
            title: r.title.slice(0, 100) + " 本机参数",
            tags: ["浏览器"],
            params: stored,
          });
          await sync();
          await openRow(data.uid);
        }),
      );
    }
  }
  if (editable) area.append(button("保存新版本", () => save(false)));
  if (!revision) area.append(button("分叉为私有副本", () => save(true)));
  area.append(node("h3", "最近回测记录"));
  for (const x of records)
    area.append(
      button(
        "v" + x.summary.revision + " · " + x.job + " · " + fmt(x.summary.score),
        () => detail(x.job, uid),
      ),
    );
}
function migrate() {
  const lib = JSON.parse(localStorage.getItem("stocklab.studio.v1") || "[]");
  const area = dialog(
    "迁移浏览器策略",
    "选择单个版本并检查代码。原副本和设置保留。不会上传账户配置、CSV 或其他指标文件。依赖外部指标的策略请先合并源码。",
  );
  for (const item of lib.filter((x) => x.kind === "strategy")) {
    for (const v of item.versions) {
      area.append(
        button(item.name + " · v" + v.version, () => {
          const preview = dialog(
            item.name + " · v" + v.version,
            "仅将所示代码、参数、名称与入口发送到当前个人库。请先移除密钥。",
          );
          const code = field(preview, "待导入代码", v.code, 12);
          preview.append(
            node(
              "pre",
              JSON.stringify(
                { entry: v.entry, params: v.params || {} },
                null,
                2,
              ),
            ),
          );
          async function upload(fork) {
            if (
              /from\s+stocklab\.custom|import\s+stocklab\.custom/.test(
                code.value,
              )
            )
              throw Error("请先合并自定义指标，避免上传无关模块。");
            if (
              /-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|access[_-]?token|secret)\s*["']?\s*[:=]\s*["'][^"']+["']/i.test(
                code.value + JSON.stringify(v.params || {}),
              )
            )
              throw Error("检测到疑似凭证，请先移除后再导入。");
            if (!confirm("已确认无密钥，上传这个版本并保留浏览器原件？"))
              return;
            const data = await api("save", {
              confirmed: true,
              legacy: String(item.id),
              title: item.name,
              entry: v.entry,
              params: v.params || {},
              code: code.value,
              tags: ["浏览器 v" + v.version],
              fork,
            });
            await sync();
            await openRow(data.uid);
          }
          preview.append(
            button("确认导入", () => upload(false)),
            button("另存副本", () => upload(true)),
          );
        }),
      );
    }
  }
  if (!area.children.length)
    area.append(node("p", "本浏览器没有可迁移的策略。"));
}
async function historyList() {
  const data = await api("history");
  $("history").replaceChildren(
    ...data.jobs.map(
      (j) =>
        new Option(
          new Date(j.created * 1000).toLocaleString() +
            " · " +
            j.id.slice(0, 8),
          j.id,
        ),
    ),
  );
}
async function sync() {
  const data = await api("library");
  owned = data.rows;
  for (const row of owned)
    if (chosen.has(row.uid) && chosen.get(row.uid) !== row.hash)
      chosen.delete(row.uid);
  $("login").hidden = true;
  draw();
  await historyList();
  $("msg").textContent = "已同步 " + owned.length + " 条私有策略";
}
function display() {
  if (!job) return;
  const body = $("scores");
  body.replaceChildren();
  const rows = job.summaries.filter(
    (s) =>
      s.engine === $("ranking").value &&
      s.fills >= +$("minTrades").value &&
      (!$("eligible").checked || s.eligible) &&
      ($("floor").value === "" ||
        (s.annual_excess != null &&
          100 * s.annual_excess >= +$("floor").value)) &&
      (s.worst_dd == null || -100 * s.worst_dd <= +$("maxDD").value),
  );
  rows.sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
  for (const s of rows) {
    const tr = node("tr"),
      td = node("td");
    td.append(
      button(s.title + " · v" + s.revision, () => detail(job.id, s.uid)),
    );
    tr.append(td);
    for (const x of [
      fmt(s.score),
      pct(s.annual),
      pct(s.benchmark_annual),
      pct(s.annual_excess),
      pct(s.worst_dd),
      fmt(s.sortino),
      fmt(s.calmar),
      s.unrecovered ? "尚未恢复" : fmt(s.recovery_sessions),
      pct(s.holdout_excess),
      pct(s.rolling_win_rate),
      pct(s.rolling_dispersion),
      pct(s.cost_delta),
      s.fills,
      s.rejected,
      s.errors,
    ])
      tr.append(node("td", x));
    body.append(tr);
  }
  if (!rows.length) {
    const tr = node("tr");
    tr.append(node("td", "无匹配结果"));
    body.append(tr);
  }
}
async function detail(id, uid) {
  const report = await api("detail", { id, uid }),
    s = report.summaries[0];
  const area = dialog(
    s.title,
    uid + " · " + s.hash + " · 评分 " + report.methodology.version,
  );
  area.append(
    node(
      "p",
      "维度得分 · " +
        (s.dimensions
          ? Object.entries(s.dimensions)
              .map(([k, v]) => labels[k] + " " + fmt(v))
              .join(" / ")
          : "不满足评分条件"),
    ),
  );
  for (const r of report.rows) {
    const m = r.metrics;
    area.append(
      node(
        "h3",
        [
          r.symbol,
          r.window_title,
          { base: "基础", cost: "高手续费", lag: "延迟一天" }[r.scenario],
        ].join(" · "),
      ),
    );
    if (!m) {
      area.append(node("p", r.error));
      continue;
    }
    area.append(
      node(
        "p",
        "收益 " +
          pct(m.ret) +
          " · 超额 " +
          pct(r.excess) +
          " · 最大回撤 " +
          pct(m.dd) +
          " · 最长水下 " +
          (m.max_underwater ?? "—") +
          " 日 · 成交 " +
          m.fills +
          " · 换手 " +
          fmt(m.turnover),
      ),
    );
    for (const [k, v] of Object.entries(m.regimes || {}))
      area.append(
        node(
          "span",
          { up: "上涨", flat: "横盘", down: "下跌" }[k] +
            " " +
            v.sessions +
            " 日，日均超额 " +
            pct(v.mean_daily_excess) +
            "　",
        ),
      );
  }
  area.append(
    button("导出单策略报告", () => {
      const a = node("a");
      a.download = "report-" + id + ".json";
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(report)], { type: "application/json" }),
      );
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    }),
  );
}
let generation = 0;
async function poll(id) {
  clearTimeout(timer);
  const seq = ++generation;
  const next = await api("status", { id });
  if (seq !== generation) return;
  if (job?.id !== id && next.summaries.length)
    $("ranking").value = next.summaries[0].engine;
  if (!job?.summaries.length && next.summaries.length)
    $("ranking").value = next.summaries[0].engine;
  job = next;
  const active = job.state === "running",
    cfg = job.config;
  $("progress").textContent =
    {
      running: "运行中",
      paused: "已暂停",
      complete: "已完成",
      failed: "中断，请检查版本或行情是否变更",
    }[job.state] +
    " · " +
    job.summaries.length +
    " / " +
    job.total;
  $("bar").max = job.total;
  $("bar").value = job.summaries.length;
  $("cancel").disabled = !active;
  $("resume").disabled = active || job.state === "complete";
  $("run").disabled = active;
  $("results").hidden = false;
  $("meta").textContent =
    "V" +
    cfg.version +
    " · " +
    cfg.start +
    " — " +
    cfg.end +
    " · " +
    (cfg.source === "demo" ? "合成演示" : cfg.symbols.join(", ")) +
    " · " +
    Object.entries(cfg.weights)
      .map(([k, v]) => labels[k] + v + "%")
      .join(" / ");
  display();
  if (active)
    timer = setTimeout(
      safe(() => poll(id)),
      1600,
    );
  else if (job.state === "complete") await sync();
}
$("connect").onclick = safe(async () => {
  credential = $("token").value;
  $("token").value = "";
  await sync();
});
$("sync").onclick = safe(sync);
$("migrate").onclick = safe(migrate);
$("dismiss").onclick = () => $("editor").close();
$("market").onchange = () =>
  ($("tickers").hidden = $("market").value !== "ticker");
$("all").onclick = () => {
  for (const r of visible()) if (runnable(r)) chosen.set(r.uid, r.hash);
  draw();
};
$("clear").onclick = () => {
  chosen.clear();
  draw();
};
for (const id of ["source", "engine", "query"]) $(id).oninput = draw;
for (const id of ["ranking", "eligible", "minTrades", "maxDD", "floor"])
  $(id).oninput = display;
$("run").onclick = safe(async () => {
  if (!chosen.size) throw Error("请先选择策略。");
  const data = await api("start", {
    selection: [...chosen].map(([uid, hash]) => ({ uid, hash })),
    source: $("market").value,
    symbols: $("symbols")
      .value.split(/[,，\s]+/)
      .filter(Boolean),
    start: $("start").value,
    split: $("split").value,
    end: $("end").value,
    capital: +$("capital").value,
    stake: +$("stake").value,
    rolling: $("rolling").checked,
    weights: Object.fromEntries(
      Object.keys(labels).map((k) => [k, +$("w-" + k).value]),
    ),
  });
  await historyList();
  await poll(data.id);
});
for (const action of ["cancel", "resume"])
  $(action).onclick = safe(async () => {
    const id = job.id;
    await api(action, { id });
    await poll(id);
  });
$("load").onclick = safe(() => poll($("history").value));
safe(async () => {
  const data = await api("public");
  base = data.rows;
  available = data.worker;
  draw();
  for (const [k, v] of Object.entries(data.weights)) {
    const w = field($("weights"), labels[k], v);
    w.type = "number";
    w.id = "w-" + k;
  }
  try {
    await sync();
  } catch {
    notice("公开目录只读。连接个人库后可分叉、迁移并评判。");
  }
})();
