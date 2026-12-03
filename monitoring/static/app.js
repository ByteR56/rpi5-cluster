const $ = (id) => document.getElementById(id);
const canvas = $("chart");
const ctx = canvas.getContext("2d");

const COLORS = ["#4daafc", "#6a9955", "#d7ba7d", "#c586c0", "#4ec9b0", "#ce9178", "#9cdcfe", "#b5cea8"];
let colorFor = new Map();
let last = null;

function color(host) {
  if (!colorFor.has(host)) colorFor.set(host, COLORS[colorFor.size % COLORS.length]);
  return colorFor.get(host);
}

function fmt(v, digits = 1, suffix = "") {
  return v === null || v === undefined || Number.isNaN(v) ? "-" : `${Number(v).toFixed(digits)}${suffix}`;
}

function uptime(s) {
  if (s === null || s === undefined) return "-";
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  return d > 0 ? `${d}d ${h}h` : `${h}h ${String(m).padStart(2, "0")}m`;
}

function cpuBar(pct) {
  const v = pct === null || pct === undefined ? 0 : Math.max(0, Math.min(100, pct));
  const cls = v >= 90 ? "bar crit" : v >= 70 ? "bar hot" : "bar";
  return `<span class="${cls}"><i style="width:${v}%"></i></span>`;
}

function tempCell(t) {
  if (t === null || t === undefined) return `<td class="num">-</td>`;
  const cls = t >= 80 ? "temp-crit" : t >= 70 ? "temp-hot" : "";
  return `<td class="num ${cls}">${t.toFixed(1)}C</td>`;
}

function renderTable(nodes) {
  if (!nodes.length) {
    $("rows").innerHTML = `<tr><td colspan="12" class="empty">waiting for data...</td></tr>`;
    return;
  }
  $("rows").innerHTML = nodes.map((n) => {
    const mem = n.mem || {};
    const net = n.net || {};
    const load = (n.loadavg || [])[0];
    return `<tr>
      <td>${n.host || "-"}</td>
      <td>${n.role || "worker"}</td>
      <td>${n.ip || "-"}</td>
      <td>${cpuBar(n.cpu_pct)}</td>
      <td class="num">${fmt(n.cpu_pct, 1, "%")}</td>
      <td class="num">${fmt(mem.used_pct, 1, "%")}</td>
      ${tempCell(n.temp_c)}
      <td class="num">${fmt(load, 2)}</td>
      <td class="num">${fmt(net.rx_mbps, 2)}</td>
      <td class="num">${fmt(net.tx_mbps, 2)}</td>
      <td>${uptime(n.uptime_s)}</td>
      <td class="${n.online ? "state-ok" : "state-bad"}">${n.online ? "online" : "offline"}</td>
    </tr>`;
  }).join("");
}

function renderSummary(nodes) {
  const online = nodes.filter((n) => n.online);
  const cpus = online.map((n) => n.cpu_pct).filter((v) => typeof v === "number");
  const temps = online.map((n) => n.temp_c).filter((v) => typeof v === "number");
  const mems = online.map((n) => (n.mem || {}).used_pct).filter((v) => typeof v === "number");
  const avg = (a) => a.length ? a.reduce((x, y) => x + y, 0) / a.length : null;
  const totalMem = online.reduce((s, n) => s + ((n.mem || {}).used_mb || 0), 0);

  $("sum-nodes").textContent = `${online.length}/${nodes.length}`;
  $("sum-cores").textContent = online.length ? online.length * 4 : "-";
  $("sum-cpu").textContent = fmt(avg(cpus), 1, "%");
  $("sum-temp").textContent = fmt(temps.length ? Math.max(...temps) : null, 1, "C");
  $("sum-mem").textContent = online.length ? `${totalMem.toFixed(0)} MB / ${fmt(avg(mems), 1, "%")}` : "-";
  $("sum-status").textContent = nodes.length && online.length === nodes.length ? "healthy" : "degraded";
  $("sum-status").style.color = nodes.length && online.length === nodes.length ? "var(--ok)" : "var(--warn)";
}

function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const rect = canvas.getBoundingClientRect();
  canvas.width = Math.max(1, Math.round(rect.width * dpr));
  canvas.height = Math.max(1, Math.round(rect.height * dpr));
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}

new ResizeObserver(() => { resize(); if (last) renderChart(last); }).observe(canvas);

function renderChart(state) {
  last = state;
  const rect = canvas.getBoundingClientRect();
  const w = rect.width, h = rect.height;
  ctx.clearRect(0, 0, w, h);

  const pad = { l: 30, r: 8, t: 8, b: 16 };
  const gw = w - pad.l - pad.r;
  const gh = h - pad.t - pad.b;

  ctx.font = '10px Consolas, "Cascadia Mono", monospace';
  ctx.fillStyle = "#8a8a8a";
  ctx.strokeStyle = "#2f2f2f";
  ctx.lineWidth = 1;

  for (let p = 0; p <= 100; p += 25) {
    const y = pad.t + gh - (p / 100) * gh;
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(pad.l + gw, y);
    ctx.stroke();
    ctx.fillText(`${p}`, 6, y + 3);
  }

  const hosts = Object.keys(state.history || {});
  const maxLen = Math.max(1, ...hosts.map((h) => state.history[h].length));
  const xFor = (i) => pad.l + (maxLen <= 1 ? 0 : (i / (maxLen - 1)) * gw);

  const legend = $("legend");
  legend.innerHTML = hosts.map((h) => `<span><i style="background:${color(h)}"></i>${h}</span>`).join("");

  for (const h of hosts) {
    const data = state.history[h];
    if (!data.length) continue;
    ctx.strokeStyle = color(h);
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    let started = false;
    for (let i = 0; i < data.length; i++) {
      const v = data[i][1];
      if (typeof v !== "number") { started = false; continue; }
      const x = xFor(i);
      const y = pad.t + gh - (Math.max(0, Math.min(100, v)) / 100) * gh;
      if (!started) { ctx.moveTo(x, y); started = true; }
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
}

function setSource(source) {
  $("source").textContent = source === "simulator" ? "simulator" : source;
}

async function tick() {
  try {
    const res = await fetch("/api/state", { cache: "no-store" });
    const state = await res.json();
    setSource(state.source);
    renderTable(state.nodes || []);
    renderSummary(state.nodes || []);
    renderChart(state);
    $("polls").textContent = state.polls ?? "-";
    $("clock").textContent = new Date().toLocaleTimeString("ru-RU", { hour12: false });
    $("error").textContent = "";
  } catch (err) {
    $("error").textContent = "no connection to dashboard";
  }
}

resize();
tick();
setInterval(tick, 1000);
