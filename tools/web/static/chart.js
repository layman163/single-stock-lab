(() => {
  "use strict";

  const fontFamily = '-apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif';
  const axis = { color: "#677589", fontSize: 11, hideOverlap: true };
  const pointer = {
    type: "line", snap: true, label: { show: false },
    lineStyle: { color: "#526579", width: 1, type: "dashed" }
  };

  // Labels are exchange-local times. Do not parse them in the browser's timezone.
  function timeAxis(dates, first = 0, last = dates.length - 1) {
    const a = dates[first], b = dates[last];
    const intraday = a.length > 10;
    const days = (Date.parse(b.slice(0, 10)) - Date.parse(a.slice(0, 10))) / 86400000;
    const sameYear = a.slice(0, 4) === b.slice(0, 4);
    const months = 12 * (b.slice(0, 4) - a.slice(0, 4)) + (b.slice(5, 7) - a.slice(5, 7));
    const format = stamp => {
      if (intraday && days === 0) return stamp.slice(11, 16);
      if (intraday && days <= 10) return stamp.slice(5, 16).replace("-", "/");
      if (months >= 6) return stamp.slice(0, 7).replace("-", "/");
      return stamp.slice(sameYear ? 5 : 0, 10).replaceAll("-", "/");
    };
    return {
      type: "category", data: dates, axisTick: { show: false },
      axisLine: { lineStyle: { color: "#dce2e8" } }, axisPointer: pointer,
      axisLabel: { ...axis, formatter: format, margin: 10, showMinLabel: true,
        showMaxLabel: true, alignMinLabel: "left", alignMaxLabel: "right" }
    };
  }

  function valueAxis(formatter) {
    return {
      type: "value", scale: true, splitNumber: 5, axisLabel: { ...axis, formatter },
      axisPointer: { show: false },
      splitLine: { lineStyle: { color: "#e2e7ee", type: [3, 4] } }
    };
  }

  // ECharts owns pointer linking and rendering. Mirror the selected bar in the
  // DOM so the same values are available via keyboard and a screen reader.
  function mount(root, title, chart, range, describe, resize) {
    const controller = new AbortController();
    const on = (name, fn) => root.addEventListener(name, fn, { signal: controller.signal });
    root.tabIndex = 0;
    root.setAttribute("role", "slider");
    root.setAttribute("aria-label", title + "，左右方向键逐根查看");
    let cursor;
    function select(i) {
      cursor = i;
      root.setAttribute("aria-valuenow", i);
      root.setAttribute("aria-valuetext", describe(i));
    }
    function reset() {
      const [first, last] = range();
      root.setAttribute("aria-valuemin", first);
      root.setAttribute("aria-valuemax", last);
      select(last);
    }
    function point(i) {
      const [lo, hi] = range();
      i = Math.max(lo, Math.min(i, hi));
      chart.dispatchAction({ type: "showTip", seriesIndex: 0, dataIndex: i });
      select(i);
    }
    chart.on("updateAxisPointer", event => {
      const x = event.axesInfo?.find(a => a.axisDim === "x");
      if (x && x.value !== cursor) select(x.value);
    });
    on("focus", () => { if (root.matches(":focus-visible")) point(cursor); });
    on("blur", () => chart.dispatchAction({ type: "hideTip" }));
    on("keydown", event => {
      const [lo, hi] = range();
      const moves = { ArrowLeft: cursor - 1, ArrowRight: cursor + 1,
        ArrowDown: cursor - 1, ArrowUp: cursor + 1, Home: lo, End: hi };
      if (Object.hasOwn(moves, event.key)) {
        event.preventDefault();
        point(moves[event.key]);
      }
      if (event.key === "Escape") {
        chart.dispatchAction({ type: "hideTip" });
        reset();
      }
    });
    const observer = new ResizeObserver(() => {
      if (!root.clientWidth || !root.clientHeight) return;
      if (chart.getWidth() === root.clientWidth && chart.getHeight() === root.clientHeight) return;
      chart.resize();
      resize?.();
    });
    observer.observe(root);
    reset();
    return {
      reset,
      point,
      dispose() {
        observer.disconnect();
        controller.abort();
        // A dense heatmap may still have a frame queued in the canvas renderer.
        // Invalidate that frame before releasing the renderer.
        chart.clear();
        chart.dispose();
      }
    };
  }

  window.labCharts = { fontFamily, timeAxis, valueAxis, mount };

  window.drawLabChart = (root, { dates, series, mode, initial, unit, timezone }) => {
    const money = mode === "equity", drawdown = mode === "drawdown";
    const title = { equity: "账户权益", return: "累计收益率", drawdown: "回撤" }[mode];
    const lines = series.map(({ values, color, label }) => {
      let peak = initial;
      const data = money ? values : values.map(v => {
        if (drawdown) peak = Math.max(peak, v);
        return 100 * (v / peak - 1);
      });
      return { data, color, label };
    });
    const decimal = new Intl.NumberFormat("en-US", {
      minimumFractionDigits: 2, maximumFractionDigits: 2
    });
    const axisFormat = new Intl.NumberFormat("en-US", {
      notation: "compact", maximumSignificantDigits: 5
    });
    const asValue = v => (money ? unit : "") + decimal.format(Math.abs(v) < .005 ? 0 : v)
      + (money ? "" : "%");
    const stamp = i => dates[i] + (dates[i].length > 10 ? " " + timezone : "");
    const chart = echarts.init(root);
    const tip = document.createElement("div");
    tip.className = "line-tip";
    const head = document.createElement("strong");
    const numbers = lines.map(line => {
      const row = document.createElement("span");
      row.style.setProperty("--color", line.color);
      const name = document.createElement("span"), amount = document.createElement("b");
      name.textContent = line.label;
      name.title = line.label;
      row.append(name, amount);
      tip.append(row);
      return amount;
    });
    tip.prepend(head);
    // If the full list cannot fit over the plot, keep the same readout below
    // it. Tapping another bar then updates the numbers without hiding the lines.
    let below, selected = dates.length - 1;
    function valuesAt(i) {
      head.textContent = stamp(i) + "　" + title;
      numbers.forEach((node, j) => { node.textContent = asValue(lines[j].data[i]); });
      return tip;
    }
    function sizeReadout() {
      const capacity = Math.max(1, Math.floor((root.clientHeight - 48) / 20));
      const columns = Math.ceil(lines.length / capacity);
      below = columns * 175 + 20 > root.clientWidth;
      tip.classList.toggle("below", below);
      tip.style.maxWidth = below ? "none" : Math.max(100, root.clientWidth - 32) + "px";
      tip.style.setProperty("--cols", below ? Math.max(1, Math.floor(root.clientWidth / 175)) : columns);
      if (below) root.after(valuesAt(selected));
      else if (tip.parentNode === root.parentNode) tip.remove();
    }
    function describe(i) {
      selected = i;
      if (below) valuesAt(i);
      return [stamp(i), ...lines.map(l => l.label + " " + asValue(l.data[i]))].join("，");
    }
    sizeReadout();
    chart.setOption({
      animation: false, textStyle: { fontFamily },
      grid: { left: 2, right: 6, top: 11, bottom: 4, containLabel: true },
      xAxis: { ...timeAxis(dates), boundaryGap: false },
      yAxis: { ...valueAxis(v => money ? unit + axisFormat.format(v) : axisFormat.format(v) + "%"),
        ...(drawdown ? { max: 0 } : {}) },
      tooltip: { trigger: "axis", confine: true, transitionDuration: 0, showContent: !below,
        formatter: params => params[0] && !below ? valuesAt(params[0].dataIndex) : "",
        backgroundColor: "rgba(19,31,51,.96)", borderWidth: 0, padding: 10,
        textStyle: { color: "#fff" } },
      series: lines.map(({ label, color, data }) => ({
        type: "line", name: label, data, showSymbol: false, symbol: "circle", symbolSize: 7,
        itemStyle: { color }, lineStyle: { width: lines.length > 8 ? 1.45 : 2 },
        emphasis: { disabled: true }
      }))
    });
    const binding = mount(root, title, chart, () => [0, dates.length - 1], describe, () => {
      const wasBelow = below;
      sizeReadout();
      if (below !== wasBelow) chart.setOption({ tooltip: { showContent: !below } });
    });
    return () => {
      binding.dispose();
      tip.remove();
    };
  };
})();
