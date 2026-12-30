(() => {
  "use strict";

  // Allow a little space around flat series. For the other cases, pick the
  // round tick interval that wastes least space near the desired tick count.
  function scale(min, max, count, dollars, underwater) {
    if (max === min) {
      const margin = dollars ? Math.max(1, min * 0.05) : 1;
      min = dollars ? Math.max(0, min - margin) : min - margin;
      if (!underwater) max += margin;
    }
    const span = max - min;
    const unit = 10 ** Math.floor(Math.log10(span / count));
    let best;
    for (const multiplier of [1, 2, 2.5, 5, 10, 20]) {
      const step = unit * multiplier;
      const first = Math.floor(min / step + 1e-9);
      const n = Math.ceil(max / step - 1e-9) - first;
      const score = Math.abs(n - count) + 2 * (step * n / span - 1);
      if (n && (!best || score < best.score)) {
        best = { score, step, first, n, bottom: first * step, span: n * step };
      }
    }
    return best;
  }

  function pointSeries(series, mode, initial) {
    return series.map(({ values, label, color }) => {
      if (mode === "equity") return { values, label, color };
      let reference = initial || values[0];
      const points = values.map(v => {
        if (mode === "drawdown") reference = Math.max(reference, v);
        return reference ? 100 * (v / reference - 1) : 0;
      });
      return { values: points, label, color };
    });
  }

  function element(tag, parent, style) {
    const node = document.createElement(tag);
    Object.assign(node.style, style);
    parent.appendChild(node);
    return node;
  }

  function dateFormat(dates) {
    const first = dates[0], last = dates.at(-1);
    const months = 12 * (last.slice(0, 4) - first.slice(0, 4))
                   + Number(last.slice(5, 7)) - Number(first.slice(5, 7));
    const shortYear = first.slice(0, 4) === last.slice(0, 4);
    const format = months >= 6 ? d => d.slice(0, 7).replace("-", "/")
                : d => d.slice(shortYear ? 5 : 0).replaceAll("-", "/");
    return { months, format };
  }

  // All prices occupy equal trading-session widths. Anchor regular date
  // labels to actual sessions, including the first and last observations.
  function dateTicks(dates, months, width) {
    const end = dates.length - 1;
    const maxIntervals = Math.min(end, Math.max(1, Math.floor(width / 82)));
    let count = maxIntervals;
    if (months >= 6) {
      const nice = [1, 2, 3, 6, 12, 24, 36, 60].find(m =>
        months % m === 0 && months / m <= maxIntervals && months / m >= maxIntervals * 0.58
      );
      count = nice ? months / nice : Math.min(months, count);
    }
    const positions = [0];
    const startDay = new Date(dates[0] + "T00:00:00Z");
    const day = startDay.getUTCDate();
    for (let i = 1; i < count; i++) {
      let index = Math.round(end * i / count);
      if (months >= 6 && months % count === 0) {
        const target = new Date(startDay);
        target.setUTCDate(1);
        target.setUTCMonth(target.getUTCMonth() + i * months / count + 1, 0);
        target.setUTCDate(Math.min(day, target.getUTCDate()));
        const date = target.toISOString().slice(0, 10);
        while (index > 0 && dates[index] > date) index--;
        while (index < end && dates[index + 1] <= date) index++;
      }
      positions.push(index);
    }
    positions.push(end);
    return positions;
  }

  // Intraday strings are exchange-local wall times. Never pass them to the
  // browser's date parser, which would use the device's timezone.
  function timeAxis(dates) {
    const end = dates.length - 1;
    if (dates[0].length === 10) {
      const { months, format } = dateFormat(dates);
      return { intraday: false, format, ticks: width => dateTicks(dates, months, width) };
    }
    const starts = [0];
    for (let i = 1; i <= end; i++) {
      if (dates[i].slice(0, 10) !== dates[i - 1].slice(0, 10)) starts.push(i);
    }
    const sessions = starts.map(i => dates[i].slice(0, 10));
    if (sessions.length > 5) {
      const { months, format } = dateFormat(sessions);
      return {
        intraday: true,
        format: stamp => format(stamp.slice(0, 10)),
        ticks: width => dateTicks(sessions, months, width).map(i =>
          i === sessions.length - 1 ? end : starts[i])
      };
    }
    const sameDay = sessions.length === 1;
    const minute = s => Number(s.slice(11, 13)) * 60 + Number(s.slice(14, 16));
    const format = stamp => sameDay ? stamp.slice(11, 16) : stamp.slice(5, 16).replace("-", "/");
    function ticks(width) {
      const positions = new Set();
      const distance = sameDay ? 68 : 102;
      const minBars = Math.max(1, end * distance / Math.max(1, width));
      for (let session = 0; session < starts.length; session++) {
        const first = starts[session], stop = starts[session + 1] ?? dates.length;
        positions.add(first);
        if (first + 1 >= stop) continue;
        const startMinute = minute(dates[first]);
        const interval = Math.max(1, minute(dates[first + 1]) - startMinute);
        const step = [1, 2, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 360]
          .find(m => m % interval === 0 && m >= minBars * interval * 0.83);
        if (!step) continue;
        let next = startMinute + step;
        for (let i = first + 1; i < stop; i++) {
          const t = minute(dates[i]);
          if (t < next) continue;
          // Reserve room for the next session's open or the range endpoint.
          if (!sameDay && Math.min(end, stop) - i < minBars * 0.78) break;
          positions.add(i);
          next = t + step;
        }
      }
      positions.add(end);
      return positions;
    }
    return { intraday: true, format, ticks };
  }

  // Dense series retain each pixel bucket's endpoints and both extremes in
  // chronological order. Tooltips, keyboard navigation and scaling use all bars.
  function trace(ctx, values, x, y, pixels) {
    const stride = Math.floor(values.length / Math.max(1, pixels));
    ctx.moveTo(x(0), y(values[0]));
    if (stride <= 4) {
      for (let i = 1; i < values.length; i++) ctx.lineTo(x(i), y(values[i]));
      return;
    }
    for (let i = 0; i < values.length; i += stride) {
      const last = Math.min(i + stride, values.length) - 1;
      let low = i, high = i;
      for (let j = i + 1; j <= last; j++) {
        if (values[j] < values[low]) low = j;
        if (values[j] > values[high]) high = j;
      }
      if (i) ctx.lineTo(x(i), y(values[i]));
      if (low > high) [low, high] = [high, low];
      if (low > i && low < last) ctx.lineTo(x(low), y(values[low]));
      if (high > i && high < last) ctx.lineTo(x(high), y(values[high]));
      if (last !== i) ctx.lineTo(x(last), y(values[last]));
    }
  }

  window.drawLabChart = function (root, { dates, series, mode, initial, unit = "$", timezone = "", market }) {
    root.replaceChildren();
    if (!dates.length || !series.length) {
      const empty = element("div", root, {
        display: "grid", placeItems: "center", height: "100%", color: "#8592a5", fontSize: "13px"
      });
      empty.textContent = "请选择要显示的策略";
      return () => empty.remove();
    }
    const dollars = mode === "equity";
    const title = { equity: "账户权益", return: "累计收益率", drawdown: "回撤" }[mode];
    const lines = pointSeries(series, mode, initial);
    const end = dates.length - 1;
    const { intraday, format, ticks: axisTicks } = timeAxis(dates);
    let min = Infinity, max = -Infinity;
    for (const { values } of lines) {
      for (const v of values) {
        min = Math.min(v, min);
        max = Math.max(v, max);
      }
    }
    const formatValue = new Intl.NumberFormat("en-US", {
      style: "decimal",
      minimumFractionDigits: 2, maximumFractionDigits: 2
    });
    const asValue = v => (dollars?unit:"") + formatValue.format(Math.abs(v) < 0.005 ? 0 : v) + (dollars ? "" : "%");

    // Hovering only redraws the lightweight crosshair layer.
    const full = { position: "absolute", inset: "0", width: "100%", height: "100%" };
    const base = element("canvas", root, { ...full, pointerEvents: "none" });
    const overlay = element("canvas", root, {
      ...full, touchAction: "pan-y pinch-zoom", cursor: "crosshair", borderRadius: "4px"
    });
    const ctx = base.getContext("2d");
    const active = overlay.getContext("2d");
    base.setAttribute("aria-hidden", "true");
    overlay.tabIndex = 0;
    overlay.setAttribute("role", "slider");
    overlay.setAttribute("aria-label", title + "走势，左右方向键查看" + (intraday ? "各时段" : "交易日"));
    overlay.setAttribute("aria-valuemin", "0");
    overlay.setAttribute("aria-valuemax", String(end));
    overlay.setAttribute("aria-valuenow", String(end));

    const tip = element("div", root, {
      position: "absolute", zIndex: "2", pointerEvents: "none", display: "none",
      background: "rgba(19,31,51,.96)", color: "#fff", borderRadius: "9px",
      padding: "11px 13px", boxShadow: "0 5px 19px #0b1e3926",
      fontSize: "12px", fontWeight: "500", lineHeight: "18px", textAlign: "left",
      maxWidth: "calc(100% - 4px)", boxSizing: "border-box", width: "max-content",
      fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap"
    });
    tip.setAttribute("aria-hidden", "true");
    const heading = element("div", tip, {
      display: "flex", justifyContent: "space-between", gap: "12px",
      marginBottom: "6px", alignItems: "center"
    });
    const dateText = element("span", heading, { fontWeight: "600" });
    const metric = element("span", heading, { color: "#acb8cc", fontSize: "11px" });
    metric.textContent = title;
    const activity = element("div", tip, {
      color: "#c0e8df", lineHeight: "16px", marginBottom: "6px", whiteSpace: "normal"
    });
    activity.hidden = !market?.volumes;
    const number = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 8 });
    const body = element("div", tip, {
      display: "grid", gridAutoFlow: "column", columnGap: "16px"
    });
    const numbers = lines.map(({ label, color }) => {
      const row = element("div", body, {
        display: "flex", alignItems: "center", gap: "6px", minWidth: "0"
      });
      element("i", row, { height: "7px", width: "7px", borderRadius: "50%",
        backgroundColor: color, flex: "none" });
      element("span", row, { minWidth: "0", overflow: "hidden", textOverflow: "ellipsis",
        color: "#e0e7f1", flex: "1 1 auto" }).textContent = label;
      return element("span", row, { marginLeft: "6px", flex: "none", fontWeight: "600" });
    });

    function dot(context, x, y, color, r) {
      context.beginPath();
      context.arc(x, y, r, 0, Math.PI * 2);
      context.fillStyle = color;
      context.fill();
      context.lineWidth = 1.6;
      context.strokeStyle = "#fff";
      context.stroke();
    }

    let width, height, x, y, top, bottom, left, right, hover = null;
    function show(index) {
      if (!x) return;
      index = Math.max(0, Math.min(index, end));
      hover = index;
      const px = x(index);
      active.clearRect(0, 0, width, height);
      active.beginPath();
      active.setLineDash([4, 4]);
      active.moveTo(px, top);
      active.lineTo(px, bottom);
      active.strokeStyle = "#8996a9";
      active.lineWidth = 1;
      active.stroke();
      active.setLineDash([]);
      const day = dates[index];
      const time = intraday ? " " + day.slice(11, 16) + (timezone ? " " + timezone : "") : "";
      dateText.textContent = day.slice(0, 4) + "年" + Number(day.slice(5, 7)) + "月"
                             + Number(day.slice(8, 10)) + "日" + time;
      const readout = [dateText.textContent];
      if (market?.volumes) {
        const [count, vwap] = market.activity?.[index] || [];
        activity.textContent = [
          "成交量 " + number.format(market.volumes[index]),
          count != null ? number.format(count) + " 笔" : "",
          vwap != null ? "VWAP " + number.format(vwap) : ""
        ].filter(Boolean).join(" · ");
        readout.push(activity.textContent);
      }
      lines.forEach(({ values, color, label }, i) => {
        const value = values[index];
        dot(active, px, y(value), color, 4);
        numbers[i].textContent = asValue(value);
        readout.push(label + " " + numbers[i].textContent);
      });
      overlay.setAttribute("aria-valuenow", String(index));
      overlay.setAttribute("aria-valuetext", readout.join("，"));
      tip.style.display = "block";
      const w = tip.offsetWidth;
      const desired = px + 16 + w < width ? px + 16 : px - 16 - w;
      tip.style.left = Math.round(Math.max(2, Math.min(width - w - 2, desired))) + "px";
      tip.style.top = Math.max(1, Math.min(12, height - tip.offsetHeight - 2)) + "px";
    }
    function hide() {
      hover = null;
      active.clearRect(0, 0, width, height);
      tip.style.display = "none";
    }

    function paint() {
      width = root.clientWidth;
      height = root.clientHeight;
      if (width < 100 || height < 80) return;
      const ratio = Math.min(4, window.devicePixelRatio || 1);
      for (const canvas of [base, overlay]) {
        canvas.width = Math.round(width * ratio);
        canvas.height = Math.round(height * ratio);
        canvas.getContext("2d").setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
      }
      const narrow = width < 440;
      const fontSize = narrow ? 10.5 : 11.5;
      ctx.font = fontSize + 'px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
      const ticks = scale(min, max, Math.min(7, Math.max(2, Math.round(height / 58))),
                          dollars, mode === "drawdown");
      const decimals = Math.max(0, Math.ceil(-Math.log10(ticks.step)));
      const precision = decimals + (Number.isInteger(ticks.step * 10 ** decimals) ? 0 : 1);
      const compact = Math.max(max, -min) >= (narrow ? 1e5 : 1e7);
      function tickLabels(abbreviate) {
        const axisFormat = new Intl.NumberFormat("en-US", {
          notation: abbreviate ? "compact" : "standard",
          maximumFractionDigits: abbreviate ? 3 : Math.min(16, precision)
        });
        return Array.from({ length: ticks.n + 1 }, (_, i) => {
          const value = (ticks.first + i) * ticks.step;
          return dollars ? unit + axisFormat.format(value) : axisFormat.format(value) + "%";
        });
      }
      let labels = tickLabels(compact);
      if (compact && new Set(labels).size !== labels.length) labels = tickLabels(false);
      const measure = text => ctx.measureText(text).width;
      left = Math.ceil(Math.max(...labels.map(measure))) + (narrow ? 9 : 14);
      top = 11;
      bottom = height - 30;
      right = Math.max(left + 1, width - Math.ceil(measure(format(dates[end])) / 2) - 2);
      x = i => left + (right - left) * i / Math.max(1, end);
      y = v => bottom - (bottom - top) * (v - ticks.bottom) / ticks.span;

      ctx.textBaseline = "middle";
      ctx.textAlign = "right";
      ctx.fillStyle = "#7b889c";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 4]);
      labels.forEach((label, i) => {
        const value = (ticks.first + i) * ticks.step;
        const py = y(value);
        ctx.fillText(label, left - (narrow ? 8 : 13), py);
        ctx.beginPath();
        ctx.moveTo(left, py);
        ctx.lineTo(right, py);
        ctx.strokeStyle = value === 0 ? "#cdd5df" : "#e2e7ee";
        ctx.stroke();
      });
      ctx.setLineDash([]);
      ctx.textAlign = "center";
      let prevEdge = -Infinity;
      const lastEdge = right - measure(format(dates[end])) / 2;
      for (const i of axisTicks(right - left)) {
        const label = format(dates[i]);
        const half = measure(label) / 2;
        const px = Math.max(x(i), half + 1);
        if (i !== end && px + half > lastEdge - 8) continue;
        if (i !== end && px - half < prevEdge + 8) continue;
        ctx.fillText(label, px, height - 8);
        prevEdge = px + half;
      }
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      ctx.lineWidth = lines.length > 8 ? 1.45 : narrow ? 1.6 : 2;
      for (const { values, color } of lines) {
        ctx.beginPath();
        ctx.strokeStyle = color;
        trace(ctx, values, x, y, (right - left) * ratio);
        ctx.stroke();
      }
      for (const { values, color } of lines) dot(ctx, x(end), y(values[end]), color, 3.7);

      const overhead = 50 + (activity.hidden ? 0 : width < 350 ? 38 : 22);
      const columns = lines.length * 22 + overhead > height ? 2 : 1;
      const rows = Math.ceil(lines.length / columns);
      const dense = columns > 1 && width < 420;
      body.style.gridTemplateRows = 'repeat(' + rows + ', ' +
        Math.max(15, Math.min(23, Math.floor((height - overhead) / rows))) + 'px)';
      body.style.gridTemplateColumns = 'repeat(' + columns + ', minmax(0, 1fr))';
      body.style.columnGap = dense ? "8px" : "16px";
      tip.style.fontSize = dense ? "10px" : "12px";
      tip.style.padding = dense ? "7px" : "11px 13px";
      metric.hidden = intraday && width < 320;
      if (hover !== null) show(hover);
    }

    function track(e) {
      if (!x) return;
      const px = e.clientX - overlay.getBoundingClientRect().left;
      const i = Math.round((px - left) / (right - left) * end);
      if (hover !== i) show(i);
    }
    function dismiss(e) { if (e.target !== overlay) hide(); }
    function key(e) {
      const current = hover ?? end;
      const moves = { ArrowLeft: current - 1, ArrowRight: current + 1,
                      ArrowUp: current + 1, ArrowDown: current - 1, Home: 0, End: end };
      if (e.key === "Escape") hide();
      if (Object.hasOwn(moves, e.key)) {
        e.preventDefault();
        show(moves[e.key]);
      }
    }
    overlay.addEventListener("pointerdown", track);
    overlay.addEventListener("pointermove", track);
    overlay.addEventListener("pointerleave", e => { if (e.pointerType !== "touch") hide(); });
    overlay.addEventListener("pointercancel", hide);
    overlay.addEventListener("focus", () => { if (overlay.matches(":focus-visible")) show(end); });
    overlay.addEventListener("blur", hide);
    overlay.addEventListener("keydown", key);
    document.addEventListener("pointerdown", dismiss);
    const observer = new ResizeObserver(paint);
    observer.observe(root);
    paint();
    return () => {
      observer.disconnect();
      document.removeEventListener("pointerdown", dismiss);
      base.remove();
      overlay.remove();
      tip.remove();
    };
  };
})();
