"use strict";
const $ = (id) => document.getElementById(id),
  node = (tag, text) => {
    const e = document.createElement(tag);
    if (text != null) e.textContent = text;
    return e;
  };
let credential = "",
  selectionLimit = null,
  base = [],
  owned = [],
  available = false,
  remote = {},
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
  builtin: "待本批核验",
  configured: "待本批核验",
  validated: "演示已成交",
  no_trades: "演示无成交",
  unverified: "待本批核验",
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
function updateWorker(data) {
  available = data.worker;
  remote = data.remote;
  $("workerInfo").textContent = remote.target
    ? "开源原版 · " +
      remote.target +
      (remote.online ? " 在线" : " 离线，请稍后同步") +
      (remote.privateEnabled
        ? "。私有 Python 仅在逐次确认后发送。"
        : "。私有 Python 远端执行已关闭。")
    : available
      ? "Studio · 本地隔离"
      : "Studio 隔离器不可用";
}
function authorize(action, args) {
  if (!remote.target) return;
  const inspect =
    action === "imports" ||
    (action === "save" &&
      (Object.keys(args.modules || {}).length ||
        args.code?.includes("stocklab")));
  const needsConsent =
    inspect ||
    (action === "replay" && owned.some(r => r.uid === args.uid && r.capabilities.isolated)) ||
    (action === "start" &&
      args.selection.some((x) =>
        owned.some((r) => r.uid === x.uid && r.capabilities.isolated),
      )) ||
    (action === "resume" && job.config.privateRemote);
  if (!needsConsent) return;
  if (!remote.privateEnabled || !remote.online)
    throw Error("私有远端执行未开启或离线。");
  const data = inspect
    ? "私有策略源码用于解析依赖"
    : "已保存的私有源码、已冻结的引用指标、参数及行情用于本次回测（含压力和前缀计算）";
  if (
    !confirm(
      "仅此次允许向 " + remote.target + " 发送" + data + "？请先确认不含密钥。",
    )
  )
    throw Error("已取消发送。");
  args.remoteConsent = { action, target: remote.target };
}
async function api(action, args = {}, unchanged = false) {
  if (!unchanged) authorize(action, args);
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
  ).sort((a,b) => a.title.localeCompare(b.title, "zh-CN"));
}
function blocked(r) {
  const c = r.capabilities;
  if (c.stale) return "旧执行器版本，请核对后另存";
  if (c.isolated && !available) return "隔离环境不可用";
  if (c.isolated && c.editable && remote.target && !remote.privateEnabled)
    return "私有远端执行未开启";
  return "";
}
const runnable = r => !blocked(r);
function selectionCount() {
  const suffix = selectionLimit ? " / " + selectionLimit : "";
  $("selected").textContent = "已选 " + chosen.size + suffix;
}
function draw() {
  const list = $("list"),
    rows = visible();
  list.replaceChildren();
  $("count").textContent = rows.length + " 条";
  selectionCount();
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
      selectionCount();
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
            : blocked(r),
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
  const risk = r.notice && window.stockLabLedgerNote(r.notice);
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
  const caps = r.capabilities;
  area.append(node("p", [caps.accounting, caps.requiresIndex ? "需要大盘行情。" : "",
    caps.diagnostics.includes("lag") ? "延迟仅作诊断。" : "不支持延迟诊断。",
    "评分前核验基础场景的权益和成交前缀。", blocked(r)].join(" ")));
  if (risk) {
    const notice = node("p", risk);
    notice.className = "oss-risk";
    notice.setAttribute("role", "note");
    area.append(notice);
  }
  $("editor").scrollTop = 0;
  const editable = caps.editable && revision === undefined;
  if (r.revision > 1)
    area.append(button("查看上一版本", () => openRow(uid, r.revision - 1)));
  const title = field(area, "名称", r.title),
    tags = field(area, "标签（逗号分隔）", r.tags.join(", ")),
    params = field(area, "参数 JSON", JSON.stringify(r.params, null, 2), 4);
  let entry, code;
  if (caps.sourceEditor) {
    entry = field(area, "入口类", r.entry);
    code = field(area, "源代码", r.code, 10);
  }
  const controls = [title, tags, params, entry, code].filter(Boolean);
  controls.forEach((e) => (e.readOnly = !editable));
  if (caps.sourceEditor) {
    if (r.legacyDependencies === "unknown")
      area.append(
        node("p", "原历史依赖未知 · 本次快照来源 " + r.snapshotOrigin),
      );
    area.append(node("pre", JSON.stringify(r.dependencies || {}, null, 2)));
    if (editable)
      area.append(
        button("从浏览器更新依赖并另存新版本", () => save(false, true)),
      );
  }
  const output = node("p");
  const replay = button("回放已保存版本", async () => {
    output.textContent = "";
    const result = await api("replay", {
      uid, revision: r.revision, hash: r.hash,
      capital: +$("capital").value, stake: +$("stake").value,
    });
    output.textContent = "演示完成 · " + result.capital + " 初资 · " +
      result.bars + " 根 · " + result.fills + " 笔成交 · " +
      result.rejected + " 次拒单 · 期末权益 " + fmt(result.endEquity) +
      " · " + result.hash;
  });
  replay.disabled = !runnable(r);
  area.append(replay, node("small", "合成日线 · 使用评判面板资金和默认股数 · 单边费率 0.05%"), output);
  async function save(fork, refresh = false) {
    const body = code?.value;
    if (body) noSecrets(body + params.value);
    const deps = refresh ? await snapshot(body, localRecords()) : {};
    if (!deps) return;
    const data = await api(
      "save",
      {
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
        code: body,
        ...deps,
      },
      !refresh && body === r.code,
    );
    if (!fork) chosen.delete(uid);
    await sync();
    await openRow(data.uid);
  }
  if (r.rule && !caps.editable) {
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
function noSecrets(value) {
  if (
    /-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|access[_-]?token|secret)\s*["']?\s*[:=]\s*["'][^"']+["']/i.test(
      value,
    )
  )
    throw Error("检测到疑似凭证，请先移除。");
}
function localRecords() {
  const records = JSON.parse(
    localStorage.getItem("stocklab.studio.v1") || "[]",
  );
  if (!Array.isArray(records)) throw Error("浏览器库格式异常");
  return records;
}
function exportRecords(lib) {
  const records = lib
    .filter((x) => ["indicator", "strategy"].includes(x.kind))
    .map((x) => ({
      kind: x.kind,
      id: x.id,
      name: x.name,
      versions: x.versions.map((v) => ({
        version: v.version,
        code: v.code,
        params: v.params,
        entry: v.entry,
        sourceUrl: v.sourceUrl,
        frozen: v.frozen,
      })),
    }));
  for (const record of records)
    for (const v of record.versions) {
      noSecrets(v.code);
      for (const mod of Object.values(v.frozen?.modules || {})) noSecrets(mod);
    }
  const text = JSON.stringify({
    schema: "stocklab-transfer-1",
    origin: location.origin,
    records,
  });
  noSecrets(text);
  if (
    !confirm(
      "下载含所有策略和指标源码的私有文件？仅保存在可信设备，切勿公开分享。",
    )
  )
    return;
  const a = node("a");
  a.download = "stocklab-private-transfer.json";
  a.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
async function snapshot(code, lib, frozen) {
  const { names } = code.includes("stocklab")
    ? await api("imports", { code })
    : { names: [] };
  const { modules, versions } = StockLabDependencies.resolve(
    names,
    lib,
    frozen,
  );
  const review = [];
  for (const [name, source] of Object.entries(modules)) {
    noSecrets(source);
    const hash = Array.from(
      new Uint8Array(
        await crypto.subtle.digest("SHA-256", new TextEncoder().encode(source)),
      ),
      (b) => b.toString(16).padStart(2, "0"),
    ).join("");
    review.push(name + " · v" + (versions[name] ?? "未知") + " · " + hash);
  }
  if (
    review.length &&
    !confirm(
      "原历史依赖未知。仅上传当前解析出的指标并冻结以下版本？\n" +
        review.join("\n"),
    )
  )
    return null;
  return { modules, moduleVersions: versions };
}
function migrate(lib = localRecords(), origin = location.origin) {
  if (
    lib.some(
      (x) =>
        !x ||
        typeof x.name !== "string" ||
        !Array.isArray(x.versions) ||
        x.versions.some(
          (v) =>
            !v ||
            typeof v.code !== "string" ||
            (x.kind === "strategy" &&
              (typeof x.id !== "string" || typeof v.entry !== "string")),
        ),
    )
  )
    throw Error("请核对浏览器库或迁移文件格式。");
  const strategies = lib.filter((x) => x.kind === "strategy"),
    indicators = lib.filter((x) => x.kind === "indicator");
  const area = dialog(
    "迁移浏览器策略",
    "当前浏览器 " +
      location.origin +
      " · 来源 " +
      origin +
      " · " +
      strategies.length +
      " 条策略 / " +
      indicators.length +
      " 个指标。只能读取当前域名、端口和浏览器配置。其他来源请主动导出再导入。原件保留，历史依赖未知，按迁移时的指标版本冻结。",
  );
  const uploader = node("input");
  uploader.type = "file";
  uploader.accept = ".json";
  uploader.setAttribute("aria-label", "选择迁移文件");
  uploader.onchange = safe(async () => {
    const file = uploader.files[0];
    if (!file) return;
    if (file.size > 16 * 1024 * 1024) throw Error("迁移文件上限为 16 MiB。");
    const bundle = JSON.parse(await file.text());
    if (
      bundle.schema !== "stocklab-transfer-1" ||
      !Array.isArray(bundle.records) ||
      typeof bundle.origin !== "string"
    )
      throw Error("迁移文件格式不正确。");
    migrate(bundle.records, bundle.origin);
  });
  area.append(
    button("导出本浏览器私有文件", () => exportRecords(localRecords())),
    uploader,
  );
  if (!strategies.length)
    area.append(
      node("p", "此来源未发现策略，其他设备或浏览器可能仍有历史记录。"),
    );
  for (const item of strategies)
    for (const v of item.versions) {
      area.append(
        button(item.name + " · v" + v.version, () => {
          const preview = dialog(
            item.name + " · v" + v.version,
            "来源 " +
              origin +
              "。需要解析自定义指标时会先向隔离工作进程发送策略正文。只上传实际引用的指标，不迁移账户、CSV 或回测设置。",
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
            const body = code.value;
            noSecrets(body + JSON.stringify(v.params || {}));
            if (!confirm("已确认无密钥，解析并上传此版本？浏览器原件保留。"))
              return;
            const deps = await snapshot(
              body,
              lib,
              body === v.code ? v.frozen : null,
            );
            if (!deps) return;
            const data = await api("save", {
              confirmed: true,
              legacy: String(item.id),
              title: item.name,
              entry: v.entry,
              params: v.params || {},
              code: body,
              tags: ["浏览器 v" + v.version],
              fork,
              ...deps,
              snapshotOrigin: origin,
              sourceUrl:
                typeof v.sourceUrl === "string" &&
                v.sourceUrl.startsWith("https://github.com/")
                  ? v.sourceUrl
                  : undefined,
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
  updateWorker(data);
  owned = data.rows;
  for (const row of base) row.lastRun = data.publicRuns?.[row.uid];
  for (const row of owned)
    if (chosen.has(row.uid) && chosen.get(row.uid) !== row.hash)
      chosen.delete(row.uid);
  $("login").hidden = true;
  draw();
  await historyList();
  $("msg").textContent = "已同步 " + owned.length + " 条私有策略";
}
const scoreView = window.stockLabScoreView($("ranking"), $("scoreHeading"));
function display() {
  if (!job) return;
  const body = $("scores");
  body.replaceChildren();
  const rows = job.summaries.filter(
    (s) =>
      scoreView.matches(s) &&
      s.fills >= +$("minTrades").value &&
      (!$("eligible").checked || s.eligible) &&
      ($("floor").value === "" ||
        (s.annual_excess != null &&
          100 * s.annual_excess >= +$("floor").value)) &&
      (s.worst_dd == null || -100 * s.worst_dd <= +$("maxDD").value),
  );
  rows.sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
  const places = scoreView.places(rows);
  for (const s of rows) {
    const tr = node("tr"),
      td = node("td");
    td.append(
      button(s.title + " · v" + s.revision, () => detail(job.id, s.uid)),
      node("small", " " + (s.basis || s.engine) + (places.has(s) ? " · " + places.get(s) : "") + (s.prefix_failures ? " · 前缀异常" : "")),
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
  if (report.methodology.accounting) {
    area.append(node("p", report.methodology.accounting[s.engine] +
      " 共同基准为次开整股买入持有，仅价格收益。前缀一致 " +
      (s.prefix_checks - s.prefix_failures) + "/" + s.prefix_checks +
      "。延迟诊断不参与评分，诊断错误 " + s.diagnostic_errors + " 项。"));
  }
  if (s.invalid_baselines)
    area.append(node("p", s.invalid_baselines + " 个情景缺少有效买入持有基准，不参与排名。"));
  if (s.reliability_sample) {
    const x = s.reliability_sample;
    area.append(node("p", "可靠性仅统计研究段与留出段的基础情景，共 " + x.completed +
      " 项，其中 " + x.no_fill + " 项无成交，拒单 " + x.rejected + " 笔。"));
  }
  window.stockLabDiagnostics(area, report, report.rows);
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
  const legacy = !next.unifiedRanking;
  if (!legacy || job?.id !== id)
    scoreView.update(next.summaries, legacy, job?.id !== id);
  job = next;
  const active = job.state === "running",
    cfg = job.config;
  $("progress").textContent =
    {
      running: "运行中",
      paused: "已暂停",
      offline: "隔离器不可用，重新同步后可恢复",
      complete: "已完成",
      failed: cfg.coverageIssue || (cfg.inputVersion && !cfg.inputSha256
        ? "行情预检未完成，请检查区间、基准覆盖或存储空间后重试"
        : "中断，请检查策略版本或行情快照完整性"),
    }[job.state] +
    " · " +
    job.summaries.length +
    " / " +
    job.total;
  $("bar").max = job.total;
  $("bar").value = job.summaries.length;
  $("cancel").disabled = !active;
  $("resume").disabled = active || job.state === "complete" || !next.compatible;
  $("run").disabled = active;
  $("results").hidden = false;
  $("meta").textContent =
    (cfg.executor || "原生") +
    " · V" +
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
  $("meta").textContent += cfg.inputSha256
    ? " · 行情快照 " + cfg.inputSha256.slice(0, 16)
    : cfg.inputVersion
      ? " · 行情尚未冻结"
      : " · 旧任务无完整行情快照，仅可查看原结果";
  if (legacy) $("meta").textContent += " · 历史口径，按原引擎分开查看";
  if (!next.compatible && job.state !== "complete")
    $("meta").textContent += " · 版本不兼容，结果只读，请新建任务";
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
  if (selectionLimit && chosen.size > selectionLimit)
    throw Error(
      `已选 ${chosen.size} 条，单批上限 ${selectionLimit} 条。请缩小选择范围。`,
    );
  const probes = {};
  if ($("slipBp").value) probes.slippage = +$("slipBp").value;
  if ($("probeName").value || $("probeValue").value) {
    if (!$("probeName").value.trim() || !$("probeValue").value) throw Error("请填写参数名和扰动值。");
    probes.sensitivity = [$("probeName").value.trim(), +$("probeValue").value];
  }
  const data = await api("start", {
    ...(Object.keys(probes).length ? {probes} : {}),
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
  selectionLimit = data.selectionLimit;
  $("limit").textContent = selectionLimit;
  base = data.rows;
  updateWorker(data);
  $("login").hidden = !data.localLogin;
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
