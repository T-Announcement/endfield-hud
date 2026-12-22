(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const CAPTURE_MODE = new URLSearchParams(location.search).has("capture");
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const num = (v) => (v === null || v === undefined || Number.isNaN(Number(v)) ? null : Number(v));
  const fmt = (v, digits = 0) => {
    const n = num(v);
    return n === null ? "--" : n.toFixed(digits);
  };
  const pad = (v) => String(v).padStart(2, "0");
  const GAUGE_C = 2 * Math.PI * 70;

  const hist = { cpu: [], gpu: [], fps: [] };
  const HIST_LEN = 90;
  const peaks = new Array(128).fill(0);
  let lastSysTs = 0;
  let lastFrameAt = performance.now();
  let lastWeatherKey = "";
  let lastAudio = null;
  let peaksFalling = false;
  let lastLink = "sync";
  let lastTickerAt = 0;
  let linkTimer = null;
  let primaryDisplay = null;
  let selectedDisplay = null;
  let lastMonitorSig = "";
  let monitorCache = [];
  let agendaPanel = "weather";
  let lastFpsMode = null;
  let fpsModeTimer = 0;

  const WEEK_CN = ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"];
  const WEEK_EN = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

  /* ---------- weather icons ---------- */

  const CLOUD = '<path d="M18 44h28a8 8 0 0 0 .9-15.9A13 13 0 0 0 21.6 25 9.4 9.4 0 0 0 18 44Z"/>';
  const SUN = '<circle cx="24" cy="22" r="7.5" class="accent"/>' +
    '<path d="M24 8v5M24 31v5M10 22h5M33 22h5M14 12l3.5 3.5M30.5 30.5L34 34M34 12l-3.5 3.5M17.5 30.5L14 34"/>';
  const ICONS = {
    clear: `<svg viewBox="0 0 64 64">${SUN}</svg>`,
    "clear-night": '<svg viewBox="0 0 64 64"><path class="accent" d="M40 12a20 20 0 1 0 12 30A16 16 0 0 1 40 12Z"/><path d="M16 16l1.2 3.2 3.2 1.2-3.2 1.2L16 25l-1.2-3.4L11.6 20.4l3.2-1.2z"/></svg>',
    partly: `<svg viewBox="0 0 64 64">${SUN}${CLOUD}</svg>`,
    "partly-night": `<svg viewBox="0 0 64 64"><path class="accent" d="M30 6a14 14 0 1 0 8 21A11 11 0 0 1 30 6Z"/>${CLOUD}</svg>`,
    overcast: `<svg viewBox="0 0 64 64"><path d="M26 32a10 10 0 0 1 19-3 8 8 0 0 1 2 15H24a8 8 0 0 1 2-12Z"/>${CLOUD}</svg>`,
    rain: `<svg viewBox="0 0 64 64">${CLOUD}<path d="M23 49l-3 7M33 49l-3 7M43 49l-3 7"/></svg>`,
    snow: `<svg viewBox="0 0 64 64">${CLOUD}<path d="M22 50v8M19 53l6 2M25 53l-6 2M34 50v8M31 53l6 2M37 53l-6 2M46 50v8M43 53l6 2M49 53l-6 2"/></svg>`,
    storm: `<svg viewBox="0 0 64 64">${CLOUD}<path class="accent" d="M35 47l-6 9h6l-2 7 10-11h-6l3-5z"/></svg>`,
    fog: '<svg viewBox="0 0 64 64"><path d="M16 24h32M11 32h38M16 40h32M21 48h26M26 56h16"/></svg>',
  };

  function iconSvg(type, cls = "") {
    return `<span class="${cls}">${ICONS[type] || ICONS.overcast}</span>`;
  }

  function weatherIconType(w) {
    if (!w) return "overcast";
    if (!w.is_day && w.icon === "clear") return "clear-night";
    if (!w.is_day && w.icon === "partly") return "partly-night";
    return w.icon || "overcast";
  }

  /* ---------- init chrome ---------- */

  function initTicks() {
    const host = $("second-ticks");
    for (let i = 0; i < 60; i += 1) {
      const tick = document.createElement("i");
      if (i % 5 === 0) tick.className = "major";
      host.appendChild(tick);
    }
  }

  function initGauge(fillId, ticksId) {
    const fill = $(fillId);
    fill.style.strokeDasharray = `${GAUGE_C} ${GAUGE_C}`;
    fill.style.strokeDashoffset = `${GAUGE_C}`;
    const group = $(ticksId);
    const NS = "http://www.w3.org/2000/svg";
    for (let i = 0; i < 48; i += 1) {
      const angle = (i / 48) * Math.PI * 2 - Math.PI / 2;
      const major = i % 6 === 0;
      const r1 = major ? 80 : 82;
      const r2 = 86;
      const line = document.createElementNS(NS, "line");
      line.setAttribute("x1", 90 + Math.cos(angle) * r1);
      line.setAttribute("y1", 90 + Math.sin(angle) * r1);
      line.setAttribute("x2", 90 + Math.cos(angle) * r2);
      line.setAttribute("y2", 90 + Math.sin(angle) * r2);
      if (major) line.classList.add("major");
      group.appendChild(line);
    }
  }

  function buildCoreBars(count = 0) {
    const host = $("cpu-cores");
    if (host.childElementCount !== count) {
      host.innerHTML = "";
      for (let i = 0; i < count; i += 1) {
        const bar = document.createElement("i");
        bar.className = "core-bar";
        bar.style.height = "4px";
        host.appendChild(bar);
      }
    }
  }

  function buildGpuStrip() {
    const host = $("gpu-strip");
    if (host.childElementCount !== 24) {
      host.innerHTML = "";
      for (let i = 0; i < 24; i += 1) {
        const bar = document.createElement("i");
        bar.className = "core-bar";
        bar.style.height = "8px";
        host.appendChild(bar);
      }
    }
  }

  /* ---------- clock ---------- */

  function isoWeek(date) {
    const target = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
    const dayNum = target.getUTCDay() || 7;
    target.setUTCDate(target.getUTCDate() + 4 - dayNum);
    const yearStart = new Date(Date.UTC(target.getUTCFullYear(), 0, 1));
    return Math.ceil((((target - yearStart) / 86400000) + 1) / 7);
  }

  function utcOffsetLabel(date) {
    const offset = -date.getTimezoneOffset();
    const sign = offset >= 0 ? "+" : "-";
    const abs = Math.abs(offset);
    return `UTC${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`;
  }

  let clockSecond;
  function tickClock() {
    const d = new Date();
    const second = Math.floor(d.getTime() / 1000);
    if (clockSecond === second) return;
    clockSecond = second;
    $("clock-hm").textContent = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
    $("clock-s").textContent = pad(d.getSeconds());
    $("clock-date").textContent = `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}`;
    $("clock-week").textContent = `${WEEK_EN[d.getDay()]} / ${WEEK_CN[d.getDay()]}`;
    $("clock-zone").textContent = "T-00 · LOCAL";
    $("clock-utc").textContent = utcOffsetLabel(d);
    const yearStart = Date.UTC(d.getFullYear(), 0, 0);
    const todayUtc = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
    const dayOfYear = Math.floor((todayUtc - yearStart) / 86400000);
    $("day-of-year").textContent = String(dayOfYear).padStart(3, "0");
    $("week-no").textContent = pad(isoWeek(d));
    const ticks = $("second-ticks").children;
    for (let i = 0; i < ticks.length; i += 1) {
      ticks[i].classList.toggle("on", i === d.getSeconds());
    }
  }

  /* ---------- canvas help ---------- */

  function fit(canvas) {
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) return null;
    const w = Math.round(rect.width * dpr);
    const h = Math.round(rect.height * dpr);
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, w: rect.width, h: rect.height };
  }

  function drawHistory(canvas, values, options = {}) {
    const fitted = fit(canvas);
    if (!fitted) return;
    const { ctx, w, h } = fitted;
    const dark = !!options.dark;
    const max = options.max || 100;
    ctx.clearRect(0, 0, w, h);

    ctx.strokeStyle = dark ? "rgba(247,246,241,0.08)" : "rgba(16,16,16,0.10)";
    ctx.lineWidth = 1;
    for (let i = 0; i <= 3; i += 1) {
      const y = (h - 1) * (i / 3);
      ctx.beginPath();
      ctx.setLineDash(i === 3 ? [] : [2, 4]);
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(w, y + 0.5);
      ctx.stroke();
    }
    ctx.setLineDash([]);

    if (!values.length) {
      if (options.emptyText) {
        ctx.fillStyle = dark ? "rgba(247,246,241,0.32)" : "rgba(16,16,16,0.30)";
        ctx.font = '7px "Cascadia Mono", Consolas, monospace';
        ctx.textAlign = "center";
        ctx.fillText(options.emptyText, w / 2, h / 2 + 2);
      }
      return;
    }

    const points = [];
    const n = Math.max(HIST_LEN - 1, 1);
    values.forEach((value, index) => {
      const x = w - ((values.length - 1 - index) / n) * w;
      const y = h - clamp(value / max, 0, 1) * (h - 2) - 1;
      points.push([x, y]);
    });

    if (points.length === 1) {
      const [x, y] = points[0];
      ctx.fillStyle = dark ? "rgba(247,246,241,0.6)" : "rgba(16,16,16,0.55)";
      ctx.beginPath();
      ctx.arc(x - 1, y, 1.5, 0, Math.PI * 2);
      ctx.fill();
      return;
    }

    const gradient = ctx.createLinearGradient(0, 0, 0, h);
    gradient.addColorStop(0, dark ? "rgba(242,180,0,0.20)" : "rgba(242,180,0,0.14)");
    gradient.addColorStop(0.65, dark ? "rgba(242,180,0,0.06)" : "rgba(242,180,0,0.035)");
    gradient.addColorStop(1, "rgba(242,180,0,0)");
    ctx.beginPath();
    ctx.moveTo(points[0][0], h);
    points.forEach(([x, y]) => ctx.lineTo(x, y));
    ctx.lineTo(points[points.length - 1][0], h);
    ctx.closePath();
    ctx.fillStyle = gradient;
    ctx.fill();

    ctx.beginPath();
    points.forEach(([x, y], index) => (index ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.strokeStyle = dark ? "rgba(247,246,241,0.82)" : "rgba(16,16,16,0.78)";
    ctx.lineWidth = 1.35;
    ctx.lineJoin = "round";
    ctx.stroke();

    const [lx, ly] = points[points.length - 1];
    ctx.beginPath();
    ctx.arc(lx, ly, 2.3, 0, Math.PI * 2);
    ctx.fillStyle = "#F2B400";
    ctx.fill();
  }

  /* ---------- gauges / values ---------- */

  function setGauge(fillId, value) {
    const v = clamp(num(value) || 0, 0, 100);
    const fill = $(fillId);
    fill.style.strokeDashoffset = `${GAUGE_C * (1 - v / 100)}`;
    fill.classList.toggle("hot", v >= 80 && v < 90);
    fill.classList.toggle("danger", v >= 90);
    const pair = fillId === "cpu-gauge" ? ["cpu-usage", "cpu-load"] : ["gpu-usage", "gpu-load"];
    for (const id of pair) {
      const el = $(id);
      if (el) {
        el.classList.toggle("hot", v >= 80 && v < 90);
        el.classList.toggle("danger", v >= 90);
      }
    }
  }

  function setHot(el, value, threshold) {
    const v = Number(value);
    const valid = value !== null && value !== undefined && Number.isFinite(v);
    el.classList.toggle("hot", valid && v >= threshold && v < 95);
    el.classList.toggle("danger", valid && v >= 95);
  }

  function setCoreBars(values) {
    buildCoreBars(values.length);
    const bars = $("cpu-cores").children;
    for (let i = 0; i < bars.length; i += 1) {
      const v = clamp(num(values[i]) || 0, 0, 100);
      bars[i].style.height = `${4 + (v / 100) * 15}px`;
      bars[i].style.background = `rgba(16,16,16,${(0.13 + (v / 100) * 0.74).toFixed(2)})`;
    }
  }

  function setGpuStrip(vramPercent) {
    buildGpuStrip();
    const bars = $("gpu-strip").children;
    const pct = clamp(num(vramPercent) || 0, 0, 100);
    const filled = Math.round(pct / 100 * bars.length);
    for (let i = 0; i < bars.length; i += 1) {
      bars[i].classList.toggle("filled", i < filled);
      bars[i].classList.toggle("danger", pct >= 90 && i < filled);
      bars[i].style.animationDelay = `${(i % 9) * 0.09}s`;
    }
  }

  function formatGB(mb) {
    const n = num(mb);
    if (n === null) return "--";
    return `${(n / 1024).toFixed(1)} GB`;
  }

  function formatUptime(seconds) {
    const s = Math.max(0, Math.floor(num(seconds) || 0));
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    return d > 0 ? `${d}D ${pad(h)}:${pad(m)}` : `${pad(h)}:${pad(m)}`;
  }

  let diskKey;
  function renderDisks(disks) {
    const host = $("disk-grid");
    if (!host) return;
    const list = Array.isArray(disks) ? disks : [];
    const key = JSON.stringify(list);
    if (diskKey === key) return;
    diskKey = key;
    host.innerHTML = "";
    if (!list.length) {
      host.style.setProperty("--disk-cols", "1");
      const empty = document.createElement("span");
      empty.className = "disk-empty";
      empty.textContent = "NO DISK";
      host.appendChild(empty);
      return;
    }
    host.style.setProperty("--disk-cols", String(Math.min(4, list.length)));
    for (const disk of list) {
      const item = document.createElement("div");
      item.className = "disk-item";
      item.title = `${disk.used_gb || 0} GB / ${disk.total_gb || 0} GB`;
      const line = document.createElement("div");
      line.className = "disk-line";
      const name = document.createElement("span");
      name.className = "disk-name";
      name.textContent = disk.label || disk.mount || disk.device || "--";
      const pct = document.createElement("b");
      pct.className = "disk-pct";
      const value = clamp(num(disk.percent) || 0, 0, 100);
      pct.textContent = `${fmt(value, 0)}%`;
      if (value >= 90) pct.classList.add("danger");
      line.append(name, pct);
      const bar = document.createElement("div");
      bar.className = "disk-bar";
      const fill = document.createElement("i");
      fill.style.width = `${value}%`;
      if (value >= 90) fill.classList.add("danger");
      bar.appendChild(fill);
      item.append(line, bar);
      host.appendChild(item);
    }
  }

  function displayName(monitor) {
    return monitor.primary ? "PRIMARY" : `DISPLAY ${monitor.index + 1}`;
  }

  function closeScreenMenu() {
    const picker = $("fps-screen");
    const menu = $("fps-screen-menu");
    if (!picker || !menu) return;
    menu.hidden = true;
    picker.setAttribute("aria-expanded", "false");
  }

  function chooseScreen(index) {
    closeScreenMenu();
    const monitor = monitorCache.find((m) => m.index === index);
    const value = $("fps-screen-value");
    if (monitor && value) value.textContent = `${displayName(monitor)} ${monitor.width}×${monitor.height}`;
    fetch("/api/fps_screen", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ index }),
    }).catch(() => {
      // Keep the last known selection if the request failed.
    });
  }

  function renderScreenOptions(monitors, selected) {
    const picker = $("fps-screen");
    const value = $("fps-screen-value");
    const menu = $("fps-screen-menu");
    if (!picker || !value || !menu) return;
    monitorCache = monitors;
    const current = monitors.find((m) => m.index === selected) || monitors[0];
    if (current) value.textContent = `${displayName(current)} ${current.width}×${current.height}`;
    const sig = monitors.map((m) => `${m.index}:${m.label}:${m.width}:${m.height}:${m.hz}`).join("|");
    if (sig !== lastMonitorSig) {
      lastMonitorSig = sig;
      menu.innerHTML = "";
      for (const monitor of monitors) {
        const option = document.createElement("div");
        option.className = "fps-screen-option";
        option.dataset.index = String(monitor.index);
        option.setAttribute("role", "option");
        option.tabIndex = -1;
        option.textContent = `${displayName(monitor)} ${monitor.width}×${monitor.height}`;
        option.addEventListener("click", (event) => {
          event.stopPropagation();
          chooseScreen(monitor.index);
        });
        menu.appendChild(option);
      }
    }
    for (const option of menu.children) {
      option.setAttribute("aria-selected", option.dataset.index === String(selected) ? "true" : "false");
    }
  }

  function initScreenPicker() {
    const picker = $("fps-screen");
    const menu = $("fps-screen-menu");
    if (!picker || !menu) return;
    picker.addEventListener("click", (event) => {
      event.stopPropagation();
      const open = menu.hidden;
      menu.hidden = !open;
      picker.setAttribute("aria-expanded", String(open));
    });
    picker.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        picker.click();
      } else if (event.key === "Escape") {
        closeScreenMenu();
      }
    });
    menu.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeScreenMenu();
    });
    document.addEventListener("click", () => closeScreenMenu());
  }

  function applySystem(system) {
    if (!system || system.ts === lastSysTs) return;
    lastSysTs = system.ts;
    const cpu = system.cpu || {};
    const gpu = system.gpu || {};
    const ram = system.ram || {};

    $("cpu-usage").textContent = fmt(cpu.usage, 0);
    $("cpu-load").textContent = `${fmt(cpu.usage, 1)}%`;
    $("cpu-temp").textContent = cpu.temp === null || cpu.temp === undefined ? "--" : `${fmt(cpu.temp, 0)} °C`;
    $("cpu-temp").classList.toggle("hot", num(cpu.temp) !== null && num(cpu.temp) >= 92 && num(cpu.temp) < 95);
    $("cpu-temp").classList.toggle("danger", num(cpu.temp) !== null && num(cpu.temp) >= 95);
    $("cpu-power").textContent = num(cpu.power) === null ? "--" : fmt(cpu.power, 1) + " W";
    $("cpu-clock").textContent = cpu.clock === null || cpu.clock === undefined ? "--" : `${fmt(cpu.clock, 0)} MHz`;
    $("cpu-code").textContent = `${(cpu.physical || 0)}C · ${(cpu.logical || 0)}T`;
    setGauge("cpu-gauge", cpu.usage);
    setCoreBars(cpu.cores || []);

    $("gpu-usage").textContent = fmt(gpu.usage, 0);
    $("gpu-load").textContent = `${fmt(gpu.usage, 1)}%`;
    $("gpu-temp").textContent = gpu.temp === null || gpu.temp === undefined ? "--" : `${fmt(gpu.temp, 0)} °C`;
    $("gpu-temp").classList.toggle("hot", num(gpu.temp) !== null && num(gpu.temp) >= 90 && num(gpu.temp) < 95);
    $("gpu-temp").classList.toggle("danger", num(gpu.temp) !== null && num(gpu.temp) >= 95);
    $("gpu-power").textContent = gpu.power === null || gpu.power === undefined ? "--" : `${fmt(gpu.power, 1)} W`;
    $("gpu-clock").textContent = gpu.clock === null || gpu.clock === undefined ? "--" : `${fmt(gpu.clock, 0)} MHz`;
    $("gpu-code").title = gpu.name || "";
    $("gpu-code").textContent = gpu.name ? gpu.name.replace(/NVIDIA\s+/i, "").toUpperCase() : "NODE-02";
    const vramPct = gpu.vram_used_mb !== null && gpu.vram_total_mb ? (gpu.vram_used_mb / gpu.vram_total_mb) * 100 : null;
    setGauge("gpu-gauge", gpu.usage);
    setGpuStrip(vramPct);

    $("ram-pct").textContent = `${fmt(ram.percent, 0)}%`;
    $("ram-bar").style.width = `${clamp(num(ram.percent) || 0, 0, 100)}%`;
    $("ram-bar").classList.toggle("hot", (num(ram.percent) || 0) >= 85 && (num(ram.percent) || 0) < 90);
    $("ram-bar").classList.toggle("danger", (num(ram.percent) || 0) >= 90);
    $("ram-pct").classList.toggle("hot", (num(ram.percent) || 0) >= 85 && (num(ram.percent) || 0) < 90);
    $("ram-pct").classList.toggle("danger", (num(ram.percent) || 0) >= 90);
    $("ram-sub").textContent = `${formatGB(ram.used_mb)} / ${formatGB(ram.total_mb)}`;

    $("vram-pct").textContent = `${fmt(vramPct, 0)}%`;
    $("vram-bar").style.width = `${clamp(vramPct || 0, 0, 100)}%`;
    $("vram-bar").classList.toggle("hot", (vramPct || 0) >= 85 && (vramPct || 0) < 90);
    $("vram-bar").classList.toggle("danger", (vramPct || 0) >= 90);
    $("vram-pct").classList.toggle("hot", (vramPct || 0) >= 85 && (vramPct || 0) < 90);
    $("vram-pct").classList.toggle("danger", (vramPct || 0) >= 90);
    $("vram-sub").textContent = `${formatGB(gpu.vram_used_mb)} / ${formatGB(gpu.vram_total_mb)}`;
    renderDisks(system.disks);

    setHot($("cpu-panel"), cpu.temp_max, 92);
    setHot($("gpu-panel"), gpu.temp, 90);

    const cpuTemp = cpu.temp_max !== null && cpu.temp_max !== undefined ? cpu.temp_max : cpu.temp;
    $("thermal-cpu").innerHTML = `${fmt(cpuTemp, 0)}<em>°C</em>`;
    $("thermal-cpu").classList.toggle("hot", (num(cpuTemp) || 0) >= 92 && (num(cpuTemp) || 0) < 95);
    $("thermal-cpu").classList.toggle("danger", (num(cpuTemp) || 0) >= 95);
    $("thermal-cpu-bar").style.width = `${clamp(num(cpuTemp) || 0, 0, 100)}%`;
    $("thermal-cpu-bar").classList.toggle("hot", (num(cpuTemp) || 0) >= 92 && (num(cpuTemp) || 0) < 95);
    $("thermal-cpu-bar").classList.toggle("danger", (num(cpuTemp) || 0) >= 95);
    $("thermal-cpu-note").textContent = cpu.temp !== null && cpu.temp !== undefined ? `PKG ${fmt(cpu.temp, 0)}` : "PKG --";

    $("thermal-gpu").innerHTML = `${fmt(gpu.temp, 0)}<em>°C</em>`;
    $("thermal-gpu").classList.toggle("hot", (num(gpu.temp) || 0) >= 90 && (num(gpu.temp) || 0) < 95);
    $("thermal-gpu").classList.toggle("danger", (num(gpu.temp) || 0) >= 95);
    $("thermal-gpu-bar").style.width = `${clamp(num(gpu.temp) || 0, 0, 100)}%`;
    $("thermal-gpu-bar").classList.toggle("hot", (num(gpu.temp) || 0) >= 90 && (num(gpu.temp) || 0) < 95);
    $("thermal-gpu-bar").classList.toggle("danger", (num(gpu.temp) || 0) >= 95);
    $("thermal-gpu-note").textContent = gpu.mem_clock ? `${fmt(gpu.mem_clock, 0)} MHz VRAM` : "CORE";

    primaryDisplay = (system.display && system.display.primary) || null;
    const monitors = (system.display && system.display.monitors) || [];
    const selected = (system.display && system.display.selected) ?? system.fps_screen ?? 0;
    selectedDisplay = monitors.find((m) => m.index === selected) ||
      (system.display && system.display.selected_info) || primaryDisplay;
    renderScreenOptions(monitors, selected);
    if (system.boot_time) {
      const boot = new Date(system.boot_time * 1000);
      $("sys-boot").textContent = `${pad(boot.getMonth() + 1)}.${pad(boot.getDate())} ${pad(boot.getHours())}:${pad(boot.getMinutes())}`;
    } else {
      $("sys-boot").textContent = "--";
    }
    const measured = system.total_power_source === "battery" && num(system.total_power) !== null;
    $("sys-power-total").textContent = measured ? fmt(system.total_power, 1) : "--";
    $("sys-power-src").textContent = measured ? "BATT" : "";
    $("sys-uptime").textContent = formatUptime(system.uptime_s);
    $("footer-uptime").textContent = formatUptime(system.uptime_s);

    applyFps(system.fps || {});
    applyNetwork(system.network || {});
    pushHistory(cpu, gpu, system.fps);
  }

  function setChip(chip, text, mode) {
    chip.querySelector("b").textContent = text;
    chip.classList.toggle("off", mode === "off");
    chip.classList.toggle("warn", mode === "warn");
  }

  function pushHistory(cpu, gpu, fps) {
    const push = (arr, value) => {
      if (value === null || value === undefined) return;
      arr.push(Number(value));
      if (arr.length > HIST_LEN) arr.shift();
    };
    push(hist.cpu, cpu.usage);
    push(hist.gpu, gpu.usage);
    if (fps && fps.ok) push(hist.fps, fps.fps);
    drawHistory($("cpu-chart"), hist.cpu, {});
    drawHistory($("gpu-chart"), hist.gpu, {});
  }

  function applyFps(fps) {
    const active = !!fps.ok;
    const stale = !!fps.stale;
    const screen = selectedDisplay || primaryDisplay;
    const screenName = (screen && screen.label) || "SCREEN";
    const hasPanel = !!(screen && screen.hz);
    const mode = active ? "fps" : "refresh";
    if (lastFpsMode && mode !== lastFpsMode) {
      const panel = $("fps-panel");
      panel.classList.remove("fps-mode-switch");
      void panel.offsetWidth;
      panel.classList.add("fps-mode-switch");
      clearTimeout(fpsModeTimer);
      fpsModeTimer = setTimeout(() => panel.classList.remove("fps-mode-switch"), 460);
    }
    lastFpsMode = mode;
    const holder = $("fps-value").parentElement;
    holder.classList.toggle("off", !active && !hasPanel);
    $("fps-label").textContent = active ? "FRAME RATE / 帧率" : hasPanel ? "REFRESH RATE / 刷新率" : "FRAME RATE / 帧率";
    if (active) {
      $("fps-value").textContent = fmt(fps.fps, 0);
      $("fps-unit").textContent = "FPS";
      $("fps-frame").textContent = `${fmt(fps.frame_ms, 1)} ms`;
      $("fps-app").textContent = `${(fps.app || "3D APPLICATION").toUpperCase()} · ${screenName} · PID ${fps.pid || "--"}`;
    } else if (hasPanel) {
      $("fps-value").textContent = fmt(screen.hz, 0);
      $("fps-unit").textContent = "HZ";
      $("fps-frame").textContent = "--";
      $("fps-app").textContent = `${screenName} PANEL · ${screen.width}×${screen.height} · GAME FPS --`;
    } else {
      $("fps-value").textContent = "STANDBY";
      $("fps-unit").textContent = "FPS";
      $("fps-frame").textContent = "--";
      $("fps-app").textContent = `NO 3D APP ON ${screenName} / 等待三维程序`;
    }
    if (screen && screen.width) {
      $("fps-view").textContent = `${Math.round(screen.width)}×${Math.round(screen.height)} · ${screen.hz || "--"}Hz`;
    } else {
      $("fps-view").textContent = `${window.innerWidth}×${window.innerHeight}`;
    }
    drawHistory($("fps-chart"), active ? hist.fps : [], {
      dark: true,
      max: 240,
      emptyText: active ? "" : (hasPanel ? `NO 3D APP · PANEL ${screen.hz}HZ` : "STANDBY / NO 3D APP"),
    });
  }

  function applyNetwork(net) {
    const online = !!net.online;
    $("net-status").textContent = net.online === null ? "LOCAL" : online ? "ONLINE" : "OFFLINE";
    $("net-status").style.color = net.online === null || online ? "var(--accent)" : "var(--danger)";
    $("net-down").textContent = fmt(net.rx_mbps, 1);
    $("net-up").textContent = fmt(net.tx_mbps, 1);
    $("net-ssid").textContent = net.ssid || "--";
    $("net-signal").textContent = net.signal !== null && net.signal !== undefined
      ? `${net.signal}%${net.band ? ` · ${net.band}` : ""}` : (net.iface || "--");
    $("net-ping").textContent = net.ping_ms !== null && net.ping_ms !== undefined ? `${fmt(net.ping_ms, 0)} ms` : "--";
    $("net-link").textContent = net.link_mbps ? `${fmt(net.link_mbps, 0)} Mbps` : "--";
    $("net-ip").textContent = net.ip || "--";
    $("net-iface").textContent = net.iface || "--";
  }

  /* ---------- weather ---------- */

  function applyWeather(w) {
    if (!w) return;
    const key = `${w.updated}|${w.stale}|${w.ok}|${w.error}`;
    if (key === lastWeatherKey) return;
    lastWeatherKey = key;

    const hasData = w.temp !== null && w.temp !== undefined;
    $("weather-icon").innerHTML = ICONS[weatherIconType(w)] || ICONS.overcast;
    $("weather-temp").textContent = hasData ? fmt(w.temp, 0) : "--";
    $("weather-text").textContent = w.disabled ? "气象已关闭" : w.ok ? (w.stale ? `${w.text || "--"} · 缓存` : w.text || "--") : "气象链路中断";
    $("weather-city").textContent = w.disabled ? "--" : w.city || (w.ok ? "LOCAL" : "定位不可用");
    $("weather-feels").textContent = hasData ? `${fmt(w.feels, 0)}°` : "--°";
    $("weather-humidity").textContent = hasData ? `${fmt(w.humidity, 0)}%` : "--%";
    $("weather-wind").textContent = hasData ? `${fmt(w.wind, 1)} m/s` : "--";
    $("weather-aqi").textContent = w.aqi === null || w.aqi === undefined ? "--" : `${Math.round(w.aqi)}`;
    $("weather-aqi-level").textContent = w.aqi_level || "--";
    $("weather-aqi-level").classList.toggle("hot", (num(w.aqi) || 0) >= 100 && (num(w.aqi) || 0) < 150);
    $("weather-aqi-level").classList.toggle("danger", (num(w.aqi) || 0) >= 150);
    const alert = w.alert || {};
    $("weather-alert").textContent = alert.text || (w.ok ? "无极端天气预警" : "--");
    $("weather-alert").classList.toggle("danger", alert.level === "high");
    $("weather-alert").classList.toggle("hot", alert.level === "medium");

    const clockOf = (iso) => (iso && iso.length >= 16 ? iso.slice(11, 16) : "--:--");
    $("sunrise").textContent = clockOf(w.sunrise);
    $("sunset").textContent = clockOf(w.sunset);

    const host = $("forecast");
    host.innerHTML = "";
    (w.days || []).slice(1, 6).forEach((day) => {
      const row = document.createElement("div");
      row.className = "fc-row";
      const date = (day.date || "").slice(5).replace("-", ".");
      row.innerHTML = `<span class="fc-date">${date}</span>` +
        `<span class="fc-icon">${ICONS[day.icon] || ICONS.overcast}</span>` +
        `<span class="fc-text">${day.text || "--"}</span>` +
        `<span class="fc-temp"><em>${fmt(day.max, 0)}°</em> / ${fmt(day.min, 0)}°</span>`;
      host.appendChild(row);
    });
  }

  /* ---------- audio ---------- */

  function drawAudio(audio) {
    const canvas = $("audio-canvas");
    const fitted = fit(canvas);
    if (!fitted) return;
    const { ctx, w, h } = fitted;
    ctx.clearRect(0, 0, w, h);

    const labelH = 11;
    const plotH = Math.max(8, h - labelH);
    ctx.strokeStyle = "rgba(247,246,241,0.09)";
    ctx.lineWidth = 1;
    for (let i = 0; i <= 3; i += 1) {
      const y = (plotH - 1) * (i / 3);
      ctx.beginPath();
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(w, y + 0.5);
      ctx.stroke();
    }

    const bands = (audio && audio.bands) || [];
    const n = Math.max(40, bands.length);
    peaksFalling = false;
    const slot = w / n;
    const barW = Math.max(1, slot - Math.max(1.2, slot * 0.2));
    for (let i = 0; i < n; i += 1) {
      const raw = clamp(bands[i] || 0, 0, 1);
      const v = Math.pow(raw, 1.22) * 0.76;
      const bh = v * (plotH - 4);
      const x = i * slot + (slot - barW) / 2;
      const y = plotH - bh;
      ctx.fillStyle = "rgba(247,246,241,0.72)";
      ctx.fillRect(x, y, barW, bh);
      if (v > 0.18) {
        ctx.fillStyle = "#F2B400";
        ctx.fillRect(x, y, barW, Math.min(3, bh));
      }
      peaks[i] = Math.max(v, (peaks[i] || 0) - 0.012);
      if (peaks[i] > v) peaksFalling = true;
      if (peaks[i] > 0.02) {
        ctx.fillStyle = "rgba(242,180,0,0.9)";
        ctx.fillRect(x, plotH - peaks[i] * (plotH - 4) - 1, barW, 1);
      }
    }

    const wave = (audio && audio.wave) || [];
    if (wave.length > 1) {
      ctx.beginPath();
      wave.forEach((v, i) => {
        const x = (i / (wave.length - 1)) * w;
        const y = plotH / 2 - clamp(v, -1, 1) * plotH * 0.3;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = "rgba(247,246,241,0.28)";
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    ctx.fillStyle = "rgba(247,246,241,0.35)";
    ctx.font = '6px "Cascadia Mono", Consolas, monospace';
    [60, 100, 1000, 4000, 16000].forEach((f) => {
      const ratio = Math.log(f / 60) / Math.log(16000 / 60);
      const x = ratio * (w - 12);
      const label = f >= 1000 ? `${f / 1000}k` : String(f);
      ctx.textAlign = f === 16000 ? "right" : f === 60 ? "left" : "center";
      ctx.fillText(`${label}Hz`, f === 16000 ? w - 1 : x, h - 1);
    });

    if (!audio || !audio.ok) {
      ctx.fillStyle = "rgba(247,246,241,0.35)";
      ctx.font = '7px "Cascadia Mono", Consolas, monospace';
      ctx.textAlign = "center";
      ctx.fillText("NO SIGNAL / 未捕获系统音频", w / 2, plotH / 2);
    } else if ((num(audio.level) || 0) < 0.004) {
      ctx.fillStyle = "rgba(247,246,241,0.3)";
      ctx.font = '7px "Cascadia Mono", Consolas, monospace';
      ctx.textAlign = "center";
      ctx.fillText("SIGNAL IDLE / 静音", w / 2, plotH / 2);
    }
  }

  function same(a, b) {
    if (!a || !b || a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  }

  function applyAudio(audio) {
    if (!audio) return;
    if (!peaksFalling && lastAudio && audio.samplerate === lastAudio.samplerate && audio.ok === lastAudio.ok && audio.enabled === lastAudio.enabled && audio.level === lastAudio.level
        && same(audio.bands, lastAudio.bands) && same(audio.wave, lastAudio.wave)) return;
    lastAudio = audio;
    drawAudio(audio);
    const level = num(audio.level) || 0;
    const db = level <= 0.001 ? "-∞" : (20 * Math.log10(level)).toFixed(1);
    const shown = db + " dB";
    if ($("audio-level").textContent !== shown) $("audio-level").textContent = shown;
    const caption = "WASAPI LOOPBACK · " + (audio.samplerate || 48000) / 1000 + " kHz · FFT 4096";
    const middle = document.querySelector(".audio-mid");
    if (middle.textContent !== caption) middle.textContent = caption;
    const device = audio.enabled ? "SYSTEM OUTPUT · " + (audio.samplerate || 48000) / 1000 + "K" : "AUDIO DISABLED";
    if ($("audio-device").textContent !== device) $("audio-device").textContent = device;
  }

  /* ---------- link / ticker ---------- */

  function setLink(mode) {
    lastLink = mode;
  }

  function updateTicker(frame) {
    const now = performance.now();
    if (now - lastTickerAt < 500) return;
    lastTickerAt = now;
    const system = frame.system || {};
    const sources = system.sources || {};
    const weather = frame.weather || {};
    const net = system.network || {};
    const primary = selectedDisplay || (system.display && system.display.primary) || {};
    const bits = [
      sources.sensor_cpu ? "SENSOR BRIDGE OK"
        : sources.cpu_temp_source === "mahm" ? "SENSOR FALLBACK: AB"
        : sources.sensor ? "SENSOR GPU ONLY" : "SENSOR BRIDGE OFF",
      sources.fps_active ? "FPS LIVE" : sources.rtss ? "FPS IDLE" : `PANEL ${primary.hz || "--"}HZ`,
      net.online === null ? "NET LOCAL" : net.online ? `NET ${fmt(net.ping_ms, 0)}ms` : "NET OFFLINE",
      primary.hz ? `PANEL ${primary.width}×${primary.height}@${primary.hz}Hz` : "PANEL --",
      frame.audio && frame.audio.ok ? "AUDIO LOOPBACK ON" : "AUDIO OFF",
      weather.disabled ? "WEATHER OFF" : weather.ok ? (weather.stale ? "WEATHER CACHED" : "WEATHER LIVE") : "WEATHER OFFLINE",
    ];
    $("footer-ticker").textContent = bits.join("  //  ");
  }

  function seedHistory(rows) {
    if (!Array.isArray(rows)) return;
    const take = (key) => rows.map((row) => row[key])
      .filter((value) => value !== null && value !== undefined)
      .slice(-HIST_LEN);
    hist.cpu = take("cpu");
    hist.gpu = take("gpu");
    hist.fps = take("fps");
    drawHistory($("cpu-chart"), hist.cpu, { emptyText: "AWAITING DATA" });
    drawHistory($("gpu-chart"), hist.gpu, { emptyText: "AWAITING DATA" });
    drawHistory($("fps-chart"), hist.fps, {
      dark: true,
      max: 240,
      emptyText: "STANDBY / NO 3D APP",
    });
  }

  function connect() {
    if (window.__hudSource) {
      try { window.__hudSource.close(); } catch (e) { /* ignore */ }
    }
    const source = new EventSource("/stream?compact=1");
    window.__hudSource = source;
    source.onopen = () => {
      setLink("online");
    };
    source.addEventListener("init", (event) => {
      try {
        const payload = JSON.parse(event.data);
        seedHistory(payload.history);
      } catch (e) { /* ignore */ }
    });
    source.onmessage = (event) => {
      let frame;
      try { frame = JSON.parse(event.data); } catch (e) { return; }
      lastFrameAt = performance.now();
      setLink("online");
      if (frame.system) applySystem(frame.system);
      if (frame.weather) applyWeather(frame.weather);
      if (frame.audio) applyAudio(frame.audio);
      if (frame.system) updateTicker(frame);
    };
    source.onerror = () => {
      setLink("reconnect");
      if (source.readyState === EventSource.CLOSED) {
        setTimeout(connect, 2000);
      }
    };
  }

  function watchdog() {
    const silent = performance.now() - lastFrameAt;
    if (silent > 3000) setLink("lost");
  }

  /* ---------- input ---------- */

  function initInput() {
    let idleTimer = 0;
    const wake = () => {
      document.body.classList.remove("idle");
      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => document.body.classList.add("idle"), 5000);
    };
    document.addEventListener("mousemove", wake, { passive: true });
    document.addEventListener("mousedown", wake, { passive: true });
    wake();

    document.addEventListener("keydown", (event) => {
      if (event.key === "f" || event.key === "F") {
        if (!document.fullscreenElement) {
          document.documentElement.requestFullscreen().catch(() => {});
        } else {
          document.exitFullscreen().catch(() => {});
        }
      }
    });

    document.addEventListener("dblclick", () => document.body.classList.toggle("idle"));
  }

  /* ---------- weather / agenda ---------- */

  let scheduleItems = [];
  let agendaCursor = new Date();
  let agendaSelected = "";
  let agendaRotateTimer = 0;
  let agendaViewTimer = 0;
  let agendaEnterTimer = 0;
  let agendaRotateMin = 3;
  let editingAgendaId = "";
  let activeAgendaReminder = null;
  let agendaBlinkTimer = 0;
  const agendaAck = new Set();
  const agendaSnooze = new Map();
  const agendaLastDue = new Map();

  function agendaKey(date) {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  }

  function agendaStart(item) {
    return new Date(`${item.date}T${item.start || "00:00"}:00`);
  }

  function agendaEnd(item) {
    return new Date(`${item.date}T${item.end || item.start || "00:00"}:00`);
  }

  function agendaStatus(item) {
    if (item.done) return { key: "done", text: "已完成" };
    const now = new Date();
    if (now >= agendaEnd(item)) return { key: "expired", text: "未完成" };
    if (now >= agendaStart(item)) return { key: "active", text: "进行中" };
    return { key: "pending", text: "待完成" };
  }

  function agendaTimeValue(date) {
    return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
  }

  function agendaPlusHour(value) {
    const [hour, minute] = String(value || "09:00").split(":").map(Number);
    const total = ((hour || 0) * 60 + (minute || 0) + 60) % 1440;
    return `${pad(Math.floor(total / 60))}:${pad(total % 60)}`;
  }

  function agendaImportance() {
    const checked = document.querySelector('input[name="agenda-importance"]:checked');
    return checked && checked.value === "important" ? "important" : "normal";
  }

  function setAgendaImportance(value) {
    const checked = document.querySelector(`input[name="agenda-importance"][value="${value}"]`);
    if (checked) checked.checked = true;
  }

  function setAgendaOffset(totalMinutes) {
    const total = Math.max(0, Number(totalMinutes) || 0);
    $("agenda-remind-days").value = Math.floor(total / 1440);
    $("agenda-remind-hours").value = Math.floor((total % 1440) / 60);
    $("agenda-remind-minutes").value = total % 60;
  }

  function agendaOffset() {
    return Math.max(0, Number($("agenda-remind-days").value || 0)) * 1440
      + Math.max(0, Number($("agenda-remind-hours").value || 0)) * 60
      + Math.max(0, Number($("agenda-remind-minutes").value || 0));
  }

  function agendaItemsOn(date) {
    return scheduleItems
      .filter((item) => item.date === date)
      .sort((a, b) => String(a.start).localeCompare(String(b.start)));
  }

  function agendaDotClass(item) {
    const status = agendaStatus(item);
    if (status.key === "done") return "done";
    if (status.key === "expired") return "expired";
    if (item.importance === "important") return "important";
    return "";
  }

  function renderAgenda() {
    const grid = $("agenda-grid");
    if (!grid) return;
    const year = agendaCursor.getFullYear();
    const month = agendaCursor.getMonth();
    $("agenda-month").textContent = `${year}.${pad(month + 1)}`;
    const first = new Date(year, month, 1);
    const offset = (first.getDay() + 6) % 7;
    const start = new Date(year, month, 1 - offset);
    const today = agendaKey(new Date());
    grid.innerHTML = "";
    for (let i = 0; i < 42; i += 1) {
      const date = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
      const key = agendaKey(date);
      const items = agendaItemsOn(key);
      const cell = document.createElement("div");
      cell.className = "agenda-day";
      cell.dataset.date = key;
      cell.setAttribute("role", "gridcell");
      if (date.getMonth() !== month) cell.classList.add("outside");
      if (key === today) cell.classList.add("today");
      if (key === agendaSelected) cell.classList.add("selected");
      const number = document.createElement("span");
      number.textContent = String(date.getDate());
      const dots = document.createElement("span");
      dots.className = "agenda-dots";
      for (const item of items.slice(0, 3)) {
        const dot = document.createElement("i");
        const dotClass = agendaDotClass(item);
        if (dotClass) dot.className = dotClass;
        dots.appendChild(dot);
      }
      cell.append(number, dots);
      grid.appendChild(cell);
    }

    const selectedDate = new Date(`${agendaSelected}T00:00:00`);
    $("agenda-day-label").textContent = `${pad(selectedDate.getMonth() + 1)}.${pad(selectedDate.getDate())} ${WEEK_EN[selectedDate.getDay()]} / ${WEEK_CN[selectedDate.getDay()]}`;
    const host = $("agenda-list");
    host.innerHTML = "";
    const items = agendaItemsOn(agendaSelected);
    if (!items.length) {
      const empty = document.createElement("div");
      empty.className = "agenda-empty";
      empty.textContent = "当天暂无日程，点 + 添加";
      host.appendChild(empty);
      return;
    }
    for (const item of items) {
      const status = agendaStatus(item);
      const row = document.createElement("div");
      row.className = "agenda-item";
      if (item.importance === "important") row.classList.add("important");
      if (status.key === "done") row.classList.add("done");
      if (status.key === "expired") row.classList.add("expired");
      const time = document.createElement("span");
      time.className = "agenda-item-time";
      time.textContent = `${item.start}–${item.end}`;
      const title = document.createElement("span");
      title.className = "agenda-item-title";
      title.textContent = item.title;
      const state = document.createElement("span");
      state.className = "agenda-item-status";
      state.textContent = status.text;
      row.append(time, title, state);
      row.addEventListener("click", () => openAgendaEditor(item));
      host.appendChild(row);
    }
  }

  function setAgendaPanel(mode, manual = false, animate = true) {
    const previous = agendaPanel;
    agendaPanel = mode;
    const agenda = mode === "agenda";
    const oldView = previous === "agenda" ? $("agenda-view") : $("weather-view");
    const newView = agenda ? $("agenda-view") : $("weather-view");
    $("weather-panel-label").textContent = agenda ? "AGENDA / 日程" : "WEATHER / 天气";
    $("weather-toggle").textContent = agenda ? "WEATHER" : "AGENDA";
    if (animate && previous !== mode) {
      clearTimeout(agendaViewTimer);
      clearTimeout(agendaEnterTimer);
      // Phase 1: the old view leaves completely.
      newView.hidden = true;
      newView.classList.remove("view-in-right", "view-out-left");
      oldView.hidden = false;
      oldView.classList.remove("view-in-right");
      oldView.classList.add("view-out-left");
      agendaViewTimer = setTimeout(() => {
        oldView.hidden = true;
        oldView.classList.remove("view-out-left");
        // Phase 2: only then does the new view enter from the right.
        newView.hidden = false;
        newView.classList.remove("view-in-right");
        void newView.offsetWidth;
        newView.classList.add("view-in-right");
        agendaEnterTimer = setTimeout(() => {
          newView.classList.remove("view-in-right");
        }, 300);
      }, 240);
    } else {
      clearTimeout(agendaViewTimer);
      clearTimeout(agendaEnterTimer);
      oldView.hidden = true;
      newView.hidden = false;
      newView.classList.remove("view-out-left", "view-in-right");
    }
    if (agenda) renderAgenda();
    if (manual) resetAgendaRotate();
  }

  function resetAgendaRotate() {
    clearInterval(agendaRotateTimer);
    agendaRotateTimer = setInterval(() => {
      if (!$("tour").hidden) return;
      if (!$("agenda-editor").hidden || activeAgendaReminder) return;
      setAgendaPanel(agendaPanel === "weather" ? "agenda" : "weather");
    }, agendaRotateMin * 60000);
  }

  function closeAgendaEditor() {
    $("agenda-editor").hidden = true;
    editingAgendaId = "";
  }

  function openAgendaEditor(item = null) {
    const today = agendaKey(new Date());
    const date = item ? item.date : (agendaSelected || today);
    let start = item ? item.start : "";
    if (!start) {
      if (date === today) {
        const later = new Date(Date.now() + 60 * 60000);
        start = agendaTimeValue(later);
      } else {
        start = "09:00";
      }
    }
    const end = item ? item.end : agendaPlusHour(start);
    editingAgendaId = item ? item.id : "";
    $("agenda-editor-title").textContent = item ? "编辑日程" : "添加日程";
    $("agenda-date").value = date;
    $("agenda-start").value = start;
    $("agenda-end").value = end;
    $("agenda-title").value = item ? item.title : "";
    $("agenda-place").value = item ? item.place || "" : "";
    $("agenda-notes").value = item ? item.notes || "" : "";
    setAgendaImportance(item && item.importance === "important" ? "important" : "normal");
    setAgendaOffset(item ? item.remind_before : 10);
    $("agenda-remind-count").value = item ? item.remind_count : 1;
    $("agenda-remind-every").value = item ? item.remind_every : 5;
    $("agenda-done").checked = Boolean(item && item.done);
    $("agenda-delete").style.display = item ? "" : "none";
    $("agenda-editor").hidden = false;
    $("agenda-title").focus();
  }

  async function agendaRequest(url, options = {}) {
    const response = await fetch(url, { cache: "no-store", ...options });
    const data = await response.json();
    if (!response.ok || data.ok === false) throw new Error(data.error || `HTTP ${response.status}`);
    return data;
  }

  async function loadAgenda() {
    try {
      const data = await agendaRequest("/api/schedule");
      scheduleItems = Array.isArray(data.items) ? data.items : [];
      renderAgenda();
      checkAgendaReminders();
    } catch (_) {
      scheduleItems = [];
      renderAgenda();
    }
  }

  async function saveAgenda(event) {
    event.preventDefault();
    const payload = {
      id: editingAgendaId,
      date: $("agenda-date").value,
      start: $("agenda-start").value,
      end: $("agenda-end").value,
      title: $("agenda-title").value,
      place: $("agenda-place").value,
      notes: $("agenda-notes").value,
      importance: agendaImportance(),
      remind_before: agendaOffset(),
      remind_count: Number($("agenda-remind-count").value || 0),
      remind_every: Number($("agenda-remind-every").value || 5),
      done: $("agenda-done").checked,
    };
    try {
      const data = await agendaRequest("/api/schedule", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const item = data.item;
      const index = scheduleItems.findIndex((entry) => entry.id === item.id);
      if (index >= 0) scheduleItems[index] = item;
      else scheduleItems.push(item);
      agendaAck.delete(item.id);
      agendaSnooze.delete(item.id);
      agendaLastDue.delete(item.id);
      agendaSelected = item.date;
      agendaCursor = new Date(`${item.date}T00:00:00`);
      closeAgendaEditor();
      renderAgenda();
    } catch (_) {
      // Keep the editor open so the user can retry.
    }
  }

  async function deleteAgenda() {
    if (!editingAgendaId) return;
    try {
      await agendaRequest("/api/schedule/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: editingAgendaId }),
      });
      scheduleItems = scheduleItems.filter((item) => item.id !== editingAgendaId);
      closeAgendaEditor();
      renderAgenda();
    } catch (_) {
      // Keep the editor open.
    }
  }

  function playAgendaDing() {
    try {
      const AudioCtor = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtor) return;
      if (!window.__agendaAudio) window.__agendaAudio = new AudioCtor();
      const ctx = window.__agendaAudio;
      if (ctx.state === "suspended") ctx.resume();
      [0, 0.3].forEach((offset) => {
        const oscillator = ctx.createOscillator();
        const gain = ctx.createGain();
        oscillator.type = "sine";
        oscillator.frequency.value = 880;
        gain.gain.setValueAtTime(0.0001, ctx.currentTime + offset);
        gain.gain.exponentialRampToValueAtTime(0.22, ctx.currentTime + offset + 0.015);
        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + offset + 0.16);
        oscillator.connect(gain).connect(ctx.destination);
        oscillator.start(ctx.currentTime + offset);
        oscillator.stop(ctx.currentTime + offset + 0.18);
      });
    } catch (_) {
      // Audio is optional; the visual alert still works.
    }
  }

  function clearAgendaBlink() {
    clearTimeout(agendaBlinkTimer);
    agendaBlinkTimer = 0;
    $("weather-panel").classList.remove("reminder-alert", "important");
  }

  function hideAgendaReminder() {
    $("agenda-reminder").hidden = true;
    activeAgendaReminder = null;
    clearAgendaBlink();
    resetAgendaRotate();
  }

  function triggerAgendaReminder(item) {
    if (activeAgendaReminder) return;
    if (!$("agenda-editor").hidden) closeAgendaEditor();
    activeAgendaReminder = item;
    setAgendaPanel("agenda");
    $("agenda-reminder-title").textContent = item.title;
    $("agenda-reminder-time").textContent = `${item.start}–${item.end}`;
    $("agenda-reminder-meta").textContent = [item.place, item.notes].filter(Boolean).join(" · ") || "日程提醒";
    $("agenda-reminder").classList.toggle("important", item.importance === "important");
    $("agenda-reminder").hidden = false;
    const panel = $("weather-panel");
    panel.classList.remove("important");
    panel.classList.toggle("important", item.importance === "important");
    panel.classList.remove("reminder-alert");
    void panel.offsetWidth;
    panel.classList.add("reminder-alert");
    clearTimeout(agendaBlinkTimer);
    agendaBlinkTimer = setTimeout(() => {
      clearAgendaBlink();
      if (activeAgendaReminder) {
        $("agenda-reminder").hidden = true;
        activeAgendaReminder = null;
        resetAgendaRotate();
      }
    }, 20000);
    playAgendaDing();
  }

  function acknowledgeAgendaReminder() {
    if (activeAgendaReminder) agendaAck.add(activeAgendaReminder.id);
    hideAgendaReminder();
  }

  function snoozeAgendaReminder() {
    if (!activeAgendaReminder) return;
    agendaSnooze.set(activeAgendaReminder.id, Date.now() + 5 * 60000);
    hideAgendaReminder();
  }

  function reminderTimes(item) {
    const count = Math.max(0, Number(item.remind_count) || 0);
    const before = Math.max(0, Number(item.remind_before) || 0);
    const every = Math.max(1, Number(item.remind_every) || 5);
    const start = agendaStart(item);
    const times = [];
    for (let i = 0; i < count; i += 1) {
      const due = new Date(start.getTime() - (before + i * every) * 60000);
      if (due <= start) times.push(due);
    }
    return times;
  }

  function checkAgendaReminders() {
    const now = new Date();
    if (activeAgendaReminder) {
      if (now >= agendaEnd(activeAgendaReminder)) hideAgendaReminder();
      return;
    }
    for (const item of scheduleItems) {
      if (item.done || now >= agendaEnd(item) || agendaAck.has(item.id)) continue;
      const snoozeUntil = agendaSnooze.get(item.id);
      if (snoozeUntil) {
        if (now.getTime() < snoozeUntil) continue;
        agendaSnooze.delete(item.id);
        triggerAgendaReminder(item);
        return;
      }
      const dueList = reminderTimes(item);
      let due = null;
      for (const time of dueList) {
        if (time <= now) due = time;
      }
      if (!due) continue;
      const last = agendaLastDue.get(item.id) || 0;
      if (due.getTime() > last) {
        agendaLastDue.set(item.id, due.getTime());
        triggerAgendaReminder(item);
        return;
      }
    }
  }

  function initAgenda() {
    agendaSelected = agendaKey(new Date());
    agendaCursor = new Date(`${agendaSelected}T00:00:00`);
    agendaCursor.setDate(1);
    const storedRotate = Number(localStorage.getItem("endfieldAgendaRotate"));
    if ([1, 3, 5, 10, 15, 30].includes(storedRotate)) agendaRotateMin = storedRotate;
    $("agenda-rotate").value = String(agendaRotateMin);
    $("agenda-rotate").addEventListener("change", () => {
      agendaRotateMin = Math.max(1, Number($("agenda-rotate").value) || 3);
      localStorage.setItem("endfieldAgendaRotate", String(agendaRotateMin));
      resetAgendaRotate();
    });
    $("weather-toggle").addEventListener("click", () => {
      setAgendaPanel(agendaPanel === "weather" ? "agenda" : "weather", true);
    });
    $("agenda-prev").addEventListener("click", () => {
      agendaCursor.setMonth(agendaCursor.getMonth() - 1);
      renderAgenda();
    });
    $("agenda-next").addEventListener("click", () => {
      agendaCursor.setMonth(agendaCursor.getMonth() + 1);
      renderAgenda();
    });
    $("agenda-add").addEventListener("click", () => {
      setAgendaPanel("agenda", true);
      openAgendaEditor();
    });
    $("agenda-grid").addEventListener("click", (event) => {
      const cell = event.target.closest(".agenda-day");
      if (!cell || !cell.dataset.date) return;
      agendaSelected = cell.dataset.date;
      const selected = new Date(`${agendaSelected}T00:00:00`);
      if (selected.getMonth() !== agendaCursor.getMonth()) {
        agendaCursor = new Date(selected.getFullYear(), selected.getMonth(), 1);
      }
      renderAgenda();
    });
    $("agenda-form").addEventListener("submit", saveAgenda);
    $("agenda-close").addEventListener("click", closeAgendaEditor);
    $("agenda-cancel").addEventListener("click", closeAgendaEditor);
    $("agenda-delete").addEventListener("click", deleteAgenda);
    $("agenda-editor").addEventListener("click", (event) => {
      if (event.target === $("agenda-editor")) closeAgendaEditor();
    });
    $("agenda-ok").addEventListener("click", acknowledgeAgendaReminder);
    $("agenda-snooze").addEventListener("click", snoozeAgendaReminder);
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !$("agenda-editor").hidden) closeAgendaEditor();
    });
    setAgendaPanel("weather", false, false);
    resetAgendaRotate();
    loadAgenda();
    setInterval(checkAgendaReminders, 1000);
    setInterval(renderAgenda, 60000);
  }

  /* ---------- first-run tour ---------- */

  const TOUR_STEPS = [
    {
      selector: ".clock-panel",
      title: "当地时间",
      body: "显示系统时间、日期、星期和日出日落，并跟随系统时区。",
    },
    {
      selector: "#weather-panel",
      view: "weather",
      title: "天气与日程",
      body: "天气显示温度、湿度、风速和预报。右上角可切换天气与日程，并设置自动轮换分钟数；日程支持日历、重要性和提醒。",
    },
    {
      selector: ".weather-head-actions",
      view: "weather",
      title: "天气与日程切换",
      body: "左侧按钮切换天气和日程；右侧自动间隔可选择 1、3、5、10、15、30 分钟。手动切换会重新计时。",
    },
    {
      selector: "#agenda-view",
      view: "agenda",
      title: "日程日期选择",
      body: "左右箭头翻月，点击日期查看当天日程，点“添加”安排新日程。",
    },
    {
      selector: "#cpu-panel",
      title: "中央处理器",
      body: "显示处理器占用、温度、功率和频率。硬件未提供的读数显示为 --。",
    },
    {
      selector: "#gpu-panel",
      title: "图形处理器",
      body: "显示显卡占用、温度、频率和最近负载曲线。",
    },
    {
      selector: ".thermal-panel",
      title: "温度",
      body: "集中显示处理器和显卡温度，接近阈值时会变色。",
    },
    {
      selector: ".memory-panel",
      title: "内存与存储",
      body: "显示内存、显存和各硬盘分区的使用情况。",
    },
    {
      selector: "#fps-panel",
      title: "帧率与刷新率",
      body: "有可用的游戏帧率数据时显示 FPS。其他时间显示屏幕刷新率。",
    },
    {
      selector: ".fps-screen-pick",
      title: "帧率来源显示器",
      body: "点这里选择主显示器或副显示器，统计所选屏幕上的三维程序帧率或刷新率。",
    },
    {
      selector: ".fps-main",
      title: "刷新率与帧率切换",
      body: "没有三维程序时显示刷新率，检测到程序帧率后自动切换为帧率，并保留负载曲线。",
    },
    {
      selector: ".runtime-panel",
      title: "运行状态",
      body: "显示运行时长和启动时间。有电池放电读数时显示整机功耗。",
    },
    {
      selector: ".audio-panel",
      title: "系统音频",
      body: "显示系统声音的实时频谱和输出电平。",
    },
    {
      selector: ".net-panel",
      title: "网络",
      body: "显示上下行速度、无线网络、信号质量、延迟和网络地址。",
    },
    {
      selector: ".topbar",
      view: "weather",
      title: "顶栏与帮助",
      body: "右上角问号可重新打开教程，退出按钮关闭界面；按全屏键切换全屏。",
    },
  ];

  let tourIndex = 0;
  let tourResizeBound = false;

  function positionTour() {
    const step = TOUR_STEPS[tourIndex];
    if (!step) return;
    const target = document.querySelector(step.selector);
    const spot = $("tour-spot");
    const card = document.querySelector(".tour-card");
    if (!target || !spot || !card) return;
    const rect = target.getBoundingClientRect();
    const pad = 6;
    spot.style.left = `${rect.left - pad}px`;
    spot.style.top = `${rect.top - pad}px`;
    spot.style.width = `${rect.width + pad * 2}px`;
    spot.style.height = `${rect.height + pad * 2}px`;

    const cardWidth = Math.min(390, window.innerWidth - 28);
    card.style.width = `${cardWidth}px`;
    const cardHeight = card.offsetHeight || 190;
    let top = rect.bottom + 14;
    if (top + cardHeight > window.innerHeight - 10) {
      top = rect.top - cardHeight - 14;
    }
    top = Math.max(10, Math.min(window.innerHeight - cardHeight - 10, top));
    let left = Math.max(10, Math.min(window.innerWidth - cardWidth - 10, rect.left));
    if (left + cardWidth > window.innerWidth - 10) left = window.innerWidth - cardWidth - 10;
    card.style.left = `${left}px`;
    card.style.top = `${top}px`;
  }

  function renderTour() {
    const step = TOUR_STEPS[tourIndex];
    if (!step) return;
    if (step.view) setAgendaPanel(step.view, false, false);
    $("tour-step").textContent = `${pad(tourIndex + 1)} / ${pad(TOUR_STEPS.length)}`;
    $("tour-title").textContent = step.title;
    $("tour-body").textContent = step.body;
    $("tour-prev").disabled = tourIndex === 0;
    $("tour-next").textContent = tourIndex === TOUR_STEPS.length - 1 ? "完成" : "下一步";
    requestAnimationFrame(() => {
      positionTour();
      requestAnimationFrame(positionTour);
    });
  }

  function openTour() {
    tourIndex = 0;
    $("tour").hidden = false;
    renderTour();
    $("tour-next").focus();
  }

  function closeTour() {
    $("tour").hidden = true;
    localStorage.setItem("endfieldTutorialDone", "1");
  }

  function initTour() {
    $("tutorial-open").addEventListener("click", openTour);
    $("tour-skip").addEventListener("click", closeTour);
    $("tour-prev").addEventListener("click", () => {
      if (tourIndex > 0) {
        tourIndex -= 1;
        renderTour();
      }
    });
    $("tour-next").addEventListener("click", () => {
      if (tourIndex >= TOUR_STEPS.length - 1) {
        closeTour();
      } else {
        tourIndex += 1;
        renderTour();
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !$("tour").hidden) closeTour();
    });
    if (!tourResizeBound) {
      tourResizeBound = true;
      window.addEventListener("resize", () => {
        if (!$("tour").hidden) positionTour();
      });
    }
    if (!CAPTURE_MODE && localStorage.getItem("endfieldTutorialDone") !== "1") {
      setTimeout(() => {
        if ($("tour").hidden && $("agenda-editor").hidden && !activeAgendaReminder) openTour();
      }, 1200);
    }
  }

  /* ---------- boot ---------- */

  function performExit() {
    const button = $("hud-exit");
    if (button) button.disabled = true;
    fetch("/api/quit", { method: "POST", cache: "no-store" }).catch(() => {}).finally(() => {
      setTimeout(() => window.close(), 180);
    });
  }

  function openExitConfirm(force = false) {
    $("exit-remember").checked = false;
    $("exit-confirm").dataset.force = force ? "1" : "";
    $("exit-confirm").hidden = false;
    $("exit-cancel").focus();
  }

  function closeExitConfirm() {
    $("exit-confirm").hidden = true;
    $("exit-confirm").dataset.force = "";
  }

  function initExit() {
    const button = $("hud-exit");
    if (!button) return;
    button.addEventListener("click", (event) => {
      const direct = localStorage.getItem("endfieldExitMode") === "direct";
      if (direct && !event.shiftKey) {
        performExit();
        return;
      }
      openExitConfirm(event.shiftKey);
    });
    $("exit-cancel").addEventListener("click", closeExitConfirm);
    $("exit-confirm").addEventListener("click", (event) => {
      if (event.target === $("exit-confirm")) closeExitConfirm();
    });
    $("exit-accept").addEventListener("click", () => {
      const force = $("exit-confirm").dataset.force === "1";
      if ($("exit-remember").checked) {
        localStorage.setItem("endfieldExitMode", "direct");
      } else if (force) {
        localStorage.removeItem("endfieldExitMode");
      }
      closeExitConfirm();
      performExit();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !$("exit-confirm").hidden) closeExitConfirm();
    });
  }

  function boot() {
    initTicks();
    initGauge("cpu-gauge", "cpu-ticks");
    initGauge("gpu-gauge", "gpu-ticks");
    buildCoreBars();
    buildGpuStrip();
    initExit();
    initScreenPicker();
    initAgenda();
    initTour();
    tickClock();
    setInterval(tickClock, 250);
    setInterval(watchdog, 1000);
    initInput();
    connect();

    window.addEventListener("resize", () => {
      drawHistory($("cpu-chart"), hist.cpu, {});
      drawHistory($("gpu-chart"), hist.gpu, {});
      drawHistory($("fps-chart"), hist.fps, {
        dark: true, max: 240,
        emptyText: "STANDBY / NO 3D APP",
      });
      if (lastAudio) drawAudio(lastAudio);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
