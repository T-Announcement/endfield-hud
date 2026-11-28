(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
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
  const peaks = new Array(64).fill(0);
  let lastSysTs = 0;
  let lastFrameAt = performance.now();
  let lastWeatherKey = "";
  let lastAudio = null;
  let lastLink = "sync";
  let lastTickerAt = 0;
  let linkTimer = null;
  let primaryDisplay = null;
  let selectedDisplay = null;
  let lastMonitorSig = "";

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

  function buildCoreBars() {
    const host = $("cpu-cores");
    if (host.childElementCount !== 24) {
      host.innerHTML = "";
      for (let i = 0; i < 24; i += 1) {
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

  function tickClock() {
    const d = new Date();
    $("clock-hm").textContent = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
    $("clock-s").textContent = pad(d.getSeconds());
    $("clock-date").textContent = `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}`;
    $("clock-week").textContent = `${WEEK_EN[d.getDay()]} / ${WEEK_CN[d.getDay()]}`;
    const yearStart = new Date(d.getFullYear(), 0, 0);
    const dayOfYear = Math.floor((d - yearStart) / 86400000);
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
    el.classList.toggle("hot", valid && v >= threshold && v < 90);
    el.classList.toggle("danger", valid && v >= 90);
  }

  function setCoreBars(values) {
    buildCoreBars();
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

  function renderDisks(disks) {
    const host = $("disk-grid");
    if (!host) return;
    const list = Array.isArray(disks) ? disks : [];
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

  function renderScreenOptions(monitors, selected) {
    const select = $("fps-screen");
    if (!select) return;
    const sig = monitors.map((m) => `${m.index}:${m.label}:${m.width}:${m.height}:${m.hz}`).join("|");
    if (sig !== lastMonitorSig) {
      lastMonitorSig = sig;
      select.innerHTML = "";
      for (const monitor of monitors) {
        const option = document.createElement("option");
        option.value = String(monitor.index);
        const name = monitor.primary ? "PRIMARY" : `DISPLAY ${monitor.index + 1}`;
        option.textContent = `${name} ${monitor.width}×${monitor.height}`;
        select.appendChild(option);
      }
    }
    const wanted = monitors.some((m) => m.index === selected) ? String(selected) : "0";
    if (select.value !== wanted) select.value = wanted;
  }

  function initScreenPicker() {
    const select = $("fps-screen");
    if (!select) return;
    select.addEventListener("change", async () => {
      const index = Number(select.value);
      try {
        await fetch("/api/fps_screen", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ index }),
        });
      } catch (_) {
        // The next snapshot keeps the last known selection if the request failed.
      }
    });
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
    $("cpu-temp").classList.toggle("hot", num(cpu.temp) !== null && num(cpu.temp) >= 88 && num(cpu.temp) < 90);
    $("cpu-temp").classList.toggle("danger", num(cpu.temp) !== null && num(cpu.temp) >= 90);
    $("cpu-power").textContent = cpu.power === null || cpu.power === undefined ? "--" : `${fmt(cpu.power, 1)} W`;
    $("cpu-clock").textContent = cpu.clock === null || cpu.clock === undefined ? "--" : `${fmt(cpu.clock, 0)} MHz`;
    $("cpu-code").textContent = `${(cpu.physical || 0)}C · ${(cpu.logical || 0)}T`;
    setGauge("cpu-gauge", cpu.usage);
    setCoreBars(cpu.cores || []);

    $("gpu-usage").textContent = fmt(gpu.usage, 0);
    $("gpu-load").textContent = `${fmt(gpu.usage, 1)}%`;
    $("gpu-temp").textContent = gpu.temp === null || gpu.temp === undefined ? "--" : `${fmt(gpu.temp, 0)} °C`;
    $("gpu-temp").classList.toggle("hot", num(gpu.temp) !== null && num(gpu.temp) >= 82 && num(gpu.temp) < 90);
    $("gpu-temp").classList.toggle("danger", num(gpu.temp) !== null && num(gpu.temp) >= 90);
    $("gpu-power").textContent = gpu.power === null || gpu.power === undefined ? "--" : `${fmt(gpu.power, 1)} W`;
    $("gpu-clock").textContent = gpu.clock === null || gpu.clock === undefined ? "--" : `${fmt(gpu.clock, 0)} MHz`;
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

    setHot($("cpu-panel"), cpu.temp_max, 88);
    setHot($("gpu-panel"), gpu.temp, 82);

    const cpuTemp = cpu.temp_max !== null && cpu.temp_max !== undefined ? cpu.temp_max : cpu.temp;
    $("thermal-cpu").innerHTML = `${fmt(cpuTemp, 0)}<em>°C</em>`;
    $("thermal-cpu").classList.toggle("hot", (num(cpuTemp) || 0) >= 88 && (num(cpuTemp) || 0) < 90);
    $("thermal-cpu").classList.toggle("danger", (num(cpuTemp) || 0) >= 90);
    $("thermal-cpu-bar").style.width = `${clamp(num(cpuTemp) || 0, 0, 100)}%`;
    $("thermal-cpu-bar").classList.toggle("hot", (num(cpuTemp) || 0) >= 88 && (num(cpuTemp) || 0) < 90);
    $("thermal-cpu-bar").classList.toggle("danger", (num(cpuTemp) || 0) >= 90);
    $("thermal-cpu-note").textContent = cpu.temp !== null && cpu.temp !== undefined ? `PKG ${fmt(cpu.temp, 0)}` : "PKG --";

    $("thermal-gpu").innerHTML = `${fmt(gpu.temp, 0)}<em>°C</em>`;
    $("thermal-gpu").classList.toggle("hot", (num(gpu.temp) || 0) >= 82 && (num(gpu.temp) || 0) < 90);
    $("thermal-gpu").classList.toggle("danger", (num(gpu.temp) || 0) >= 90);
    $("thermal-gpu-bar").style.width = `${clamp(num(gpu.temp) || 0, 0, 100)}%`;
    $("thermal-gpu-bar").classList.toggle("hot", (num(gpu.temp) || 0) >= 82 && (num(gpu.temp) || 0) < 90);
    $("thermal-gpu-bar").classList.toggle("danger", (num(gpu.temp) || 0) >= 90);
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
    $("sys-uptime").textContent = formatUptime(system.uptime_s);
    $("footer-uptime").textContent = formatUptime(system.uptime_s);
    $("sys-power-total").textContent = system.total_power === null || system.total_power === undefined
      ? "--" : fmt(system.total_power, 1);
    $("sys-power-src").textContent = system.total_power === null || system.total_power === undefined
      ? "" : system.total_power_source === "battery" ? "BATT" : "EST";

    const sources = system.sources || {};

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
    const holder = $("fps-value").parentElement;
    holder.classList.toggle("off", !active && !hasPanel);
    $("fps-label").textContent = active ? "FRAME RATE / 帧率" : hasPanel ? "REFRESH RATE / 刷新率" : "FRAME RATE / 帧率";
    if (active) {
      $("fps-value").textContent = fmt(fps.fps, 0);
      $("fps-unit").textContent = "FPS";
      $("fps-frame").textContent = `${fmt(fps.frame_ms, 1)} ms`;
      $("fps-app").textContent = `${(fps.app || "3D APPLICATION").toUpperCase()} · ${screenName} · PID ${fps.pid || "--"}`;
      $("fps-source").textContent = stale ? `${screenName} · HOLD` : `${screenName} · ${fps.source || "RTSS"}`;
    } else if (hasPanel) {
      $("fps-value").textContent = fmt(screen.hz, 0);
      $("fps-unit").textContent = "HZ";
      $("fps-frame").textContent = "--";
      $("fps-app").textContent = `${screenName} PANEL · ${screen.width}×${screen.height} · GAME FPS --`;
      $("fps-source").textContent = `PANEL · ${screen.hz}Hz`;
    } else {
      $("fps-value").textContent = "STANDBY";
      $("fps-unit").textContent = "FPS";
      $("fps-frame").textContent = "--";
      $("fps-app").textContent = `NO 3D APP ON ${screenName} / 等待三维程序`;
      $("fps-source").textContent = fps.reason === "RTSS shared memory not found" ? `${screenName} · RTSS OFF` : `${screenName} · IDLE`;
    }
    if (screen && screen.width) {
      $("fps-view").textContent = `${Math.round(screen.width)}×${Math.round(screen.height)} · ${screen.hz || "--"}Hz`;
    } else {
      $("fps-view").textContent = `${window.innerWidth}×${window.innerHeight}`;
    }
    drawHistory($("fps-chart"), active ? hist.fps : [], {
      dark: true,
      max: Math.max(60, Math.max(0, ...hist.fps) * 1.15),
      emptyText: active ? "" : (hasPanel ? `NO 3D APP · PANEL ${screen.hz}HZ` : "STANDBY / NO 3D APP"),
    });
  }

  function applyNetwork(net) {
    const online = !!net.online;
    $("net-status").textContent = online ? "ONLINE" : "OFFLINE";
    $("net-status").style.color = online ? "var(--accent)" : "var(--danger)";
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
    $("weather-text").textContent = w.ok ? (w.stale ? `${w.text || "--"} · 缓存` : w.text || "--") : "气象链路中断";
    $("weather-city").textContent = w.city || "北京 · 海淀";
    $("weather-feels").textContent = hasData ? `${fmt(w.feels, 0)}°` : "--°";
    $("weather-humidity").textContent = hasData ? `${fmt(w.humidity, 0)}%` : "--%";
    $("weather-wind").textContent = hasData ? `${fmt(w.wind, 1)} m/s` : "--";
    $("weather-aqi").textContent = w.aqi === null || w.aqi === undefined ? "--" : `${Math.round(w.aqi)}`;
    $("weather-aqi-level").textContent = w.aqi_level || "--";
    $("weather-aqi-level").classList.toggle("hot", (num(w.aqi) || 0) >= 100 && (num(w.aqi) || 0) < 150);
    $("weather-aqi-level").classList.toggle("danger", (num(w.aqi) || 0) >= 150);
    const alert = w.alert || {};
    $("weather-alert").textContent = alert.text || "无极端天气预警";
    $("weather-alert").classList.toggle("danger", alert.level === "high");
    $("weather-alert").classList.toggle("hot", alert.level === "medium");

    let status = "OFFLINE";
    if (w.ok && w.updated) {
      const d = new Date(w.updated * 1000);
      status = `${w.stale ? "CACHED" : "LIVE"} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
    }
    $("weather-status").textContent = status;
    $("weather-status").title = w.error || "";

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

  function applyAudio(audio) {
    if (!audio) return;
    lastAudio = audio;
    drawAudio(audio);
    const level = num(audio.level) || 0;
    const db = level <= 0.001 ? "-∞" : (20 * Math.log10(level)).toFixed(1);
    $("audio-level").textContent = `${db} dB`;
    $("audio-device").textContent = audio.enabled ? "SYSTEM OUTPUT · 48K" : "AUDIO DISABLED";
  }

  /* ---------- link / ticker ---------- */

  function setLink(mode) {
    lastLink = mode;
  }

  function updateTicker(frame) {
    const now = performance.now();
    if (now - lastTickerAt < 1000) return;
    lastTickerAt = now;
    const system = frame.system || {};
    const sources = system.sources || {};
    const weather = frame.weather || {};
    const net = system.network || {};
    const primary = (system.display && system.display.primary) || {};
    const bits = [
      sources.sensor_cpu ? "SENSOR BRIDGE OK"
        : sources.cpu_temp_source === "mahm" ? "SENSOR FALLBACK: AB"
        : sources.sensor ? "SENSOR GPU ONLY" : "SENSOR BRIDGE OFF",
      sources.fps_active ? "FPS PRIMARY LIVE" : sources.rtss ? "FPS PRIMARY IDLE" : `PANEL ${primary.hz || "--"}HZ`,
      net.online ? `NET ${fmt(net.ping_ms, 0)}ms` : "NET OFFLINE",
      primary.hz ? `PANEL ${primary.width}×${primary.height}@${primary.hz}Hz` : "PANEL --",
      frame.audio && frame.audio.ok ? "AUDIO LOOPBACK ON" : "AUDIO OFF",
      weather.ok ? (weather.stale ? "WEATHER CACHED" : "WEATHER LIVE") : "WEATHER OFFLINE",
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
      max: Math.max(60, Math.max(0, ...hist.fps) * 1.15),
      emptyText: "STANDBY / NO 3D APP",
    });
  }

  function connect() {
    if (window.__hudSource) {
      try { window.__hudSource.close(); } catch (e) { /* ignore */ }
    }
    const source = new EventSource("/stream");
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
      updateTicker(frame);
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

  /* ---------- boot ---------- */

  function initExit() {
    const button = $("hud-exit");
    if (!button) return;
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await fetch("/api/quit", { method: "POST", cache: "no-store" });
      } catch (_) {
        // The window can still close if the local server dropped first.
      }
      setTimeout(() => window.close(), 180);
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
    tickClock();
    setInterval(tickClock, 250);
    setInterval(watchdog, 1000);
    initInput();
    connect();

    window.addEventListener("resize", () => {
      drawHistory($("cpu-chart"), hist.cpu, {});
      drawHistory($("gpu-chart"), hist.gpu, {});
      drawHistory($("fps-chart"), hist.fps, {
        dark: true, max: Math.max(60, Math.max(0, ...hist.fps) * 1.15),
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
