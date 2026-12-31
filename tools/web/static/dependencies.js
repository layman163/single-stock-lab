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
