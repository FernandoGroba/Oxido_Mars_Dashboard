/* ÓXIDO — portada: puesto de escucha.
   Minigráfica «Vista» (temperatura / presión / viento), orbe del ciclo diurno,
   salto entre sols de la muestra y curva diurna destacada. */
(function () {
  "use strict";

  var C = window.OxidoCharts;
  var NS = "http://www.w3.org/2000/svg";
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var $ = function (id) { return document.getElementById(id); };

  function num(value, decimals) { return C ? C.fmt(value, decimals === undefined ? 1 : decimals) : (value === null || value === undefined ? "—" : String(value)); }
  function hourOf(lmst) {
    var n = parseInt(String(lmst || "0").slice(0, 2), 10);
    return isFinite(n) ? Math.max(0, Math.min(23, n)) : 0;
  }
  function hh(h) { return (h < 10 ? "0" : "") + h + ":00"; }
  function isNum(v) { return v !== null && v !== undefined && v !== "" && isFinite(Number(v)); }
  function cssVar(node, name, fallback) {
    var value = getComputedStyle(node).getPropertyValue(name).trim();
    return value || fallback;
  }
  function getJSON(url) {
    return fetch(url, { headers: { Accept: "application/json" } }).then(function (response) {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.json();
    });
  }

  var CARDINALS = ["norte", "noreste", "este", "sureste", "sur", "suroeste", "oeste", "noroeste"];
  function cardinalName(deg) {
    if (!isNum(deg)) return "";
    var norm = ((Number(deg) % 360) + 360) % 360;
    return CARDINALS[Math.round(norm / 45) % 8];
  }

  var VARS = {
    temp: {
      label: "Temperatura", unit: "°C", name: "temperatura",
      value: function (r) { return r.temp_c; },
      hours: function (s) { return s.temp_hours; },
      avg: function (s) { return s.temp_avg; },
      min: function (s) { return s.temp_min; },
      max: function (s) { return s.temp_max; }
    },
    pressure: {
      label: "Presión", unit: "Pa", name: "presión",
      value: function (r) { return r.pressure_pa; },
      hours: function (s) { return s.pressure_hours; },
      avg: function (s) { return s.pressure_avg; },
      min: function (s) { return s.pressure_min; },
      max: function (s) { return s.pressure_max; }
    },
    wind: {
      label: "Viento", unit: "m/s", name: "viento",
      value: function (r) { return r.wind_speed_mps; },
      hours: function (s) { return s.wind_hours; },
      avg: function (s) { return s.wind_avg; },
      min: function (s) { return s.wind_min; },
      max: function (s) { return s.wind_max; }
    }
  };

  var HINTS = {
    M2020: "MEDA solo publica viento derivado (DER_WS) para los sols 36–315.",
    MSL: "REMS no reporta viento válido en este sol.",
    InSight: "Los archivos TWINS derivados cubren solo una ventana del sol."
  };

  /* ---------------------------------------------------------------- minigráfica de «Vista» */
  var gradSeq = 0;

  function seriesOf(readings, variable) {
    var spec = VARS[variable];
    var byHour = {};
    readings.forEach(function (r) {
      var v = spec.value(r);
      if (isNum(v)) byHour[hourOf(r.lmst)] = Number(v);
    });
    var pts = [];
    for (var h = 0; h < 24; h++) {
      pts.push({ x: h, y: Object.prototype.hasOwnProperty.call(byHour, h) ? byHour[h] : null });
    }
    return pts;
  }

  function smoothPath(points, xOf, yOf, clampLo, clampHi) {
    if (!points.length) return "";
    if (points.length === 1) return "M" + xOf(points[0].x).toFixed(1) + " " + yOf(points[0].y).toFixed(1);
    var d = "M" + xOf(points[0].x).toFixed(1) + " " + yOf(points[0].y).toFixed(1);
    for (var i = 0; i < points.length - 1; i++) {
      var p0 = points[i - 1] || points[i];
      var p1 = points[i];
      var p2 = points[i + 1];
      var p3 = points[i + 2] || p2;
      var c1x = p1.x + (p2.x - p0.x) / 6;
      var c1y = p1.y + (p2.y - p0.y) / 6;
      var c2x = p2.x - (p3.x - p1.x) / 6;
      var c2y = p2.y - (p3.y - p1.y) / 6;
      var lo = Math.min(p1.y, p2.y), hi = Math.max(p1.y, p2.y);
      c1y = Math.max(lo, Math.min(hi, c1y));
      c2y = Math.max(lo, Math.min(hi, c2y));
      d += " C" + xOf(c1x).toFixed(1) + " " + yOf(c1y).toFixed(1) + " " +
        xOf(c2x).toFixed(1) + " " + yOf(c2y).toFixed(1) + " " +
        xOf(p2.x).toFixed(1) + " " + yOf(p2.y).toFixed(1);
    }
    return d;
  }

  function drawMini(host, readings, variable, animate, sol) {
    if (!host) return;
    var spec = VARS[variable];
    var pts = seriesOf(readings, variable);
    var valid = pts.filter(function (p) { return p.y !== null; });
    while (host.firstChild) host.removeChild(host.firstChild);

    if (!valid.length) {
      var empty = document.createElement("p");
      empty.className = "mini-empty";
      empty.textContent = "Sin " + spec.name + " en este sol";
      host.appendChild(empty);
      return;
    }

    var W = 256, H = 96, padX = 5, padTop = 16, padBottom = 10;
    var lo = Math.min.apply(null, valid.map(function (p) { return p.y; }));
    var hi = Math.max.apply(null, valid.map(function (p) { return p.y; }));
    var span = hi - lo;
    if (span < 0.0001) span = Math.max(Math.abs(hi), 1);
    var yLo = lo - span * 0.1;
    var yHi = hi + span * 0.12;
    function xOf(h) { return padX + (h / 23) * (W - padX * 2); }
    function yOf(v) { return padTop + (1 - (v - yLo) / (yHi - yLo)) * (H - padTop - padBottom); }

    // segmentos continuos (cortan en horas sin dato)
    var segments = [], current = [];
    pts.forEach(function (p) {
      if (p.y === null) { if (current.length) segments.push(current); current = []; }
      else { current.push({ x: p.x, y: p.y }); }
    });
    if (current.length) segments.push(current);

    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", spec.label + " por hora LMST en el sol " + sol + ": mínima " +
      num(lo) + " " + spec.unit + ", máxima " + num(hi) + " " + spec.unit + " en " + valid.length + " de 24 horas con dato.");
    if (animate && !reduceMotion) svg.classList.add("mini-swap");

    var defs = document.createElementNS(NS, "defs");
    var gid = "mini-grad-" + (++gradSeq);
    var grad = document.createElementNS(NS, "linearGradient");
    grad.setAttribute("id", gid);
    grad.setAttribute("x1", "0"); grad.setAttribute("y1", "0"); grad.setAttribute("x2", "0"); grad.setAttribute("y2", "1");
    [["0", "#ffd387", ".66"], [".55", "#ffb44e", ".24"], ["1", "#ff9a2e", "0"]].forEach(function (stop) {
      var node = document.createElementNS(NS, "stop");
      node.setAttribute("offset", stop[0]);
      node.setAttribute("stop-color", stop[1]);
      node.setAttribute("stop-opacity", stop[2]);
      grad.appendChild(node);
    });
    defs.appendChild(grad);
    svg.appendChild(defs);

    var base = H - 1;
    var baseline = document.createElementNS(NS, "line");
    baseline.setAttribute("x1", "0"); baseline.setAttribute("x2", String(W));
    baseline.setAttribute("y1", String(base)); baseline.setAttribute("y2", String(base));
    baseline.setAttribute("class", "mini-baseline");
    svg.appendChild(baseline);

    segments.forEach(function (seg) {
      var line = smoothPath(seg, xOf, yOf);
      if (seg.length > 1) {
        var area = document.createElementNS(NS, "path");
        area.setAttribute("d", line + " L" + xOf(seg[seg.length - 1].x).toFixed(1) + " " + base + " L" + xOf(seg[0].x).toFixed(1) + " " + base + " Z");
        area.setAttribute("fill", "url(#" + gid + ")");
        area.setAttribute("class", "mini-area");
        svg.appendChild(area);
      }
      var path = document.createElementNS(NS, "path");
      path.setAttribute("d", line);
      path.setAttribute("class", "mini-line");
      path.setAttribute("vector-effect", "non-scaling-stroke");
      svg.appendChild(path);
    });

    // punto culminante: máximo de la serie (o el único dato)
    var peak = valid.reduce(function (best, p) { return p.y > best.y ? p : best; }, valid[0]);
    var halo = document.createElementNS(NS, "circle");
    halo.setAttribute("cx", xOf(peak.x).toFixed(1)); halo.setAttribute("cy", yOf(peak.y).toFixed(1));
    halo.setAttribute("r", "8.5"); halo.setAttribute("fill", "rgba(255, 186, 86, .24)");
    svg.appendChild(halo);
    var dot = document.createElementNS(NS, "circle");
    dot.setAttribute("cx", xOf(peak.x).toFixed(1)); dot.setAttribute("cy", yOf(peak.y).toFixed(1));
    dot.setAttribute("r", "3.6"); dot.setAttribute("class", "mini-dot");
    dot.setAttribute("vector-effect", "non-scaling-stroke");
    svg.appendChild(dot);

    host.appendChild(svg);
  }

  /* ---------------------------------------------------------------- orbe del ciclo diurno */
  function drawOrb(summary, readings, missionId) {
    var ticks = $("orb-ticks");
    var arc = $("orb-arc");
    var tempHours = {};
    (readings || []).forEach(function (r) {
      if (isNum(r.temp_c)) tempHours[hourOf(r.lmst)] = true;
    });

    if (ticks) {
      while (ticks.firstChild) ticks.removeChild(ticks.firstChild);
      for (var h = 0; h < 24; h++) {
        var angle = (h / 24) * Math.PI * 2;
        var major = h % 6 === 0;
        var r1 = 104, r2 = major ? 113 : 108.5;
        var line = document.createElementNS(NS, "line");
        line.setAttribute("x1", (120 + r1 * Math.sin(angle)).toFixed(2));
        line.setAttribute("y1", (120 - r1 * Math.cos(angle)).toFixed(2));
        line.setAttribute("x2", (120 + r2 * Math.sin(angle)).toFixed(2));
        line.setAttribute("y2", (120 - r2 * Math.cos(angle)).toFixed(2));
        line.setAttribute("class", (major ? "is-major" : "") + (tempHours[h] ? " is-lit" : ""));
        ticks.appendChild(line);
      }
    }

    if (arc) {
      var circumference = 2 * Math.PI * 98;
      var hours = Math.max(0, Math.min(24, Number(summary && summary.temp_hours) || 0));
      if (!Object.keys(tempHours).length) hours = 0;
      var frac = hours / 24;
      arc.style.strokeDasharray = (frac * circumference).toFixed(1) + " 999";
    }

    var badge = $("orb-badge");
    if (badge) {
      var cover = Math.max(Number(summary && summary.temp_hours) || 0, Number(summary && summary.pressure_hours) || 0, Number(summary && summary.wind_hours) || 0);
      badge.textContent = cover + "/24 h";
    }
    var value = $("orb-value");
    if (value) value.textContent = summary && isNum(summary.temp_avg) ? num(summary.temp_avg) : "—";
    var orb = document.querySelector(".orb");
    if (orb) orb.setAttribute("aria-label", "Temperatura media del sol: " + (summary && isNum(summary.temp_avg) ? num(summary.temp_avg) + " °C" : "sin dato"));
  }

  /* ---------------------------------------------------------------- arranque */
  function init() {
    if (!C) return;
    var dataNode = $("hero-data");
    var hero = null;
    if (dataNode) { try { hero = JSON.parse(dataNode.textContent); } catch (e) { hero = null; } }

    var chartHost = $("landing-chart");
    var caption = $("landing-chart-caption");
    var miniHost = $("hero-chart");
    var tabs = Array.prototype.slice.call(document.querySelectorAll("#hero-tabs .seg-tab"));
    var lastMain = null;
    var lastWidth = 0;

    var state = {
      mission: hero ? hero.mission : null,
      meta: hero ? hero.meta : null,
      sol: hero ? hero.sol : null,
      summary: hero ? hero.summary : null,
      readings: hero ? hero.readings || [] : [],
      sols: hero && hero.sols ? hero.sols.map(function (s) { return s.sol; }) : [],
      index: hero ? hero.index : 0,
      variable: "temp",
      busy: false
    };

    /* -------- gráfica grande de temperatura (#sol) -------- */
    function drawMain(readings, sol) {
      if (!chartHost) return;
      var color = cssVar(chartHost, "--mc", "#f2a516");
      var ink = cssVar(chartHost, "--mc-ink", "#ffc36b");
      var points = (readings || []).map(function (r) { return { x: hourOf(r.lmst), y: r.temp_c }; });
      var valid = points.filter(function (p) { return isNum(p.y); });
      var label = "Temperatura horaria en " + (state.meta ? state.meta.rover : state.mission) + ", sol " + sol;
      if (valid.length) {
        var min = Math.min.apply(null, valid.map(function (p) { return p.y; }));
        var max = Math.max.apply(null, valid.map(function (p) { return p.y; }));
        label += ": mínima " + C.fmt(min, 1) + " °C, máxima " + C.fmt(max, 1) + " °C en " + valid.length + " horas con dato";
      }
      lastMain = { readings: readings, sol: sol };
      if (chartHost.dataset.mission !== state.mission) chartHost.dataset.mission = state.mission;
      chartHost.dataset.sol = String(sol);
      chartHost.style.setProperty("--mc", color);
      chartHost.style.setProperty("--mc-ink", ink);
      C.lineChart(chartHost, {
        points: points,
        color: color,
        inkColor: ink,
        unit: "°C",
        decimals: 1,
        seriesName: "Temperatura",
        nightBands: true,
        height: 272,
        ariaLabel: label + ". Pulsa las flechas para recorrer las horas.",
        emptyTitle: "Sin temperatura en este sol",
        emptyText: "Este sol no tiene lecturas válidas de temperatura."
      });
      if (caption) {
        if (valid.length) {
          var times = (readings || []).filter(function (r) { return isNum(r.temp_c); }).map(function (r) { return r.lmst; });
          var mn = Math.min.apply(null, valid.map(function (p) { return p.y; }));
          var mx = Math.max.apply(null, valid.map(function (p) { return p.y; }));
          caption.textContent = "Sol " + sol + " · " + valid.length + " de 24 horas con dato (" + times[0] + "–" + times[times.length - 1] +
            ") · mín " + C.fmt(mn, 1) + " °C · máx " + C.fmt(mx, 1) + " °C. Pasa el cursor o toca la curva.";
        } else {
          caption.textContent = "Media horaria LMST en °C. Pasa el cursor o toca la curva para ver cada hora.";
        }
      }
    }

    /* -------- «Vista»: pestañas, minigráfica, cifras y nota -------- */
    function statsHtml(variable, pts) {
      var spec = VARS[variable];
      var valid = pts.filter(function (p) { return p.y !== null; });
      var min = valid.length ? Math.min.apply(null, valid.map(function (p) { return p.y; })) : null;
      var max = valid.length ? Math.max.apply(null, valid.map(function (p) { return p.y; })) : null;
      var avg = state.summary ? spec.avg(state.summary) : null;
      if (!isNum(avg) && valid.length) avg = valid.reduce(function (a, p) { return a + p.y; }, 0) / valid.length;
      return {
        min: isNum(min) ? C.fmt(min, 1) + " " + spec.unit : "—",
        max: isNum(max) ? C.fmt(max, 1) + " " + spec.unit : "—",
        avg: isNum(avg) ? C.fmt(avg, 1) + " " + spec.unit : "—"
      };
    }

    function noteFor(variable, readings) {
      var s = state.summary || {};
      var spec = VARS[variable];
      var pts = seriesOf(readings, variable);
      var valid = pts.filter(function (p) { return p.y !== null; });
      if (!valid.length) {
        if (variable === "wind") return "Sin viento derivado en este sol. " + (HINTS[state.mission] || "Prueba otro sol de la muestra.");
        return "Sin " + spec.name + " válida en este sol.";
      }
      var maxP = valid.reduce(function (b, p) { return p.y > b.y ? p : b; }, valid[0]);
      var minP = valid.reduce(function (b, p) { return p.y < b.y ? p : b; }, valid[0]);
      if (variable === "wind") {
        var dir = s.wind_dir_mean;
        var dirText = isNum(dir) ? "Viento predominante del " + cardinalName(dir) + " (" + C.fmt(dir, 0) + "°). " : "";
        var avg = s.wind_avg;
        return dirText + (isNum(avg) ? "Media " + C.fmt(avg, 1) + " m/s · " : "") +
          "máx. " + C.fmt(maxP.y, 1) + " m/s a las " + hh(maxP.x) + " LMST.";
      }
      return "Máx. " + C.fmt(maxP.y, 1) + " " + spec.unit + " a las " + hh(maxP.x) + " LMST · mín. " +
        C.fmt(minP.y, 1) + " " + spec.unit + " a las " + hh(minP.x) + " LMST.";
    }

    function renderVista(animate) {
      var variable = state.variable;
      var spec = VARS[variable];
      var readings = state.readings || [];
      var s = state.summary || {};
      var pts = seriesOf(readings, variable);
      var valid = pts.filter(function (p) { return p.y !== null; });

      drawMini(miniHost, readings, variable, animate, state.sol);

      var hours = isNum(spec.hours(s)) ? Number(spec.hours(s)) : valid.length;
      var cap = $("hero-vista-cap");
      if (cap) cap.textContent = "Serie horaria LMST · " + hours + "/24 h con dato";

      var st = statsHtml(variable, pts);
      if ($("hero-min")) $("hero-min").textContent = st.min;
      if ($("hero-max")) $("hero-max").textContent = st.max;
      if ($("hero-avg")) $("hero-avg").textContent = st.avg;

      var note = $("hero-note");
      if (note) {
        var text = noteFor(variable, readings);
        note.textContent = text;
        note.hidden = !text;
      }
      var panelChart = $("hero-chart");
      if (panelChart) panelChart.setAttribute("aria-labelledby", "hero-tab-" + variable);
    }

    function setVariable(variable, focus) {
      if (!VARS[variable]) return;
      state.variable = variable;
      tabs.forEach(function (tab) {
        var on = tab.dataset.variable === variable;
        tab.classList.toggle("is-active", on);
        tab.setAttribute("aria-selected", on ? "true" : "false");
        tab.tabIndex = on ? 0 : -1;
        if (on && focus) tab.focus();
      });
      renderVista(true);
    }

    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () { setVariable(tab.dataset.variable, false); });
      tab.addEventListener("keydown", function (event) {
        var keys = ["ArrowRight", "ArrowLeft", "Home", "End"];
        if (keys.indexOf(event.key) === -1) return;
        event.preventDefault();
        var idx = tabs.indexOf(tab);
        if (event.key === "ArrowRight") idx = (idx + 1) % tabs.length;
        if (event.key === "ArrowLeft") idx = (idx - 1 + tabs.length) % tabs.length;
        if (event.key === "Home") idx = 0;
        if (event.key === "End") idx = tabs.length - 1;
        setVariable(tabs[idx].dataset.variable, true);
      });
    });

    /* -------- pintar todo el héroe para un sol -------- */
    function paintHero(animate) {
      var s = state.summary || {};
      var m = state.meta || {};
      var cover = Math.max(Number(s.temp_hours) || 0, Number(s.pressure_hours) || 0, Number(s.wind_hours) || 0);

      if ($("hero-windmax")) $("hero-windmax").textContent = isNum(s.wind_max) ? num(s.wind_max) : "—";
      if ($("hero-windmax-unit")) $("hero-windmax-unit").hidden = !isNum(s.wind_max);
      if ($("hero-tempmax")) $("hero-tempmax").textContent = isNum(s.temp_max) ? num(s.temp_max) : "—";
      if ($("hero-pavg")) $("hero-pavg").textContent = isNum(s.pressure_avg) ? num(s.pressure_avg) : "—";
      if ($("hero-coverage")) $("hero-coverage").textContent = cover;

      if ($("hero-orb-cap")) $("hero-orb-cap").textContent = "Sol " + state.sol + " · " + (m.rover || "") + " · " + (m.instrument || "");
      if ($("hero-sol-chip")) $("hero-sol-chip").textContent = "Sol " + state.sol;
      if ($("hero-sol-index")) $("hero-sol-index").textContent = (state.index + 1) + " / " + state.sols.length;
      if ($("hero-sol-inline")) $("hero-sol-inline").textContent = state.sol;
      if ($("hero-prev")) $("hero-prev").disabled = state.index <= 0;
      if ($("hero-next")) $("hero-next").disabled = state.index >= state.sols.length - 1;
      var cta = $("hero-cta");
      if (cta) cta.setAttribute("href", "/dashboard?mision=" + encodeURIComponent(state.mission) + "&sol=" + encodeURIComponent(state.sol));
      if ($("demo-sol")) $("demo-sol").textContent = state.sol;

      drawOrb(s, state.readings, state.mission);
      renderVista(!!animate);
      drawMain(state.readings, state.sol);
    }

    function goToIndex(target) {
      if (state.busy || target < 0 || target >= state.sols.length || target === state.index) return;
      state.busy = true;
      var sol = state.sols[target];
      if ($("hero-prev")) $("hero-prev").disabled = true;
      if ($("hero-next")) $("hero-next").disabled = true;
      getJSON("/api/missions/" + encodeURIComponent(state.mission) + "/sols/" + encodeURIComponent(sol))
        .then(function (detail) {
          state.index = target;
          state.sol = detail.sol;
          state.summary = detail.summary || {};
          state.readings = detail.readings || [];
          state.busy = false;
          paintHero(true);
        })
        .catch(function () {
          state.busy = false;
          if ($("hero-prev")) $("hero-prev").disabled = state.index <= 0;
          if ($("hero-next")) $("hero-next").disabled = state.index >= state.sols.length - 1;
          var note = $("hero-note");
          if (note) { note.textContent = "No se pudo cargar el sol " + sol + ". Comprueba la conexión e inténtalo de nuevo."; note.hidden = false; }
        });
    }

    if ($("hero-prev")) $("hero-prev").addEventListener("click", function () { goToIndex(state.index - 1); });
    if ($("hero-next")) $("hero-next").addEventListener("click", function () { goToIndex(state.index + 1); });

    if (hero) {
      paintHero(false);
    } else if (chartHost && chartHost.dataset.mission && chartHost.dataset.sol) {
      // sin sol destacado en el HTML (base vacía): se mantiene la curva si hay datos
      getJSON("/api/missions/" + encodeURIComponent(chartHost.dataset.mission) + "/sols/" + encodeURIComponent(chartHost.dataset.sol))
        .then(function (data) { state.summary = data.summary || {}; state.readings = data.readings || []; drawMain(state.readings, data.sol); })
        .catch(function () { C.emptyState(chartHost, "No se pudo cargar la serie", "Comprueba que el servidor esté en marcha y recarga la página."); });
    }

    /* -------- redibujo al cambiar el ancho -------- */
    if (chartHost && window.ResizeObserver) {
      lastWidth = chartHost.clientWidth;
      var timer = null;
      var observer = new ResizeObserver(function () {
        clearTimeout(timer);
        timer = setTimeout(function () {
          var w = chartHost.clientWidth;
          if (lastMain && Math.abs(w - lastWidth) > 12) {
            lastWidth = w;
            drawMain(lastMain.readings, lastMain.sol);
          }
        }, 140);
      });
      observer.observe(chartHost);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
