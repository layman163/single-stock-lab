(() => {
  "use strict";
  const { fontFamily, mount, timeAxis, valueAxis } = window.labCharts;
  const BUY = ["#9be0cf", "#6bccb4", "#3ab29b", "#159780", "#087968"];
  const SELL = ["#ffc3ba", "#ff9f94", "#f78077", "#e45c5e", "#c43d50"];
  const UNAVAILABLE = -6, ROW = 26, FOOT = 68;
  const colors = ["#fafbfd", ...SELL.slice().reverse(), "#e8edf3", ...BUY];
  const pieces = colors.map((color, i) => ({ value: i + UNAVAILABLE, color }));
  const maxBars = 1500;

  // The strategies issue directions, not probabilities. Preserve the side on
  // this close; use only this bar and up to four earlier bars for saturation.
  function strength(codes, i) {
    const side = codes[i];
    if (side === ".") return UNAVAILABLE;
    if (side === "0") return 0;
    let count = 1;
    for (let k = Math.max(0, i - 4); k < i; k++) if (codes[k] === side) count++;
    return side === "+" ? count : -count;
  }

  function compare(a, b, first, last, byStrength) {
    const x = [], y = [];
    let same = 0, opposite = 0;
    for (let i = first; i <= last; i++) {
      if (a[i] === "." || b[i] === ".") continue;
      const left = strength(a, i), right = strength(b, i);
      x.push(byStrength ? left : Math.sign(left));
      y.push(byStrength ? right : Math.sign(right));
      if (left * right > 0) same++;
      if (left * right < 0) opposite++;
    }
    const r = x.length < 3 ? NaN : ss.sampleCorrelation(x, y);
    return { r, count: x.length, same, opposite };
  }

  function formatCorrelation(r) {
    if (!Number.isFinite(r)) return "—";
    return (r >= .005 ? "+" : "") + (Math.abs(r) < .005 ? 0 : r).toFixed(2);
  }

  function rowName(row, meta) {
    const { slot, rule, params, reference } = row;
    const combo = slot.includes(".") ? meta.strategy_params[slot.split(".")[0]] : null;
    const short = { macd: "MACD", rsi: "RSI", cci: "CCI", mfi: "MFI", cmf: "CMF",
      ma200: "MA" + params.period, adx: "ADX", chandelier: "吊灯突破", kama: "KAMA" }[rule] || memberName(rule, params);
    const name = short + (reference ? " 参考" : combo ? " · " + combo.name : "");
    return { ...row, name, detail: describeParams(rule, params, !!meta.minutes) };
  }

  // Step through the combination's real close-time targets. The indicator
  // matrix above may include references or omit a hidden row, so it cannot
  // serve as the input for counting votes.
  function combinationReplay(result, state, on, seek) {
    const mixes = result.chart.combinations || {};
    const ids = Object.keys(mixes), select = $("replayCombo");
    $("comboReplay").hidden = !ids.length;
    if (!ids.length) return () => "";
    const config = result.meta.strategy_params;
    select.replaceChildren(...ids.map(id => new Option(config[id].name, id)));
    if (ids.includes(state.combo)) select.value = state.combo;
    let cursor, plan, changes, actual, decisions, last, prev, next, members, total;
    const percent = bp => bp == null ? "预热中" : Number((bp / 100).toFixed(2)) + "%";
    const buttons = [$("replayPrev"), $("replayNext")];
    // First transition strictly after the current bar.
    function after(array, i) {
      let left = 0, right = array.length;
      while (left < right) {
        const mid = (left + right) >>> 1;
        if (array[mid][0] <= i) left = mid + 1;
        else right = mid;
      }
      return left;
    }
    function load() {
      state.combo = select.value;
      plan = config[state.combo];
      ({changes, actual} = mixes[state.combo]);
      decisions = changes.filter(row => row[3]);
      total = plan.members.reduce((sum, m) => sum + (m.weight || 0), 0);
      last = null;
      members = plan.members.map(m => {
        const chip = document.createElement("span");
        chip.title = describeParams(m.rule, m.params, !!result.meta.minutes);
        return chip;
      });
      $("replayMembers").replaceChildren(...members);
    }
    function show(i) {
      cursor = i;
      const current = changes[after(changes, i) - 1];
      if (!current) return "";
      const [start, target, levels, changed] = current;
      const count = after(decisions, i);
      prev = decisions[count - (decisions[count-1]?.[0] === i ? 2 : 1)]?.[0];
      next = decisions[count]?.[0];
      buttons[0].disabled = prev == null;
      buttons[1].disabled = next == null;
      $("replayDate").textContent = result.dates[i];
      $("replayTarget").textContent = percent(target);
      $("replayActual").textContent = percent(actual[i]);
      if (last !== current) {
        last = current;
        const votes = levels.filter(x => x > 0).length;
        const gate = plan.threshold ?? (plan.method === "all" ? members.length : 1);
        $("replayState").textContent = target == null ?
          levels.filter(x => x != null).length + "/" + members.length + " 就绪" :
          total ? "加权仓位" : votes + "/" + members.length + " 票持有 · 至少 " + gate + " 票";
        members.forEach((chip, j) => {
          const m = plan.members[j], level = levels[j];
          const value = level == null ? "预热中" : total ?
            "贡献 " + percent(level * m.weight / total) : level ? "持有" : "空仓";
          chip.textContent = memberName(m.rule, m.params) + " · " + value;
          chip.dataset.position = level == null ? "pending" : level ? "long" : "flat";
        });
      }
      const at = changed && i === start;
      const timing = result.meta.scenario === "sip" ? "按 SIP 可见时间排队" :
        result.meta.assumptions.extra_delay ? "额外推迟一根 K 线" : "最早在下一根开盘执行";
      const detail = target == null ? "成员尚未全部就绪，等待信号。" :
        at && i === result.dates.length - 1 ? "本根目标变化，区间结束，尚无下一根可供成交。" :
        at ? "本根收盘目标变化，" + timing + "。" :
        count ? "沿用 " + result.dates[decisions[count-1][0]] + " 的目标。" : "尚未触发建仓。";
      $("replayReason").textContent = detail + "实际仓位按该根收盘市值计算。";
      return plan.name + "，目标 " + percent(target) + "，实际 " + percent(actual[i]);
    }
    on(select, "change", () => { load(); show(cursor); });
    on(buttons[0], "click", () => { if (prev != null) seek(prev); });
    on(buttons[1], "click", () => { if (next != null) seek(next); });
    load();
    return show;
  }

  window.drawSignalChart = (result, state, unit, zone) => {
    const { dates, meta, chart: { candles, actions } } = result;
    const allRows = result.chart.rows.map(row => rowName(row, meta));
    const end = dates.length - 1;
    const root = $("signalPlot"), canvas = $("signalCanvas");
    const filter = $("bandFilter"), a = $("compareA"), b = $("compareB");
    const measure = $("pairMeasure");
    measure.value = state.measure || "direction";
    const matrix = $("matrixTable"), toggle = $("toggleMatrix");
    let matrixKey;
    const rangeButtons = all("#signalRange button");
    const controller = new AbortController();
    const on = (el, name, fn) => el.addEventListener(name, fn, { signal: controller.signal });
    const prices = new Intl.NumberFormat("en-US", {
      minimumFractionDigits: 2, maximumFractionDigits: 8
    });
    const axisPrice = new Intl.NumberFormat("en-US", { maximumSignificantDigits: 6, notation: "compact" });
    const lastCount = Math.min(maxBars, dates.length);
    const initial = root.clientWidth < 490 ? 30 : 60;
    const splits = Object.entries(actions).filter(([, [ratio]]) => ratio !== 1)
      .map(([i, [ratio]]) => ({ xAxis: Number(i), name: "拆股 ×" + ratio }));
    state.last ??= end;
    state.first ??= Math.max(0, end + 1 - initial);
    let rows, outputs, binding, loadedStart, loadedEnd;
    const chart = echarts.init(root);
    const range = () => [state.first, state.last];
    const countFor = button => Number(button.dataset.bars) || lastCount;
    const showCombination = combinationReplay(result, state, on, i => {
      if (i < state.first || i > state.last) {
        const span = state.last - state.first;
        const startValue = Math.max(0, Math.min(end - span, i - Math.floor(span / 2)));
        chart.dispatchAction({type: "dataZoom", dataZoomId: "window", startValue, endValue: startValue + span});
      }
      binding.point(i);
    });

    function readBar(i) {
      const [open, close, low, high] = candles[i];
      const stamp = dates[i] + (meta.minutes ? " " + zone : "");
      $("barDate").textContent = stamp;
      $("barOpen").textContent = prices.format(open);
      $("barHigh").textContent = prices.format(high);
      $("barLow").textContent = prices.format(low);
      $("barClose").textContent = prices.format(close);
      const volume = result.chart.volumes?.[i], [trades, average] = result.chart.activity?.[i] || [];
      const activity = [
        volume != null ? "量 " + fmt.format(volume) : "",
        trades != null ? fmt.format(trades) + " 笔" : "",
        average != null ? "VWAP " + prices.format(average) : "",
      ].filter(Boolean).join(" · ");
      $("barActivity").textContent = activity;
      $("barActivity").hidden = !activity;
      $("barClose").className = close > open ? "vote-buy" : close < open ? "vote-sell" : "";
      const [split, dividend] = actions[i] || [1, 0];
      const event = [split !== 1 ? "拆股 × " + split : "", dividend ? "除息 " + unit + dividend : ""]
        .filter(Boolean).join(" · ");
      $("barEvent").textContent = event;
      let buy = 0, sell = 0;
      const readout = [stamp, "开 " + open, "高 " + high, "低 " + low, "收 " + close, activity, event];
      rows.forEach(({ name, codes }, j) => {
        const value = strength(codes, i);
        const up = value > 0, down = value < 0 && value !== UNAVAILABLE;
        if (up) buy++;
        if (down) sell++;
        outputs[j].className = up ? "vote-buy" : down ? "vote-sell" : "";
        outputs[j].textContent = up ? "买 ×" + value : down ? "卖 ×" + -value
          : value === 0 ? "无信号" : "未判断";
        readout.push(name + " " + outputs[j].textContent);
      });
      $("barVotes").firstElementChild.textContent = buy + " 买";
      $("barVotes").lastElementChild.textContent = sell + " 卖";
      readout.push(showCombination(i));
      return readout.filter(Boolean).join("，");
    }

    // Keep this numeric table keyboard-accessible, including when scrolled.
    // Compute each unordered pair once and reuse it for both halves.
    function drawMatrix() {
      const open = !!state.matrixOpen && rows.length > 1;
      $("matrixPanel").hidden = !open;
      toggle.setAttribute("aria-expanded", open);
      if (!open) return;
      const key = [state.first, state.last, state.measure, ...rows.map(r => r.slot)].join("|");
      if (matrixKey !== key) {
        matrixKey = key;
        matrix.replaceChildren();
        const header = matrix.createTHead().insertRow();
        function heading(line, text, scope) {
          const th = document.createElement("th");
          th.scope = scope;
          th.textContent = th.title = text;
          line.append(th);
        }
        heading(header, state.measure === "strength" ? "信号强度" : "买卖方向", "col");
        rows.forEach(row => heading(header, row.name, "col"));
        const body = matrix.createTBody(), pairs = rows.map(() => []);
        rows.forEach((x, i) => {
          const line = body.insertRow();
          heading(line, x.name, "row");
          rows.forEach((y, j) => {
            const td = line.insertCell();
            if (i === j) {
              td.textContent = "·";
              return;
            }
            const info = pairs[j][i] || compare(x.codes, y.codes, ...range(), state.measure === "strength");
            pairs[i][j] = info;
            const button = document.createElement("button");
            button.type = "button";
            button.dataset.row = i;
            button.dataset.col = j;
            button.textContent = formatCorrelation(info.r);
            button.title = x.name + " 与 " + y.name + "，r = " + button.textContent +
              "，" + info.count + " 根有效，同向 " + info.same + "，反向 " + info.opposite;
            button.setAttribute("aria-label", button.title);
            if (Number.isFinite(info.r)) {
              const color = info.r > 0 ? "var(--positive)" : "var(--negative)";
              button.style.backgroundColor = "color-mix(in srgb," + color + " " +
                Math.min(100, Math.round(Math.abs(info.r) * 100)) + "%,var(--neutral))";
            }
            td.append(button);
          });
        });
      }
      for (const button of matrix.querySelectorAll("button")) {
        const x = rows[button.dataset.row].slot, y = rows[button.dataset.col].slot;
        button.setAttribute("aria-pressed", state.pair.includes(x) && state.pair.includes(y));
      }
    }

    function comparePair() {
      const x = rows.find(r => r.slot === a.value), y = rows.find(r => r.slot === b.value);
      if (!x || !y) return drawMatrix();
      state.pair = [x.slot, y.slot];
      state.measure = measure.value;
      const byStrength = measure.value === "strength";
      const { r, count, same, opposite } = compare(x.codes, y.codes, ...range(), byStrength);
      const number = formatCorrelation(r);
      const note = count < 3 ? "共同样本不足" : !Number.isFinite(r) ? "信号无变化" : "";
      $("pairStats").innerHTML = '<b>r = ' + number + '</b><span>' + count + ' 根有效</span>' +
        '<span>同向 ' + same + ' · 反向 ' + opposite + '</span>' + (note ? '<span>' + note + '</span>' : '');
      $("pairStats").title = "可见区间的皮尔逊相关系数。" +
        (byStrength ? "近 5 根同向次数，买为正，卖为负。" : "买入 +1，卖出 −1。") +
        "无信号 0，未判断跳过。同向和反向仅计两者都出方向的 K 线。";
      drawMatrix();
    }

    function labels() {
      rows = allRows.filter(row => !state.hidden.has(row.slot));
      filter.querySelector("summary span").textContent = rows.length + "/" + allRows.length;
      $("referenceNote").hidden = !rows.some(r => r.reference);
      $("correlation").hidden = rows.length < 2;
      canvas.style.setProperty("--bands", rows.length * ROW + "px");
      $("bandLabels").style.bottom = FOOT + "px";
      $("bandLabels").replaceChildren();
      outputs = rows.map(({ name, detail }) => {
        const line = document.createElement("div");
        const title = document.createElement("span"), output = document.createElement("b");
        title.textContent = name;
        title.title = name + "　" + detail;
        line.append(title, output);
        $("bandLabels").append(line);
        return output;
      });
      // Prefer two indicators evaluated every bar for the first comparison.
      state.pair ??= rows.filter(r => !r.params.mode).slice(0, 2).map(r => r.slot);
      for (const [i, select] of [a, b].entries()) {
        select.replaceChildren(...rows.map(r => new Option(r.name, r.slot)));
        if (state.pair?.[i]) select.value = state.pair[i];
        if (!select.value || (i && b.value === a.value)) {
          select.value = rows.find(r => !i || r.slot !== a.value)?.slot || "";
        }
      }
      chart.resize();
    }

    function markRange() {
      for (const button of rangeButtons) {
        const n = countFor(button);
        button.hidden = button.dataset.bars !== "0" && n >= lastCount;
        button.setAttribute("aria-pressed", state.last === end && state.last - state.first + 1 === n);
      }
      rangeButtons.at(-1).textContent = dates.length > maxBars ? "1,500 根" : "全部";
      $("signalWindow").textContent = dates[state.first] + " 至 " + dates[state.last] +
        " · " + (state.last - state.first + 1).toLocaleString("zh-CN") + " 根";
      comparePair();
      binding?.reset();
    }

    // Keep the full price history in the ECharts navigator, but only materialize
    // the visible heatmap and a small buffer for panning (up to 120k minute bars).
    function heatmap() {
      const data = [];
      loadedStart = Math.max(0, state.first - 100);
      loadedEnd = Math.min(end, state.last + 100);
      rows.forEach(({ codes }, y) => {
        for (let i = loadedStart; i <= loadedEnd; i++) data.push([i, y, strength(codes, i)]);
      });
      return { id: "directions", type: "heatmap", xAxisIndex: 1, yAxisIndex: 1, data,
        progressive: 0, emphasis: { disabled: true },
        itemStyle: { borderWidth: cellBorder(), borderColor: "#fff" } };
    }

    function cellBorder() {
      return (state.last - state.first + 1) * 3 < root.clientWidth - 130 ? .6 : 0;
    }

    function layout() {
      const compact = root.clientWidth < 490;
      const left = compact ? 70 : 106, right = compact ? 45 : 60;
      canvas.style.setProperty("--band-left", left + "px");
      canvas.style.setProperty("--band-right", right + "px");
      const heat = ROW * rows.length;
      const grid = { left, right, outerBoundsMode: "none" };
      return {
        grid: [{ ...grid, top: 12, bottom: FOOT + heat + 14 },
          { ...grid, height: heat, bottom: FOOT }],
        dataZoom: [{ id: "window", left, right }]
      };
    }

    function render() {
      labels();
      const box = layout();
      const x = timeAxis(dates, ...range());
      const zoom = { xAxisIndex: [0, 1], startValue: state.first, endValue: state.last,
        minValueSpan: Math.min(4, end), maxValueSpan: lastCount - 1, throttle: 55 };
      chart.setOption({
        animation: false, textStyle: { fontFamily }, grid: box.grid,
        axisPointer: { link: [{ xAxisIndex: [0, 1] }] },
        tooltip: { trigger: "axis", showContent: false, transitionDuration: 0 },
        xAxis: [{ ...x, show: false, gridIndex: 0, axisPointer: { ...x.axisPointer, show: true } },
          { ...x, gridIndex: 1 }],
        yAxis: [valueAxis(v => unit + axisPrice.format(v)), {
          gridIndex: 1, type: "category", data: rows.map(r => r.slot), inverse: true,
          show: false, axisPointer: { show: false }
        }],
        visualMap: { type: "piecewise", show: false, dimension: 2, seriesIndex: 1, pieces },
        dataZoom: [
          { ...zoom, ...box.dataZoom[0], type: "slider", bottom: 6, height: 25,
            borderColor: "#dae3ea", backgroundColor: "#f6f9fa", fillerColor: "#087f7220",
            handleStyle: { color: "#fff", borderColor: "#238d81" },
            moveHandleStyle: { color: "#70b8af" }, selectedDataBackground: {
              lineStyle: { color: "#148779" }, areaStyle: { color: "#84cabb" }
            }, brushSelect: false, showDetail: false },
          { ...zoom, type: "inside", zoomOnMouseWheel: "shift", preventDefaultMouseMove: false }
        ],
        series: [
          { id: "price", type: "candlestick", data: candles, barMaxWidth: 18, large: false,
            progressive: 0,
            markLine: { silent: true, symbol: "none", data: splits,
              lineStyle: { color: "#ac762e", type: "dashed", width: 1 },
              label: { formatter: "{b}", position: "insideStartTop", fontSize: 11,
                color: "#865c23", backgroundColor: "#fff8e9", padding: [2, 5] } },
            itemStyle: { color: "#119681", color0: "#dc535b", borderColor: "#087968",
              borderColor0: "#c93e4b", borderColorDoji: "#677589" },
            emphasis: { disabled: true } },
          heatmap()
        ]
      }, { notMerge: true });
      markRange();
    }

    chart.on("datazoom", event => {
      const e = event.batch?.[0] || event;
      state.first = e.startValue ?? Math.round(e.start * end / 100);
      state.last = e.endValue ?? Math.round(e.end * end / 100);
      const update = { xAxis: [{}, { axisLabel: timeAxis(dates, ...range()).axisLabel }] };
      update.series = [state.first < loadedStart || state.last > loadedEnd ? heatmap() :
        { id: "directions", itemStyle: { borderWidth: cellBorder() } }];
      chart.dispatchAction({ type: "hideTip" });
      chart.setOption(update);
      markRange();
    });
    on($("signalRange"), "click", e => {
      const button = e.target.closest("[data-bars]");
      if (!button) return;
      chart.dispatchAction({ type: "dataZoom", dataZoomId: "window",
        startValue: Math.max(0, dates.length - countFor(button)), endValue: end });
    });
    on(measure, "change", comparePair);
    on(toggle, "click", () => {
      state.matrixOpen = !state.matrixOpen;
      drawMatrix();
    });
    on(matrix, "click", event => {
      const button = event.target.closest("button");
      if (!button) return;
      a.value = rows[button.dataset.row].slot;
      b.value = rows[button.dataset.col].slot;
      comparePair();
    });
    for (const [index, select] of [a, b].entries()) {
      on(select, "change", () => {
        if (a.value === b.value) (index ? a : b).value = state.pair[index];
        comparePair();
      });
    }
    const choices = filter.querySelector(".popover");
    choices.replaceChildren();
    for (const { slot, name, detail } of allRows) {
      const label = document.createElement("label"), input = document.createElement("input");
      input.type = "checkbox";
      input.checked = !state.hidden.has(slot);
      label.title = detail;
      label.append(input, name);
      choices.append(label);
      on(input, "change", () => {
        if (!input.checked && rows.length === 1) {
          input.checked = true;
          return notify("请至少保留一个指标");
        }
        if (input.checked) state.hidden.delete(slot);
        else state.hidden.add(slot);
        render();
      });
    }
    on(document, "pointerdown", e => { if (!filter.contains(e.target)) filter.open = false; });
    on(filter, "keydown", e => {
      if (e.key === "Escape" && filter.open) {
        e.stopPropagation();
        filter.open = false;
        filter.querySelector("summary").focus();
      }
    });
    render();
    binding = mount(root, "K 线与收盘信号", chart, range, readBar, () => chart.setOption({
      ...layout(), series: [{ id: "directions", itemStyle: { borderWidth: cellBorder() } }]
    }));
    return () => {
      filter.open = false;
      controller.abort();
      binding.dispose();
    };
  };
})();
