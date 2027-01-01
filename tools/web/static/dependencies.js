"use strict";
// Names come from the isolated Studio AST inspector. Never enumerate library code into a request.
window.StockLabDependencies = {
  resolve(names, library, frozen) {
    const modules = Object.create(null),
      versions = Object.create(null);
    for (const name of new Set(names)) {
      if (frozen) {
        if (
          !Object.hasOwn(frozen.modules, name) ||
          typeof frozen.modules[name] !== "string"
        )
          throw Error("保存的指标快照缺失 " + name);
        modules[name] = frozen.modules[name];
        const revision = frozen.versions?.[name];
        versions[name] = Number.isSafeInteger(revision) ? revision : null;
        continue;
      }
      const matches = library.filter(
        (x) => x.kind === "indicator" && x.name === name,
      );
      if (matches.length !== 1)
        throw Error("缺少指标或存在同名冲突，请先核对 " + name);
      const v = matches[0].versions?.[0];
      if (!v?.code) throw Error("缺少指标代码 " + name);
      modules[name] = v.code;
      versions[name] = Number.isSafeInteger(v.version) ? v.version : null;
    }
    return { modules, versions };
  },
  async inspect(code) {
    const res = await fetch("/api/studio", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-StockLab-Studio": "1" },
      body: JSON.stringify({ action: "inspect", code }),
    });
    const data = await res.json();
    if (!res.ok) throw Error(data.error || "解析自定义指标失败。");
    return data.custom;
  },
};

// Display corrections only. Preserve catalog evidence and frozen execution versions.
window.stockLabLedgerNote = function (row) {
  if (row.id === "99d6c54687edb6a3" && row.fills === 308) {
    return "10万演示历史验收值 308 笔（第35批旧账本）。修复版 309 笔，拒单仍为 160 次。补列 2024-04-15 平空 625 股，费用已扣，不重复扣费。以下为历史验收记录。" + row.note;
  }
  if (row.framework === "Finlib") {
    return row.note.replace("空翻多时若跳空可能仅平空、开多被拒，成交列表可能漏记平空。",
      "第38批数据为旧账本历史验收值。空翻多遇跳空可能仅平空、开多被拒。修复版已记录该平空成交，费用只扣一次。");
  }
  return row.note;
};

// Current reports declare an accounting profile. Never infer it from origin or engine.
window.stockLabScoreView = function (select, heading) {
  const previous = select.cloneNode(true), title = heading.textContent;
  let historical = false;
  return {
    update(rows, legacy, reset = true) {
      historical = legacy;
      if (legacy) {
        select.replaceChildren(...previous.cloneNode(true).children);
        select.options[0].disabled = true;
        select.value = rows[0]?.engine || "native";
        select.setAttribute("aria-label", previous.getAttribute("aria-label"));
        heading.textContent = title;
        return;
      }
      const keep = reset ? "" : select.value;
      const bases = [...new Set(rows.map(s => s.basis).filter(Boolean))].sort();
      select.setAttribute("aria-label", "筛选记账口径");
      select.replaceChildren(new Option("全部口径 · 探索性评分", ""),
        ...bases.map(b => new Option(b, b)));
      select.value = bases.includes(keep) ? keep : "";
    },
    matches(s) {
      return !select.value || (historical ? s.engine : s.basis) === select.value;
    },
    // Input is already sorted by score. Assign equal scores equal places.
    places(rows) {
      const places = new Map();
      if (historical) return places;
      heading.textContent = select.value ? "同口径排名 · " + select.value
        : "探索性评分 · 选择同一记账口径后查看名次";
      if (!select.value) return places;
      let count = 0, place = 0, last;
      for (const s of rows) {
        if (!s.eligible || !Number.isFinite(s.score)) continue;
        count++;
        if (s.score !== last) place = count;
        last = s.score;
        places.set(s, "第 " + place + " 名");
      }
      return places;
    },
  };
};
