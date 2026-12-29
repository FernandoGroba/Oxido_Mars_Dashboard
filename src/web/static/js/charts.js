/* ÓXIDO — gráficas SVG hechas a mano (sin dependencias).
   Expone window.OxidoCharts con: lineChart, windChart, windRose, trendChart, sparkline,
   fmt, fmtInt, compass, escapeHtml, emptyState, hideTip. */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var HOURS = 24;

  function el(name, attrs, parent) {
    var node = document.createElementNS(NS, name);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        var value = attrs[key];
        if (value !== null && value !== undefined) node.setAttribute(key, String(value));
      });
    }
    if (parent) parent.appendChild(node);
    return node;
  }

  function text(parent, x, y, content, attrs) {
    var node = el("text", attrs || {}, parent);
    node.setAttribute("x", x);
    node.setAttribute("y", y);
    node.textContent = content;
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /* ---------------------------------------------------------------- números */
  var formatters = {};
  function fmt(value, decimals) {
    if (value === null || value === undefined || value === "" || !isFinite(Number(value))) return "—";
    var d = decimals === undefined ? 1 : decimals;
    if (!formatters[d]) {
      formatters[d] = new Intl.NumberFormat("es-ES", { minimumFractionDigits: d, maximumFractionDigits: d });
    }
    return formatters[d].format(Number(value)).replace("-", "\u2212");
  }
  function fmtInt(value) { return fmt(value, 0); }

  var COMPASS = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"];
  function compass(deg) {
    if (deg === null || deg === undefined || !isFinite(Number(deg))) return "";
    var norm = ((Number(deg) % 360) + 360) % 360;
    return COMPASS[Math.round(norm / 45) % 8];
  }
  function cardinalName(deg) {
    var names = ["norte", "noreste", "este", "sureste", "sur", "suroeste", "oeste", "noroeste"];
    var norm = ((Number(deg) % 360) + 360) % 360;
    return names[Math.round(norm / 45) % 8];
  }

  /* ---------------------------------------------------------------- escalas */
  function niceStep(span, count) {
    var raw = span / Math.max(1, count);
    var mag = Math.pow(10, Math.floor(Math.log10(raw)));
    var norm = raw / mag;
    var step;
    if (norm <= 1) step = 1;
    else if (norm <= 2) step = 2;
    else if (norm <= 2.5) step = 2.5;
    else if (norm <= 5) step = 5;
    else step = 10;
    return step * mag;
  }

  function niceScale(min, max, count) {
    if (!isFinite(min) || !isFinite(max)) return null;
    if (min === max) {
      var pad = Math.abs(min) * 0.05 || 1;
      min -= pad;
      max += pad;
    }
    var step = niceStep(max - min, count || 4);
    var lo = Math.floor(min / step + 1e-9) * step;
    var hi = Math.ceil(max / step - 1e-9) * step;
    var ticks = [];
    for (var v = lo; v <= hi + step * 1e-6; v += step) ticks.push(Number(v.toFixed(10)));
    return { lo: lo, hi: hi, step: step, ticks: ticks };
  }

  function tickDecimals(step) {
    if (step >= 1) return 0;
    if (step >= 0.1) return 1;
    return 2;
  }

  /* ---------------------------------------------------------------- tooltip */
  function tipNode() { return document.getElementById("chart-tip"); }
  function showTip(html, x, y) {
    var tip = tipNode();
    if (!tip) return;
    tip.innerHTML = html;
    tip.hidden = false;
    var pad = 8;
    var box = tip.getBoundingClientRect();
    var left = x + 14;
    var top = y - box.height - 12;
    if (left + box.width + pad > window.innerWidth) left = x - box.width - 14;
    if (left < pad) left = pad;
    if (top < pad) top = y + 18;
    if (top + box.height + pad > window.innerHeight) top = window.innerHeight - box.height - pad;
    tip.style.left = Math.round(left) + "px";
    tip.style.top = Math.round(Math.max(pad, top)) + "px";
  }
  function hideTip() {
    var tip = tipNode();
    if (tip) tip.hidden = true;
  }
  function tipRows(rows) {
    return rows.map(function (row) {
      return '<div class="tip-row"><span>' + escapeHtml(row[0]) + "</span><span>" + escapeHtml(row[1]) + "</span></div>";
    }).join("");
  }

  /* ---------------------------------------------------------------- estados vacíos */
  function emptyState(container, title, message, minHeight) {
    clear(container);
    var box = document.createElement("div");
    box.className = "chart-empty";
    if (minHeight) box.style.minHeight = minHeight + "px";
    var strong = document.createElement("strong");
    strong.textContent = title;
    var p = document.createElement("span");
    p.textContent = message;
    box.appendChild(strong);
    box.appendChild(p);
    container.appendChild(box);
  }

  function widthOf(container, fallback) {
    var w = container.clientWidth;
    if (!w || w < 40) w = fallback || 320;
    return Math.round(w);
  }

  function overlayFor(svg, plot) {
    return el("rect", {
      x: plot.left, y: plot.top, width: plot.width, height: plot.height,
      fill: "transparent", style: "cursor:crosshair"
    }, svg);
  }

  function pointerToView(svg, viewWidth, clientX) {
    var rect = svg.getBoundingClientRect();
    if (!rect.width) return 0;
    return (clientX - rect.left) * (viewWidth / rect.width);
  }

  function viewToClient(svg, viewWidth, viewHeight, x, y) {
    var rect = svg.getBoundingClientRect();
    var scale = rect.width / viewWidth;
    return { x: rect.left + x * scale, y: rect.top + y * scale };
  }

  function nearestIndex(values, target) {
    var best = 0;
    var bestDist = Infinity;
    for (var i = 0; i < values.length; i++) {
      var d = Math.abs(values[i] - target);
      if (d < bestDist) { bestDist = d; best = i; }
    }
    return best;
  }

  /* ---------------------------------------------------------------- línea / área */
  function lineChart(container, opts) {
    var points = (opts.points || []).map(function (p) {
      var y = p.y === null || p.y === undefined || p.y === "" ? null : Number(p.y);
      return { x: Number(p.x), y: y !== null && isFinite(y) ? y : null, raw: p };
    }).sort(function (a, b) { return a.x - b.x; });
    var valid = points.filter(function (p) { return p.y !== null; });
    if (!valid.length) {
      emptyState(container, opts.emptyTitle || "Sin datos en este sol", opts.emptyText || "No hay lecturas válidas para esta variable.");
      return;
    }

    var color = opts.color || "#1d1512";
    var lineColor = opts.inkColor || color;
    var unit = opts.unit || "";
    var decimals = opts.decimals === undefined ? 1 : opts.decimals;
    var seriesName = opts.seriesName || "Valor";
    var W = widthOf(container, 640);
    var H = opts.height || 250;
    var narrow = W < 420;
    var m = { top: 16, right: 14, bottom: 28, left: narrow ? 38 : 48 };
    var plot = { left: m.left, top: m.top, width: W - m.left - m.right, height: H - m.top - m.bottom };

    var yMin = Math.min.apply(null, valid.map(function (p) { return p.y; }));
    var yMax = Math.max.apply(null, valid.map(function (p) { return p.y; }));
    var scale = niceScale(yMin, yMax, narrow ? 3 : 4);
    var xMin = 0, xMax = HOURS - 1;
    function X(h) { return plot.left + ((h - xMin) / (xMax - xMin)) * plot.width; }
    function Y(v) { return plot.top + (1 - (v - scale.lo) / (scale.hi - scale.lo)) * plot.height; }

    clear(container);
    var svg = el("svg", {
      viewBox: "0 0 " + W + " " + H, role: "img", tabindex: "0",
      "aria-label": opts.ariaLabel || (seriesName + " por hora LMST. Pulsa las flechas para recorrer las horas.")
    }, container);

    /* bandas de noche (0–6 y 18–23) */
    if (opts.nightBands) {
      [[0, 6], [18, 23]].forEach(function (band) {
        var x0 = X(band[0]) - (plot.width / (xMax - xMin)) * 0.5;
        var x1 = X(band[1]) + (plot.width / (xMax - xMin)) * 0.5;
        x0 = Math.max(plot.left, x0);
        x1 = Math.min(plot.left + plot.width, x1);
        el("rect", { x: x0, y: plot.top, width: x1 - x0, height: plot.height, class: "night-band" }, svg);
        if (!narrow) {
          text(svg, x0 + 6, plot.top + 12, "noche", { class: "night-label" });
        }
      });
    }

    /* rejilla y eje Y */
    scale.ticks.forEach(function (t) {
      var y = Y(t);
      el("line", { x1: plot.left, x2: plot.left + plot.width, y1: y, y2: y, class: "grid-line" }, svg);
      text(svg, plot.left - 8, y + 3.5, fmt(t, tickDecimals(scale.step)), { class: "ax-label", "text-anchor": "end" });
    });
    el("line", { x1: plot.left, x2: plot.left + plot.width, y1: plot.top + plot.height, y2: plot.top + plot.height, class: "axis-line" }, svg);

    /* eje X */
    var stepX = narrow ? 6 : 3;
    for (var h = 0; h < HOURS; h += stepX) {
      text(svg, X(h), plot.top + plot.height + 17, (h < 10 ? "0" : "") + h, { class: "ax-label", "text-anchor": "middle" });
    }
    if (!narrow) {
      text(svg, plot.left + plot.width, plot.top + plot.height + 17, "h", { class: "ax-label", "text-anchor": "end" });
    }

    /* segmentos (cortan en huecos) */
    var segments = [];
    var current = [];
    points.forEach(function (p, idx) {
      if (p.y === null) {
        if (current.length) segments.push(current);
        current = [];
      } else {
        if (current.length && p.x - current[current.length - 1].x > 1.01) {
          segments.push(current);
          current = [];
        }
        current.push({ x: X(p.x), y: Y(p.y), idx: idx });
      }
    });
    if (current.length) segments.push(current);

    /* área */
    segments.forEach(function (seg) {
      if (seg.length < 2) return;
      var d = seg.map(function (p, i) { return (i === 0 ? "M" : "L") + p.x.toFixed(1) + " " + p.y.toFixed(1); }).join(" ");
      var base = plot.top + plot.height;
      el("path", {
        d: d + " L" + seg[seg.length - 1].x.toFixed(1) + " " + base + " L" + seg[0].x.toFixed(1) + " " + base + " Z",
        class: "series-area", fill: color
      }, svg);
    });

    /* línea */
    segments.forEach(function (seg) {
      if (seg.length === 1) {
        el("circle", { cx: seg[0].x, cy: seg[0].y, r: 3.2, fill: lineColor, class: "series-dot" }, svg);
        return;
      }
      var d = seg.map(function (p, i) { return (i === 0 ? "M" : "L") + p.x.toFixed(1) + " " + p.y.toFixed(1); }).join(" ");
      el("path", { d: d, class: "series-line", stroke: lineColor }, svg);
      seg.forEach(function (p) {
        el("circle", { cx: p.x, cy: p.y, r: 2.5, fill: lineColor, class: "series-dot" }, svg);
      });
    });

    /* interacción */
    var xs = points.map(function (p) { return X(p.x); });
    var cross = el("line", { class: "crosshair", y1: plot.top, y2: plot.top + plot.height, x1: 0, x2: 0, visibility: "hidden" }, svg);
    var active = el("circle", { class: "active-dot", r: 5.2, cx: 0, cy: 0, fill: lineColor, visibility: "hidden" }, svg);
    var overlay = overlayFor(svg, plot);
    overlay.style.cursor = "crosshair";
    var activeIdx = null;

    function hourLabel(h) { return (h < 10 ? "0" : "") + h + ":00 LMST"; }
    function tipHtml(idx) {
      var p = points[idx];
      var body = '<div class="tip-row"><span>' + escapeHtml(seriesName) + "</span><span>" +
        (p.y === null ? "sin dato" : fmt(p.y, decimals) + " " + escapeHtml(unit)) + "</span></div>";
      if (opts.extraTip) body += opts.extraTip(p.raw);
      return '<div class="tip-title">' + hourLabel(p.x) + "</div>" + body;
    }
    function activate(idx, clientX, clientY) {
      activeIdx = idx;
      var p = points[idx];
      cross.setAttribute("x1", xs[idx]);
      cross.setAttribute("x2", xs[idx]);
      cross.setAttribute("visibility", "visible");
      if (p.y !== null) {
        active.setAttribute("cx", xs[idx]);
        active.setAttribute("cy", Y(p.y));
        active.setAttribute("visibility", "visible");
      } else {
        active.setAttribute("visibility", "hidden");
      }
      if (clientX === undefined) {
        var c = viewToClient(svg, W, H, xs[idx], p.y !== null ? Y(p.y) : plot.top + plot.height / 2);
        showTip(tipHtml(idx), c.x, c.y);
      } else {
        showTip(tipHtml(idx), clientX, clientY);
      }
    }
    function deactivate() {
      activeIdx = null;
      cross.setAttribute("visibility", "hidden");
      active.setAttribute("visibility", "hidden");
      hideTip();
    }
    overlay.addEventListener("pointermove", function (event) {
      var vx = pointerToView(svg, W, event.clientX);
      var idx = nearestIndex(xs, vx);
      activate(idx, event.clientX, event.clientY);
    });
    overlay.addEventListener("pointerdown", function (event) {
      var vx = pointerToView(svg, W, event.clientX);
      activate(nearestIndex(xs, vx), event.clientX, event.clientY);
    });
    overlay.addEventListener("pointerleave", deactivate);
    svg.addEventListener("keydown", function (event) {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft" && event.key !== "Home" && event.key !== "End" && event.key !== "Escape") return;
      if (event.key === "Escape") { deactivate(); return; }
      event.preventDefault();
      var idx = activeIdx === null ? 0 : activeIdx;
      if (event.key === "ArrowRight") idx = Math.min(points.length - 1, idx + 1);
      if (event.key === "ArrowLeft") idx = Math.max(0, idx - 1);
      if (event.key === "Home") idx = 0;
      if (event.key === "End") idx = points.length - 1;
      activate(idx);
    });
    svg.addEventListener("blur", deactivate);
  }

  /* ---------------------------------------------------------------- viento por hora */
  function windChart(container, opts) {
    var points = (opts.points || []).map(function (p) {
      function num(v) {
        if (v === null || v === undefined || v === "") return null;
        var n = Number(v);
        return isFinite(n) ? n : null;
      }
      return { x: Number(p.x), speed: num(p.speed), dir: num(p.dir) };
    }).sort(function (a, b) { return a.x - b.x; });
    var valid = points.filter(function (p) { return p.speed !== null; });
    if (!valid.length) {
      emptyState(container, "Sin viento en este sol", opts.emptyText || "No hay velocidad de viento válida para este sol.", 220);
      return;
    }

    var color = opts.color || "#1d1512";
    var lineColor = opts.inkColor || color;
    var W = widthOf(container, 520);
    var H = opts.height || 250;
    var narrow = W < 420;
    var m = { top: 18, right: 14, bottom: 28, left: narrow ? 34 : 42 };
    var plot = { left: m.left, top: m.top, width: W - m.left - m.right, height: H - m.top - m.bottom };
    var maxSpeed = Math.max.apply(null, valid.map(function (p) { return p.speed; }));
    var scale = niceScale(0, Math.max(maxSpeed, 1), narrow ? 3 : 4);
    scale.lo = 0;
    function X(h) { return plot.left + (h / (HOURS - 1)) * plot.width; }
    function Y(v) { return plot.top + (1 - (v - scale.lo) / (scale.hi - scale.lo)) * plot.height; }

    clear(container);
    var svg = el("svg", {
      viewBox: "0 0 " + W + " " + H, role: "img", tabindex: "0",
      "aria-label": "Velocidad y dirección del viento por hora LMST. Pulsa las flechas para recorrer las horas."
    }, container);

    scale.ticks.forEach(function (t) {
      var y = Y(t);
      el("line", { x1: plot.left, x2: plot.left + plot.width, y1: y, y2: y, class: "grid-line" }, svg);
      text(svg, plot.left - 8, y + 3.5, fmt(t, tickDecimals(scale.step)), { class: "ax-label", "text-anchor": "end" });
    });
    el("line", { x1: plot.left, x2: plot.left + plot.width, y1: plot.top + plot.height, y2: plot.top + plot.height, class: "axis-line" }, svg);

    var band = plot.width / HOURS;
    var barW = Math.max(3, Math.min(16, band * 0.56));
    var stepX = narrow ? 6 : 3;
    for (var h = 0; h < HOURS; h += stepX) {
      text(svg, X(h), plot.top + plot.height + 17, (h < 10 ? "0" : "") + h, { class: "ax-label", "text-anchor": "middle" });
    }
    if (!narrow) text(svg, plot.left + plot.width, plot.top + plot.height + 17, "h", { class: "ax-label", "text-anchor": "end" });

    points.forEach(function (p) {
      var x = X(p.x);
      var base = plot.top + plot.height;
      if (p.speed === null) {
        el("rect", { x: x - barW / 2, y: base - 2, width: barW, height: 2, rx: 1, class: "wind-bar is-null" }, svg);
      } else {
        var y = Y(p.speed);
        el("rect", { x: x - barW / 2, y: y, width: barW, height: Math.max(1, base - y), rx: Math.min(3, barW / 2), class: "wind-bar", fill: color }, svg);
      }
    });

    /* línea de velocidad */
    var segments = [];
    var current = [];
    points.forEach(function (p) {
      if (p.speed === null) { if (current.length) segments.push(current); current = []; }
      else current.push({ x: X(p.x), y: Y(p.speed) });
    });
    if (current.length) segments.push(current);
    segments.forEach(function (seg) {
      if (seg.length < 2) return;
      var d = seg.map(function (p, i) { return (i === 0 ? "M" : "L") + p.x.toFixed(1) + " " + p.y.toFixed(1); }).join(" ");
      el("path", { d: d, class: "series-line", stroke: lineColor, "stroke-width": 1.7 }, svg);
    });

    /* flechas de dirección (hacia donde sopla: dir + 180°) */
    points.forEach(function (p) {
      if (p.speed === null) return;
      var x = X(p.x);
      var y = Y(p.speed);
      el("circle", { cx: x, cy: y, r: 4.4, fill: lineColor, class: "series-dot" }, svg);
      if (p.dir !== null) {
        var g = el("g", { transform: "translate(" + x.toFixed(1) + " " + y.toFixed(1) + ") rotate(" + ((p.dir + 180) % 360).toFixed(1) + ")", "aria-hidden": "true" }, svg);
        g.style.pointerEvents = "none";
        el("path", { d: "M0 -8.5 V -13 M -3.2 -10.2 L 0 -13.4 L 3.2 -10.2", class: "wind-arrow" }, g);
      }
    });

    var xs = points.map(function (p) { return X(p.x); });
    var cross = el("line", { class: "crosshair", y1: plot.top, y2: plot.top + plot.height, x1: 0, x2: 0, visibility: "hidden" }, svg);
    var overlay = overlayFor(svg, plot);
    var activeIdx = null;

    function tipHtml(idx) {
      var p = points[idx];
      var heading = (p.x < 10 ? "0" : "") + p.x + ":00 LMST";
      var rows = [];
      rows.push(["Velocidad", p.speed === null ? "sin dato" : fmt(p.speed, 1) + " m/s"]);
      if (p.dir !== null) rows.push(["Dirección", fmt(p.dir, 0) + "° · " + compass(p.dir) + " (" + cardinalName(p.dir) + ")"]);
      else rows.push(["Dirección", "sin dato"]);
      return '<div class="tip-title">' + heading + "</div>" + tipRows(rows);
    }
    function activate(idx, clientX, clientY) {
      activeIdx = idx;
      cross.setAttribute("x1", xs[idx]);
      cross.setAttribute("x2", xs[idx]);
      cross.setAttribute("visibility", "visible");
      if (clientX === undefined) {
        var c = viewToClient(svg, W, H, xs[idx], plot.top + plot.height / 2);
        showTip(tipHtml(idx), c.x, c.y);
      } else {
        showTip(tipHtml(idx), clientX, clientY);
      }
    }
    function deactivate() {
      activeIdx = null;
      cross.setAttribute("visibility", "hidden");
      hideTip();
    }
    overlay.addEventListener("pointermove", function (event) {
      var vx = pointerToView(svg, W, event.clientX);
      activate(nearestIndex(xs, vx), event.clientX, event.clientY);
    });
    overlay.addEventListener("pointerdown", function (event) {
      var vx = pointerToView(svg, W, event.clientX);
      activate(nearestIndex(xs, vx), event.clientX, event.clientY);
    });
    overlay.addEventListener("pointerleave", deactivate);
    svg.addEventListener("keydown", function (event) {
      if (["ArrowRight", "ArrowLeft", "Home", "End", "Escape"].indexOf(event.key) === -1) return;
      if (event.key === "Escape") { deactivate(); return; }
      event.preventDefault();
      var idx = activeIdx === null ? 0 : activeIdx;
      if (event.key === "ArrowRight") idx = Math.min(points.length - 1, idx + 1);
      if (event.key === "ArrowLeft") idx = Math.max(0, idx - 1);
      if (event.key === "Home") idx = 0;
      if (event.key === "End") idx = points.length - 1;
      activate(idx);
    });
    svg.addEventListener("blur", deactivate);
  }

  /* ---------------------------------------------------------------- rosa de viento */
  function windRose(container, opts) {
    var readings = (opts.points || []).filter(function (p) {
      return p.dir !== null && p.dir !== undefined && p.dir !== "" && isFinite(Number(p.dir)) &&
        p.speed !== null && p.speed !== undefined && p.speed !== "" && isFinite(Number(p.speed));
    });
    if (!readings.length) {
      emptyState(container, opts.emptyTitle || "Sin dirección de viento", opts.emptyText || "No hay dirección y velocidad válidas en este sol.", 220);
      return;
    }

    var color = opts.color || "#1d1512";
    var lineColor = opts.inkColor || color;
    var SECTORS = 16;
    var STEP = 360 / SECTORS;
    var bins = [];
    for (var i = 0; i < SECTORS; i++) bins.push({ sum: 0, n: 0 });
    var total = 0, weighted = 0;
    readings.forEach(function (p) {
      var deg = ((Number(p.dir) % 360) + 360) % 360;
      var speed = Number(p.speed);
      var k = Math.round(deg / STEP) % SECTORS;
      bins[k].sum += speed;
      bins[k].n += 1;
      total += speed;
      weighted += 1;
    });
    var maxMean = 0, dominant = 0;
    bins.forEach(function (b, k) {
      b.mean = b.n ? b.sum / b.n : 0;
      if (b.mean > maxMean) { maxMean = b.mean; dominant = k; }
    });
    var scale = niceScale(0, Math.max(maxMean, 1), 3);
    scale.lo = 0;

    var W = widthOf(container, 420);
    var H = Math.max(232, Math.min(W, 286));
    var cx = W / 2, cy = H / 2 + 2;
    var R = Math.min(W, H) / 2 - 30;

    clear(container);
    var svg = el("svg", {
      viewBox: "0 0 " + W + " " + H, role: "img",
      "aria-label": "Rosa de viento: dirección predominante del " + cardinalName(dominant * STEP) +
        ", velocidad media " + fmt(total / weighted, 1) + " m/s en " + readings.length + " horas con dato."
    }, container);

    /* anillos y ejes */
    scale.ticks.forEach(function (t) {
      if (t <= 0) return;
      var r = (t / scale.hi) * R;
      el("circle", { cx: cx, cy: cy, r: r, class: "rose-ring" }, svg);
    });
    el("line", { x1: cx - R, x2: cx + R, y1: cy, y2: cy, class: "rose-axis" }, svg);
    el("line", { x1: cx, x2: cx, y1: cy - R, y2: cy + R, class: "rose-axis" }, svg);

    /* etiquetas de cardinales (O = Oeste) */
    text(svg, cx, cy - R - 11, "N", { class: "rose-cardinal", "text-anchor": "middle" });
    text(svg, cx, cy + R + 20, "S", { class: "rose-cardinal", "text-anchor": "middle" });
    text(svg, cx + R + 13, cy + 4, "E", { class: "rose-cardinal", "text-anchor": "middle" });
    text(svg, cx - R - 13, cy + 4, "O", { class: "rose-cardinal", "text-anchor": "middle" });

    /* ticks de velocidad sobre el eje norte */
    scale.ticks.forEach(function (t) {
      if (t <= 0) return;
      var r = (t / scale.hi) * R;
      text(svg, cx + 5, cy - r + 3.5, fmt(t, tickDecimals(scale.step)), { class: "ax-label", "text-anchor": "start" });
    });

    function pt(radius, deg) {
      var rad = (deg * Math.PI) / 180;
      return [cx + radius * Math.sin(rad), cy - radius * Math.cos(rad)];
    }

    var innerR = 5;
    bins.forEach(function (b, k) {
      if (!b.n) return;
      var center = k * STEP;
      var half = STEP * 0.39;
      var r1 = Math.max(innerR + 2, (b.mean / scale.hi) * R);
      var a0 = center - half, a1 = center + half;
      var p0 = pt(innerR, a0), p1 = pt(r1, a0), p2 = pt(r1, a1), p3 = pt(innerR, a1);
      var large = (a1 - a0) > 180 ? 1 : 0;
      var d = [
        "M" + p0[0].toFixed(2) + " " + p0[1].toFixed(2),
        "L" + p1[0].toFixed(2) + " " + p1[1].toFixed(2),
        "A" + r1.toFixed(2) + " " + r1.toFixed(2) + " 0 " + large + " 1 " + p2[0].toFixed(2) + " " + p2[1].toFixed(2),
        "L" + p3[0].toFixed(2) + " " + p3[1].toFixed(2),
        "A" + innerR + " " + innerR + " 0 " + large + " 0 " + p0[0].toFixed(2) + " " + p0[1].toFixed(2),
        "Z"
      ].join(" ");
      var petal = el("path", { d: d, class: "rose-petal", fill: lineColor, tabindex: "0", role: "img",
        "aria-label": "Del " + cardinalName(center) + ": " + fmt(b.mean, 1) + " m/s de media en " + b.n + " horas" }, svg);
      function show(clientX, clientY) {
        var heading = "Viento del " + cardinalName(center) + " (" + compass(center) + ")";
        var rows = [
          ["Velocidad media", fmt(b.mean, 1) + " m/s"],
          ["Dirección media", fmt(center, 0) + "°"],
          ["Horas con dato", String(b.n)]
        ];
        showTip('<div class="tip-title">' + heading + "</div>" + tipRows(rows), clientX, clientY);
      }
      petal.addEventListener("pointermove", function (event) { show(event.clientX, event.clientY); });
      petal.addEventListener("pointerleave", hideTip);
      petal.addEventListener("focus", function () {
        var c = viewToClient(svg, W, H, cx + (r1 * 0.7) * Math.sin((center * Math.PI) / 180), cy - (r1 * 0.7) * Math.cos((center * Math.PI) / 180));
        show(c.x, c.y);
      });
      petal.addEventListener("blur", hideTip);
    });

    el("circle", { cx: cx, cy: cy, r: 3.4, class: "rose-center" }, svg);
  }

  /* ---------------------------------------------------------------- tendencia entre sols */
  function trendChart(container, opts) {
    var pts = (opts.points || []).filter(function (p) {
      return p.value !== null && p.value !== undefined && p.value !== "" && isFinite(Number(p.value));
    }).map(function (p) {
      return {
        sol: Number(p.sol),
        value: Number(p.value),
        lo: p.lo === null || p.lo === undefined ? null : Number(p.lo),
        hi: p.hi === null || p.hi === undefined ? null : Number(p.hi)
      };
    });
    if (!pts.length) {
      emptyState(container, "Sin datos", opts.emptyText || "No hay valores válidos en los sols ingeridos.", 150);
      return;
    }

    var color = opts.color || "#1d1512";
    var lineColor = opts.inkColor || color;
    var unit = opts.unit || "";
    var decimals = opts.decimals === undefined ? 1 : opts.decimals;
    var W = widthOf(container, 340);
    var H = 158;
    var m = { top: 12, right: 10, bottom: 26, left: 40 };
    var plot = { left: m.left, top: m.top, width: W - m.left - m.right, height: H - m.top - m.bottom };
    var n = pts.length;

    var allVals = [];
    pts.forEach(function (p) {
      allVals.push(p.value);
      if (p.lo !== null) allVals.push(p.lo);
      if (p.hi !== null) allVals.push(p.hi);
    });
    var scale = niceScale(Math.min.apply(null, allVals), Math.max.apply(null, allVals), 3);
    function X(i) { return plot.left + ((i + 0.5) / n) * plot.width; }
    function Y(v) { return plot.top + (1 - (v - scale.lo) / (scale.hi - scale.lo)) * plot.height; }

    clear(container);
    var svg = el("svg", {
      viewBox: "0 0 " + W + " " + H, role: "img",
      "aria-label": (opts.title || "Tendencia") + " por sol. " + pts.map(function (p) { return "sol " + p.sol + ": " + fmt(p.value, decimals) + " " + unit; }).join("; ")
    }, container);

    scale.ticks.forEach(function (t) {
      var y = Y(t);
      el("line", { x1: plot.left, x2: plot.left + plot.width, y1: y, y2: y, class: "grid-line" }, svg);
      text(svg, plot.left - 7, y + 3.5, fmt(t, tickDecimals(scale.step)), { class: "ax-label", "text-anchor": "end", "font-size": "11.2" });
    });
    el("line", { x1: plot.left, x2: plot.left + plot.width, y1: plot.top + plot.height, y2: plot.top + plot.height, class: "axis-line" }, svg);

    /* etiquetas de sol (saltando si no caben) */
    var maxLabels = Math.max(3, Math.floor(plot.width / 36));
    var labelStep = Math.ceil(n / maxLabels);
    pts.forEach(function (p, i) {
      var isCurrent = p.sol === opts.currentSol;
      if (i % labelStep !== 0 && !isCurrent) return;
      text(svg, X(i), plot.top + plot.height + 17, String(p.sol), {
        class: "ax-label" + (isCurrent ? " ax-label-strong" : ""), "text-anchor": "middle", "font-size": "11.2"
      });
    });

    pts.forEach(function (p, i) {
      var x = X(i);
      var isCurrent = p.sol === opts.currentSol;
      if (p.lo !== null && p.hi !== null && p.hi > p.lo) {
        var yHi = Y(p.hi), yLo = Y(p.lo);
        el("rect", {
          x: x - 2.5, y: yHi, width: 5, height: Math.max(2, yLo - yHi), rx: 2.5,
          fill: lineColor, "fill-opacity": isCurrent ? 0.3 : 0.14
        }, svg);
      }
      if (isCurrent) {
        el("circle", { cx: x, cy: Y(p.value), r: 9, fill: "none", stroke: lineColor, "stroke-width": 1.2, "stroke-opacity": 0.5 }, svg);
      }
      el("circle", { cx: x, cy: Y(p.value), r: isCurrent ? 5 : 3.6, fill: lineColor, class: "trend-dot" }, svg);
      var hit = el("rect", {
        x: x - plot.width / n / 2, y: plot.top, width: plot.width / n, height: plot.height,
        class: "trend-hit", tabindex: "0", role: "button",
        "aria-label": "Abrir sol " + p.sol + ": " + (opts.title || "valor") + " " + fmt(p.value, decimals) + " " + unit
      }, svg);
      var rows = [[opts.title || "Media", fmt(p.value, decimals) + " " + unit]];
      if (p.lo !== null && p.hi !== null) rows.push([opts.rangeLabel || "Mín – máx", fmt(p.lo, decimals) + " – " + fmt(p.hi, decimals) + " " + unit]);
      var html = '<div class="tip-title">Sol ' + p.sol + (isCurrent ? " · seleccionado" : "") + "</div>" + tipRows(rows);
      hit.addEventListener("pointermove", function (event) { showTip(html, event.clientX, event.clientY); });
      hit.addEventListener("pointerleave", hideTip);
      hit.addEventListener("focus", function () {
        var c = viewToClient(svg, W, H, x, Y(p.value));
        showTip(html, c.x, c.y);
      });
      hit.addEventListener("blur", hideTip);
      hit.addEventListener("click", function () { if (opts.onSelect) opts.onSelect(p.sol); });
      hit.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          if (opts.onSelect) opts.onSelect(p.sol);
        }
      });
    });
  }

  /* ---------------------------------------------------------------- minigráfica del ticket */
  function sparkline(container, opts) {
    var pts = (opts.points || []).map(function (p) {
      var y = p.y === null || p.y === undefined || p.y === "" ? null : Number(p.y);
      return { x: Number(p.x), y: y !== null && isFinite(y) ? y : null };
    }).sort(function (a, b) { return a.x - b.x; });
    var valid = pts.filter(function (p) { return p.y !== null; });
    clear(container);
    if (!valid.length) return;
    var W = Math.max(220, widthOf(container, 340));
    var H = 54;
    var pad = 6;
    var ys = valid.map(function (p) { return p.y; });
    var min = Math.min.apply(null, ys), max = Math.max.apply(null, ys);
    if (min === max) { min -= 1; max += 1; }
    function X(x) { return pad + (x / 23) * (W - pad * 2); }
    function Y(y) { return pad + (1 - (y - min) / (max - min)) * (H - pad * 2); }
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, "aria-hidden": "true", focusable: "false" }, container);
    var segments = [], current = [];
    pts.forEach(function (p) {
      if (p.y === null) { if (current.length) segments.push(current); current = []; }
      else {
        if (current.length && p.x - current[current.length - 1].x > 1.01) { segments.push(current); current = []; }
        current.push(p);
      }
    });
    if (current.length) segments.push(current);
    segments.forEach(function (seg) {
      if (seg.length < 2) return;
      var d = seg.map(function (p, i) { return (i === 0 ? "M" : "L") + X(p.x).toFixed(1) + " " + Y(p.y).toFixed(1); }).join(" ");
      el("path", { d: d + " L" + X(seg[seg.length - 1].x).toFixed(1) + " " + H + " L" + X(seg[0].x).toFixed(1) + " " + H + " Z", fill: opts.color || "#1d1512", "fill-opacity": 0.1 }, svg);
      el("path", { d: d, fill: "none", stroke: opts.inkColor || opts.color || "#1d1512", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
    });
  }

  window.OxidoCharts = {
    lineChart: lineChart,
    windChart: windChart,
    windRose: windRose,
    trendChart: trendChart,
    sparkline: sparkline,
    emptyState: emptyState,
    showTip: showTip,
    hideTip: hideTip,
    tipRows: tipRows,
    fmt: fmt,
    fmtInt: fmtInt,
    compass: compass,
    cardinalName: cardinalName,
    escapeHtml: escapeHtml
  };
})();
