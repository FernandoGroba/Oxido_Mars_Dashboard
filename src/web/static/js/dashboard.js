/* ÓXIDO — panel: estado, carga de datos, gráficas SVG, tabla y fuentes. */
(function () {
  "use strict";

  var C = window.OxidoCharts;
  var root = document.getElementById("dash");
  if (!root || !C) return;

  var initial;
  try {
    initial = JSON.parse(root.dataset.initial);
  } catch (error) {
    return;
  }

  var $ = function (id) { return document.getElementById(id); };
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var state = {
    missions: {},
    order: [],
    summaries: {},
    missionId: null,
    meta: null,
    sol: null,
    sols: [],
    solData: null,
    sources: [],
    seq: 0
  };

  (initial.missions || []).forEach(function (bundle) {
    state.missions[bundle.id] = bundle;
    state.order.push(bundle.id);
  });

  var HINTS = {
    M2020: "MEDA solo publica viento derivado (DER_WS) para los sols 36–315. Elige un sol marcado como «viento».",
    MSL: "REMS no reporta viento válido en este sol. Prueba un sol marcado como «viento» o consulta la tabla.",
    InSight: "Los archivos TWINS derivados cubren solo una ventana del sol; prueba otro sol de la muestra."
  };
  var PRODUCT_LABEL = {
    temperature: "Temperatura",
    pressure: "Presión",
    wind: "Viento",
    weather: "Paquete meteorológico",
    temperature_wind: "Temperatura y viento"
  };

  /* Código corto del producto PDS a partir del nombre del archivo. */
  function shortProduct(file) {
    var up = String(file || "").toUpperCase();
    var MEDA = /_(CAL_ATS|DER_PS|DER_WS)_/.exec(up);
    if (MEDA) return MEDA[1];
    if (up.indexOf("TWINS_") === 0) return "TWINS";
    if (up.indexOf("PS_CALIB_") === 0) return "PS";
    if (/RMD\d+/.test(up)) return "MOD RDR";
    return String(file || "");
  }
  var MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

  /* ---------------------------------------------------------------- utilidades */
  function esc(value) { return C.escapeHtml(value); }
  function num(value) { return C.fmt(value, 1); }
  function hourOf(lmst) { var n = parseInt(String(lmst || "0").slice(0, 2), 10); return isFinite(n) ? n : 0; }
  function hh(h) { return (h < 10 ? "0" : "") + h + ":00"; }

  function parseUtc(value) {
    if (!value) return null;
    var text = String(value).trim();
    if (/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?$/.test(text)) text = text.replace(" ", "T") + "Z";
    if (/^\d{4}-\d{2}-\d{2}$/.test(text)) text += "T00:00:00Z";
    var d = new Date(text);
    return isNaN(d.getTime()) ? null : d;
  }
  function fmtDate(value, withTime) {
    var d = parseUtc(value);
    if (!d) return "—";
    var base = d.getUTCDate() + " " + MONTHS[d.getUTCMonth()] + " " + d.getUTCFullYear();
    if (!withTime) return base;
    return base + ", " + String(d.getUTCHours()).padStart(2, "0") + ":" + String(d.getUTCMinutes()).padStart(2, "0") + " UTC";
  }
  function fmtBytes(value) {
    var n = Number(value || 0);
    if (n >= 1048576) return C.fmt(n / 1048576, 1) + " MB";
    if (n >= 1024) return C.fmt(n / 1024, 0) + " kB";
    return Math.round(n) + " B";
  }
  function getJSON(url) {
    return fetch(url, { headers: { Accept: "application/json" } }).then(function (response) {
      if (!response.ok) {
        return response.json().catch(function () { return {}; }).then(function (body) {
          var err = new Error(body.message || ("HTTP " + response.status));
          err.status = response.status;
          throw err;
        });
      }
      return response.json();
    });
  }

  function readUrl() {
    var params = new URLSearchParams(window.location.search);
    var sol = parseInt(params.get("sol") || "", 10);
    return { mission: params.get("mision"), sol: isFinite(sol) ? sol : null };
  }
  function writeUrl(push) {
    if (!state.missionId || state.sol === null) return;
    var params = new URLSearchParams(window.location.search);
    params.set("mision", state.missionId);
    params.set("sol", String(state.sol));
    var url = window.location.pathname + "?" + params.toString();
    if (push) window.history.pushState({ mission: state.missionId, sol: state.sol }, "", url);
    else window.history.replaceState({ mission: state.missionId, sol: state.sol }, "", url);
  }

  function missionColor() { return state.meta ? state.meta.color : "#f2a516"; }
  function missionInk() { return state.meta ? state.meta.ink_color : "#a85f00"; }

  /* ---------------------------------------------------------------- cabecera de misión */
  function renderMissionHeader() {
    var meta = state.meta;
    var ov = state.missions[state.missionId].overview || {};
    root.style.setProperty("--mc", meta.color);
    root.style.setProperty("--mc-ink", meta.ink_color);

    Array.prototype.forEach.call(document.querySelectorAll(".mission-tab"), function (tab) {
      var active = tab.dataset.mission === state.missionId;
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.tabIndex = active ? 0 : -1;
    });

    $("mission-title").textContent = meta.rover;
    $("dash-body").setAttribute("aria-labelledby", "tab-" + state.missionId);
    $("mission-sub").textContent = meta.mission + " · " + meta.instrument_long + " · " + meta.site + " (" + meta.coords + ") · Aterrizaje " + meta.landed + " · " + meta.status;

    var files = ov.data_files || 0;
    var modified = fmtDate(ov.latest_pds_modified, false);
    var downloaded = fmtDate(ov.last_downloaded_at || ov.updated_at, true);
    $("freshness").innerHTML =
      "<div><dt>TELEMETRY LINK</dt><dd><strong>Sin enlace en vivo</strong> · archivos del archivo PDS</dd></div>" +
      "<div><dt>ORBITAL MODEL</dt><dd><strong>No se usa</strong> · solo observaciones y derivados PDS</dd></div>" +
      "<div><dt>LATEST RELEASE</dt><dd><strong>PDS mod. " + esc(modified) + "</strong> · " + files + " archivos · ingesta " + esc(downloaded) + "</dd></div>";
  }

  /* ---------------------------------------------------------------- selector de sol */
  function solTag(s, index, list) {
    if (index === list.length - 1) return state.missionId === "InSight" ? "referencia" : "último";
    if (s.wind_hours > 0) return "viento";
    return state.missionId === "InSight" ? "referencia" : "estacional";
  }

  function renderSolList() {
    var list = state.sols;
    var host = $("sol-list");
    host.innerHTML = list.map(function (s, i) {
      var tag = solTag(s, i, list);
      var title = "Sol " + s.sol + ": " + s.readings + " filas horarias · temp. " + s.temp_hours + " h · presión " + s.pressure_hours + " h · viento " + s.wind_hours + " h";
      return '<button type="button" class="sol-chip" data-sol="' + s.sol + '" aria-pressed="' + (s.sol === state.sol ? "true" : "false") + '" title="' + esc(title) + '">' +
        "<span>" + s.sol + "</span><small>" + esc(tag) + "</small></button>";
    }).join("");
  }

  function pickDefaultSol(sols) {
    if (!sols.length) return null;
    var best = sols[0], bestScore = -1;
    sols.forEach(function (s) {
      var score = (s.temp_hours || 0) + (s.pressure_hours || 0) + (s.wind_hours || 0);
      if (score >= bestScore) { bestScore = score; best = s; }
    });
    return best.sol;
  }

  function setPressed(selector, attr, value) {
    Array.prototype.forEach.call(document.querySelectorAll(selector), function (node) {
      node.setAttribute(attr, node.dataset[value.attr] === String(value.value) ? "true" : "false");
    });
  }

  /* ---------------------------------------------------------------- KPI */
  function meter(overview, lo, hi, avg, loKey, hiKey) {
    var dLo = Number(overview[loKey]), dHi = Number(overview[hiKey]);
    if (!isFinite(dLo) || !isFinite(dHi) || dHi <= dLo) return "";
    function pct(v) { return Math.max(0, Math.min(100, ((v - dLo) / (dHi - dLo)) * 100)); }
    var left = pct(lo), right = pct(hi);
    var width = Math.max(1.5, right - left);
    return '<div class="kpi-meter" aria-hidden="true"><span class="kpi-meter-span" style="left:' + left.toFixed(1) + "%;width:" + width.toFixed(1) + '%"></span>' +
      '<span class="kpi-meter-avg" style="left:' + pct(avg).toFixed(1) + '%"></span></div>';
  }

  function renderKpis(data) {
    var s = data.summary || {};
    var ov = state.missions[state.missionId].overview || {};
    var readings = data.readings || [];
    var withData = readings.filter(function (r) { return r.temp_c !== null || r.pressure_pa !== null || r.wind_speed_mps !== null; }).length;
    var hint = HINTS[state.missionId] || "Elige otro sol de la muestra.";

    var tempHtml = s.temp_avg === null || s.temp_avg === undefined
      ? '<p class="kpi-value">—</p><p class="kpi-sub">Sin temperatura válida en este sol.</p>'
      : '<p class="kpi-value">' + num(s.temp_avg) + '<span class="u">°C</span></p>' +
        '<p class="kpi-sub">mín <span class="mono">' + num(s.temp_min) + "</span> · máx <span class=\"mono\">" + num(s.temp_max) + " °C</span></p>" +
        meter(ov, s.temp_min, s.temp_max, s.temp_avg, "temp_min", "temp_max");

    var pressHtml = s.pressure_avg === null || s.pressure_avg === undefined
      ? '<p class="kpi-value">—</p><p class="kpi-sub">Sin presión válida en este sol.</p>'
      : '<p class="kpi-value">' + num(s.pressure_avg) + '<span class="u">Pa</span></p>' +
        '<p class="kpi-sub">mín <span class="mono">' + num(s.pressure_min) + "</span> · máx <span class=\"mono\">" + num(s.pressure_max) + " Pa</span></p>" +
        meter(ov, s.pressure_min, s.pressure_max, s.pressure_avg, "pressure_min", "pressure_max");

    var windHtml;
    if (s.wind_avg === null || s.wind_avg === undefined) {
      windHtml = '<p class="kpi-value">—</p><p class="kpi-sub">Sin viento en este sol. ' + esc(hint) + "</p>";
    } else {
      var dirText = s.wind_dir_mean === null || s.wind_dir_mean === undefined ? "—" :
        C.fmt(s.wind_dir_mean, 0) + "° (" + C.compass(s.wind_dir_mean) + ")";
      windHtml = '<p class="kpi-value">' + num(s.wind_avg) + '<span class="u">m/s</span></p>' +
        '<p class="kpi-sub">máx <span class="mono">' + num(s.wind_max) + ' m/s</span> · dirección media <span class="mono">' + esc(dirText) + "</span></p>";
    }

    var qcHtml = '<p class="kpi-value">' + withData + '/24<span class="u">h</span></p>' +
      '<p class="kpi-sub">temp. <span class="mono">' + (s.temp_hours || 0) + " h</span> · presión <span class=\"mono\">" + (s.pressure_hours || 0) +
      " h</span> · viento <span class=\"mono\">" + (s.wind_hours || 0) + " h</span></p>" +
      '<div class="kpi-pills"><span class="qc qc-ok">OK ' + (s.qc_ok || 0) + '</span><span class="qc qc-degraded">DEGRADED ' + (s.qc_degraded || 0) +
      '</span><span class="qc qc-missing">MISSING ' + (s.qc_missing || 0) + "</span></div>";

    $("kpis").innerHTML =
      '<div class="kpi"><p class="kpi-label">Temperatura · media</p>' + tempHtml + "</div>" +
      '<div class="kpi"><p class="kpi-label">Presión · media</p>' + pressHtml + "</div>" +
      '<div class="kpi"><p class="kpi-label">Viento · media</p>' + windHtml + "</div>" +
      '<div class="kpi"><p class="kpi-label">Cobertura y calidad</p>' + qcHtml + "</div>";

    var subsets = state.sources.map(function (src) { return src.product; });
    var uniqueProducts = [];
    subsets.forEach(function (p) { if (p && uniqueProducts.indexOf(p) === -1) uniqueProducts.push(p); });
    var productText = uniqueProducts.map(function (p) { return PRODUCT_LABEL[p] || p; }).join(", ").toLowerCase();
    $("sol-note").innerHTML = "Sol " + data.sol + " · " + withData + " de 24 horas con algún dato" +
      (productText ? " · archivos de " + esc(productText) : "") +
      " · QC: <span class=\"mono\">" + (s.qc_ok || 0) + " OK</span> · <span class=\"mono\">" + (s.qc_degraded || 0) + " DEGRADED</span> · <span class=\"mono\">" + (s.qc_missing || 0) + " MISSING</span>. " +
      "La columna «Fuente» abrevia el producto PDS de cada hora; el archivo completo está en «Archivos PDS de este sol».";
  }

  /* ---------------------------------------------------------------- gráficas */
  function hourPoints(readings) {
    var map = {};
    readings.forEach(function (r) { map[hourOf(r.lmst)] = r; });
    return map;
  }

  function renderCharts() {
    var data = state.solData;
    if (!data) return;
    var meta = state.meta;
    var readings = data.readings || [];
    var byHour = hourPoints(readings);
    var hint = HINTS[state.missionId] || "Elige otro sol de la muestra.";
    var s = data.summary || {};
    var sol = data.sol;

    var tempPts = [], pressPts = [], windPts = [];
    for (var h = 0; h < 24; h++) {
      var r = byHour[h];
      tempPts.push({ x: h, y: r ? r.temp_c : null, qc: r ? r.qc_flag : null });
      pressPts.push({ x: h, y: r ? r.pressure_pa : null, qc: r ? r.qc_flag : null });
      windPts.push({ x: h, speed: r ? r.wind_speed_mps : null, dir: r ? r.wind_dir_deg : null });
    }

    C.lineChart($("chart-temp"), {
      points: tempPts, color: meta.color, inkColor: meta.ink_color, unit: "°C", decimals: 1, seriesName: "Temperatura",
      height: 284, nightBands: true,
      ariaLabel: "Temperatura por hora LMST en el sol " + sol + ": mínima " + num(s.temp_min) + " °C, máxima " + num(s.temp_max) + " °C, media " + num(s.temp_avg) + " °C.",
      emptyTitle: "Sin temperatura en este sol", emptyText: "No hay lecturas válidas de temperatura para el sol " + sol + ".",
      extraTip: function (raw) { return raw.qc ? C.tipRows([["Calidad", raw.qc]]) : ""; }
    });
    $("sub-temp").textContent = s.temp_avg === null || s.temp_avg === undefined ? "Media horaria LMST en °C"
      : "Sol " + sol + " · mín " + num(s.temp_min) + " · máx " + num(s.temp_max) + " · media " + num(s.temp_avg) + " °C";

    C.lineChart($("chart-pressure"), {
      points: pressPts, color: meta.color, inkColor: meta.ink_color, unit: "Pa", decimals: 1, seriesName: "Presión",
      height: 284,
      ariaLabel: "Presión por hora LMST en el sol " + sol + ": mínima " + num(s.pressure_min) + " Pa, máxima " + num(s.pressure_max) + " Pa, media " + num(s.pressure_avg) + " Pa.",
      emptyTitle: "Sin presión en este sol", emptyText: "No hay lecturas válidas de presión para el sol " + sol + ".",
      extraTip: function (raw) { return raw.qc ? C.tipRows([["Calidad", raw.qc]]) : ""; }
    });
    $("sub-pressure").textContent = s.pressure_avg === null || s.pressure_avg === undefined ? "Media horaria LMST en Pa"
      : "Sol " + sol + " · mín " + num(s.pressure_min) + " · máx " + num(s.pressure_max) + " · media " + num(s.pressure_avg) + " Pa";

    C.windChart($("chart-wind"), {
      points: windPts, color: meta.color, inkColor: meta.ink_color, height: 284,
      emptyText: hint
    });
    if (s.wind_avg === null || s.wind_avg === undefined) {
      $("sub-wind").textContent = "Sin viento en este sol";
    } else {
      $("sub-wind").textContent = "Sol " + sol + " · media " + num(s.wind_avg) + " · máx " + num(s.wind_max) + " m/s · flecha: hacia dónde sopla";
    }

    var windReadings = windPts.filter(function (p) { return p.dir !== null && p.dir !== undefined && p.speed !== null && p.speed !== undefined; }).length;
    C.windRose($("chart-rose"), {
      points: windPts, color: meta.color, inkColor: meta.ink_color,
      emptyTitle: "Sin dirección de viento",
      emptyText: "No hay dirección y velocidad válidas en este sol. " + hint
    });
    $("sub-rose").textContent = windReadings
      ? "Procedencia media " + C.fmt(s.wind_dir_mean, 0) + "° (" + C.compass(s.wind_dir_mean) + ") · " + windReadings + " h con viento"
      : "Velocidad media por dirección de procedencia";
  }

  /* ---------------------------------------------------------------- tendencia */
  function renderTrend() {
    var host = $("trend-grid");
    var sols = state.sols;
    if (!sols.length) { host.innerHTML = ""; return; }
    var meta = state.meta;
    $("trend-tag").textContent = sols.length + " sols · " + sols[0].sol + "–" + sols[sols.length - 1].sol;

    var specs = [
      {
        title: "Temperatura media", unit: "°C", decimals: 1, rangeLabel: "Mín – máx",
        meta: "Punto: media del sol · banda: mín–máx (°C)",
        points: sols.map(function (s) { return { sol: s.sol, value: s.temp_avg, lo: s.temp_min, hi: s.temp_max }; }),
        emptyText: "Sin temperatura en la muestra."
      },
      {
        title: "Presión media", unit: "Pa", decimals: 1, rangeLabel: "Mín – máx",
        meta: "Punto: media del sol · banda: mín–máx (Pa)",
        points: sols.map(function (s) { return { sol: s.sol, value: s.pressure_avg, lo: s.pressure_min, hi: s.pressure_max }; }),
        emptyText: "Sin presión en la muestra."
      },
      {
        title: "Velocidad media del viento", unit: "m/s", decimals: 1, rangeLabel: "Mín – máx",
        meta: "Punto: media del sol · banda: mín–máx (m/s)",
        points: sols.map(function (s) { return { sol: s.sol, value: s.wind_avg, lo: s.wind_min, hi: s.wind_max }; }),
        emptyText: "Ningún sol de la muestra tiene viento válido."
      }
    ];

    host.innerHTML = specs.map(function (spec) {
      return '<div class="trend-panel"><h3>' + esc(spec.title) + '</h3><p class="trend-meta">' + esc(spec.meta) + '</p><div class="trend-host"></div></div>';
    }).join("");
    var hosts = host.querySelectorAll(".trend-host");
    specs.forEach(function (spec, i) {
      C.trendChart(hosts[i], {
        points: spec.points, currentSol: state.sol, color: meta.color, inkColor: meta.ink_color,
        title: spec.title, unit: spec.unit, decimals: spec.decimals, rangeLabel: spec.rangeLabel, emptyText: spec.emptyText,
        onSelect: function (sol) { selectSol(sol, true); }
      });
    });
  }

  /* ---------------------------------------------------------------- tabla horaria */
  function renderTable() {
    var data = state.solData;
    if (!data) return;
    var readings = data.readings || [];
    var byHour = hourPoints(readings);
    var rows = [];
    for (var h = 0; h < 24; h++) {
      var r = byHour[h];
      var missing = '<td class="num faint">—</td>';
      if (!r) {
        rows.push('<tr><td class="hour">' + hh(h) + "</td>" + missing + missing + missing + missing +
          '<td><span class="faint">sin fila</span></td><td class="faint">—</td></tr>');
        continue;
      }
      var files = (r.source_file || "").split(";").filter(Boolean);
      var fileCell = files.length
        ? '<td class="wrap" title="' + esc(files.join(" · ")) + '"><span class="tiny">' + esc(files.map(shortProduct).join(" · ")) + "</span></td>"
        : '<td class="faint">—</td>';
      var dirCell = r.wind_dir_deg === null || r.wind_dir_deg === undefined ? missing
        : '<td class="num">' + C.fmt(r.wind_dir_deg, 0) + "°</td>";
      rows.push(
        '<tr><td class="hour">' + hh(h) + "</td>" +
        (r.temp_c === null || r.temp_c === undefined ? missing : '<td class="num">' + num(r.temp_c) + "</td>") +
        (r.pressure_pa === null || r.pressure_pa === undefined ? missing : '<td class="num">' + num(r.pressure_pa) + "</td>") +
        (r.wind_speed_mps === null || r.wind_speed_mps === undefined ? missing : '<td class="num">' + num(r.wind_speed_mps) + "</td>") +
        dirCell +
        '<td><span class="qc qc-' + esc(String(r.qc_flag).toLowerCase()) + '">' + esc(r.qc_flag) + "</span></td>" +
        fileCell + "</tr>"
      );
    }
    $("hourly-body").innerHTML = rows.join("");
    $("table-tag").textContent = "Sol " + data.sol + " · " + readings.length + " filas horarias";
  }

  /* ---------------------------------------------------------------- fuentes del sol */
  function renderSources() {
    var host = $("sol-sources");
    var sources = state.sources || [];
    var totalBytes = sources.reduce(function (acc, s) { return acc + (Number(s.bytes) || 0); }, 0);
    $("sources-tag").textContent = sources.length + (sources.length === 1 ? " archivo · " : " archivos · ") + fmtBytes(totalBytes);
    if (!sources.length) {
      host.innerHTML = '<li class="sources-empty">No hay archivos PDS registrados para este sol.</li>';
      return;
    }
    var meta = state.meta;
    host.innerHTML = sources.map(function (src) {
      var sha = String(src.sha256 || "");
      return "<li>" +
        '<div class="src-main">' +
          '<p class="src-title">' + esc(src.dataset || PRODUCT_LABEL[src.product] || src.product) + "</p>" +
          '<a class="src-file-link" href="' + esc(src.source_url) + '" target="_blank" rel="noopener">' + esc(src.file_name) + " ↗</a>" +
          '<p class="src-meta">' + fmtBytes(src.bytes) + " · PDS mod. " + esc(fmtDate(src.last_modified, true)) +
            " · descargado " + esc(fmtDate(src.downloaded_at, false)) +
            ' · SHA-256 <span class="src-hash" title="' + esc(sha) + '">' + esc(sha.slice(0, 12)) + "…</span></p>" +
        "</div>" +
        '<div class="src-right"><span class="src-prod">' + esc(PRODUCT_LABEL[src.product] || src.product || "") + "</span>" +
          '<a class="src-open" href="' + esc(src.source_url) + '" target="_blank" rel="noopener">Ver en PDS ↗</a></div>' +
      "</li>";
    }).join("");
    if (meta) host.style.setProperty("--mc-ink", meta.ink_color);
  }

  /* ---------------------------------------------------------------- comparativa */
  function renderCompare() {
    var table = $("compare-table");
    var head = "<thead><tr>" +
      '<th scope="col">Misión</th><th scope="col">Sols ingeridos</th><th scope="col" class="num">Temperatura °C</th>' +
      '<th scope="col" class="num">Presión Pa</th><th scope="col" class="num">Viento m/s</th><th scope="col" class="num">Lecturas</th><th scope="col">Calidad</th>' +
      "</tr></thead>";
    var body = state.order.map(function (id) {
      var bundle = state.missions[id];
      var meta = bundle.meta;
      var isCurrent = id === state.missionId;
      var style = "--mc:" + meta.color + ";--mc-ink:" + meta.ink_color;
      var nameCell = '<button type="button" class="compare-name" data-mission="' + esc(id) + '" title="Abrir el panel de ' + esc(meta.rover) + '">' +
        '<span class="compare-dot" aria-hidden="true"></span>' + esc(meta.rover) + "</button>" +
        '<span class="sub">' + esc(meta.instrument) + " · " + esc(meta.site) + "</span>";
      if (!bundle.has_data) {
        return '<tr style="' + style + '"><td>' + nameCell + '</td><td colspan="6" class="faint">Sin ingesta todavía para esta misión.</td></tr>';
      }
      var ov = bundle.overview || {};
      var solsList = (bundle.sols || []).join(", ");
      var windCell = ov.wind_max === null || ov.wind_max === undefined
        ? '<td class="num faint">sin dato</td>'
        : '<td class="num">' + num(ov.wind_avg) + " media<br>" + num(ov.wind_max) + " máx" +
          '<span class="sub">dir. ' + esc(C.fmt(ov.wind_dir_mean, 0)) + "° (" + esc(C.compass(ov.wind_dir_mean)) + ")</span></td>";
      return '<tr' + (isCurrent ? ' class="is-current"' : "") + ' style="' + style + '">' +
        "<td>" + nameCell + "</td>" +
        '<td><span class="sols-list">' + esc(solsList) + '</span><span class="sub">' + ov.sols + " sols · " + (ov.data_files || 0) + " archivos PDS</span></td>" +
        '<td class="num">' + num(ov.temp_min) + " a " + num(ov.temp_max) + '<span class="sub">media ' + num(ov.temp_avg) + "</span></td>" +
        '<td class="num">' + num(ov.pressure_min) + "–" + num(ov.pressure_max) + '<span class="sub">media ' + num(ov.pressure_avg) + "</span></td>" +
        windCell +
        '<td class="num">' + (ov.readings || 0) + '<span class="sub">' + fmtBytes(ov.data_bytes) + "</span></td>" +
        '<td><span class="qc qc-ok">OK ' + (ov.qc_ok || 0) + '</span> <span class="qc qc-degraded">DEGRADED ' + (ov.qc_degraded || 0) +
        '</span> <span class="qc qc-missing">MISSING ' + (ov.qc_missing || 0) + "</span></td></tr>";
    }).join("");
    table.innerHTML = head + "<tbody>" + body + "</tbody>";
  }

  /* ---------------------------------------------------------------- render global */
  function renderSol() {
    var data = state.solData;
    if (!data) return;
    $("sol-number").textContent = data.sol;
    $("sol-prev").disabled = data.prev_sol === null || data.prev_sol === undefined;
    $("sol-next").disabled = data.next_sol === null || data.next_sol === undefined;
    setPressed(".sol-chip", "aria-pressed", { attr: "sol", value: state.sol });
    Array.prototype.forEach.call(document.querySelectorAll(".sol-chip"), function (chip) {
      if (chip.dataset.sol === String(state.sol) && chip.scrollIntoView) {
        // mantiene visible el sol activo dentro de la lista, sin mover la página
        var list = $("sol-list");
        if (list.scrollWidth > list.clientWidth) {
          var target = chip.offsetLeft - list.clientWidth / 2 + chip.clientWidth / 2;
          list.scrollTo({ left: Math.max(0, target), behavior: reduceMotion ? "auto" : "smooth" });
        }
      }
    });
    renderKpis(data);
    renderCharts();
    renderTrend();
    renderTable();
    renderSources();
    renderCompare();
    document.title = state.meta.rover + " · Sol " + data.sol + " — ÓXIDO";
  }

  /* ---------------------------------------------------------------- carga de datos */
  function loadSol(sol, push) {
    var missionId = state.missionId;
    var seq = ++state.seq;
    var body = $("dash-body");
    body.classList.add("is-loading");
    body.setAttribute("aria-busy", "true");
    C.hideTip();

    Promise.all([
      getJSON("/api/missions/" + encodeURIComponent(missionId) + "/sols/" + sol),
      getJSON("/api/missions/" + encodeURIComponent(missionId) + "/sources?sol=" + sol)
    ]).then(function (results) {
      if (seq !== state.seq || missionId !== state.missionId) return;
      state.sol = sol;
      state.solData = results[0];
      state.sources = results[1].sources || [];
      writeUrl(!!push);
      renderSol();
    }).catch(function (error) {
      if (seq !== state.seq) return;
      $("sol-note").textContent = "No se pudo cargar el sol " + sol + ": " + (error.message || "error de red") + ".";
    }).finally(function () {
      if (seq === state.seq) {
        body.classList.remove("is-loading");
        body.setAttribute("aria-busy", "false");
      }
    });
  }

  function selectSol(sol, push, scroll) {
    if (sol === null || sol === undefined || sol === state.sol) {
      if (scroll) scrollToSheet();
      return;
    }
    loadSol(sol, push);
    if (scroll) scrollToSheet();
  }

  function scrollToSheet() {
    var sheet = document.querySelector(".sheet-sol");
    if (!sheet) return;
    var top = sheet.getBoundingClientRect().top;
    if (top < 0 || top > window.innerHeight * 0.6) {
      sheet.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
    }
  }

  var irisTimer = null;
  function playIris(meta) {
    if (reduceMotion) return;
    var el = $("iris");
    if (!el) return;
    el.style.setProperty("--iris-ink", (meta && meta.ink_color) || "#ffb23e");
    el.classList.remove("is-sweep");
    void el.offsetWidth;
    el.classList.add("is-sweep");
    clearTimeout(irisTimer);
    irisTimer = setTimeout(function () { el.classList.remove("is-sweep"); }, 900);
  }

  function selectMission(missionId, requestedSol, options) {
    options = options || {};
    var bundle = state.missions[missionId];
    if (!bundle || !bundle.has_data) {
      var fallback = state.order.filter(function (id) { return state.missions[id].has_data; })[0];
      if (!fallback) return;
      missionId = fallback;
      bundle = state.missions[missionId];
    }
    state.missionId = missionId;
    state.meta = bundle.meta;
    state.solData = null;
    state.sol = null;
    state.sources = [];
    if (options.iris) playIris(bundle.meta);
    renderMissionHeader();

    var seq = ++state.seq;
    var ready = state.summaries[missionId]
      ? Promise.resolve(state.summaries[missionId])
      : getJSON("/api/missions/" + encodeURIComponent(missionId) + "/sols").then(function (payload) {
          state.summaries[missionId] = payload.sols || [];
          return state.summaries[missionId];
        });

    ready.then(function (sols) {
      if (seq !== state.seq || state.missionId !== missionId) return;
      state.sols = sols;
      if (!sols.length) {
        $("sol-list").innerHTML = "";
        $("kpis").innerHTML = "";
        $("sol-note").textContent = "Esta misión no tiene lecturas ingeridas.";
        return;
      }
      var wanted = requestedSol !== null && requestedSol !== undefined && sols.some(function (s) { return s.sol === requestedSol; })
        ? requestedSol : pickDefaultSol(sols);
      state.sol = null;
      renderSolList();
      // Fuerza que setPressed funcione en la carga inicial
      loadSol(wanted, false);
    }).catch(function (error) {
      if (seq !== state.seq) return;
      $("sol-note").textContent = "No se pudieron cargar los sols de la misión: " + (error.message || "error de red") + ".";
    });
  }

  /* ---------------------------------------------------------------- eventos */
  function bindEvents() {
    Array.prototype.forEach.call(document.querySelectorAll(".mission-tab"), function (tab) {
      tab.addEventListener("click", function () {
        if (tab.disabled || tab.dataset.mission === state.missionId) return;
        selectMission(tab.dataset.mission, null, { iris: true });
      });
      tab.addEventListener("keydown", function (event) {
        if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
        var tabs = Array.prototype.slice.call(document.querySelectorAll(".mission-tab:not(:disabled)"));
        var idx = tabs.indexOf(tab);
        if (idx === -1) return;
        event.preventDefault();
        var next = tabs[(idx + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length];
        next.focus();
        if (next.dataset.mission !== state.missionId) selectMission(next.dataset.mission, null, { iris: true });
      });
    });

    $("sol-list").addEventListener("click", function (event) {
      var chip = event.target.closest(".sol-chip");
      if (!chip) return;
      selectSol(parseInt(chip.dataset.sol, 10), true, false);
    });
    $("sol-prev").addEventListener("click", function () {
      if (state.solData && state.solData.prev_sol !== null && state.solData.prev_sol !== undefined) selectSol(state.solData.prev_sol, true, false);
    });
    $("sol-next").addEventListener("click", function () {
      if (state.solData && state.solData.next_sol !== null && state.solData.next_sol !== undefined) selectSol(state.solData.next_sol, true, false);
    });
    $("compare-table").addEventListener("click", function (event) {
      var btn = event.target.closest(".compare-name");
      if (!btn) return;
      var id = btn.dataset.mission;
      if (id === state.missionId) { window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" }); return; }
      selectMission(id, null, { iris: true });
      window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    });

    window.addEventListener("popstate", function () {
      var url = readUrl();
      if (url.mission && url.mission !== state.missionId) selectMission(url.mission, url.sol);
      else if (url.sol && url.sol !== state.sol) selectSol(url.sol, false, false);
    });

    // Re-dibujo al cambiar el ancho disponible
    if (window.ResizeObserver) {
      var lastWidth = 0;
      var timer = null;
      var target = document.querySelector(".charts");
      if (target) {
        lastWidth = target.clientWidth;
        var observer = new ResizeObserver(function () {
          clearTimeout(timer);
          timer = setTimeout(function () {
            var w = target.clientWidth;
            if (state.solData && Math.abs(w - lastWidth) > 12) {
              lastWidth = w;
              C.hideTip();
              renderCharts();
              renderTrend();
            }
          }, 160);
        });
        observer.observe(target);
      }
    }
  }

  /* ---------------------------------------------------------------- arranque */
  function init() {
    var url = readUrl();
    var available = state.order.filter(function (id) { return state.missions[id].has_data; });
    if (!available.length) return;
    bindEvents();
    var missionId = url.mission && available.indexOf(url.mission) !== -1 ? url.mission : available[0];
    selectMission(missionId, url.sol);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
