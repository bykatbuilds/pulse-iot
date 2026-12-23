import { StandaloneEngine } from "./simulator_standalone.js";

const MAX_POINTS = 60;
const engine = new StandaloneEngine();

let useLiveApi = false;
let isPaused = false;
let currentFault = "normal";
let history = [];
let pollTimer = null;

const el = (id) => document.getElementById(id);
const canvas = el("telemetryChart");
const ctx = canvas.getContext("2d");

async function detectBackend() {
  try {
    const res = await fetch("/api/health", { cache: "no-store" });
    if (!res.ok) throw new Error("No API");
    const data = await res.json();
    useLiveApi = data.status === "ok";
    const badge = el("modeBadge");
    badge.className = "badge live";
    badge.innerHTML = `<span class="pulse-dot"></span> LIVE PYTHON API`;
    el("aiModelBadge").textContent = data.gemini_configured ? `GEMINI: ${data.model_name}` : "FALLBACK: PHYSICS RULES";
    await refreshIncidents();
  } catch {
    useLiveApi = false;
    const badge = el("modeBadge");
    badge.className = "badge demo";
    badge.innerHTML = `<span class="pulse-dot"></span> STATIC WEB DEMO`;
    el("aiModelBadge").textContent = "DEMO ENGINE (BROWSER)";
  }
}

async function fetchTick() {
  if (isPaused) return;
  let payload;
  if (useLiveApi) {
    try {
      const res = await fetch("/api/telemetry/tick");
      payload = await res.json();
    } catch {
      useLiveApi = false;
      payload = engine.tick();
    }
  } else {
    payload = engine.tick();
  }
  updateUI(payload);
}

function updateUI(payload) {
  const { reading, detection, incident_count } = payload;
  history.push({
    tick: reading.tick,
    temp: reading.temperature_c,
    vib: reading.vibration_rms_g,
    curr: reading.current_a,
    volt: reading.voltage_v,
    anomalous: detection.status !== "NORMAL",
  });
  if (history.length > MAX_POINTS) history.shift();

  // KPI Values
  el("valTemp").textContent = `${reading.temperature_c.toFixed(1)} °C`;
  el("valVib").textContent = `${reading.vibration_rms_g.toFixed(3)} g`;
  el("valCurr").textContent = `${reading.current_a.toFixed(2)} A`;
  el("valVolt").textContent = `${reading.voltage_v.toFixed(2)} V`;
  el("valHealth").textContent = `${detection.health_score}`;

  el("zTemp").textContent = `Z = ${detection.channel_scores.temperature_c.z_score}`;
  el("zVib").textContent = `Z = ${detection.channel_scores.vibration_rms_g.z_score}`;
  el("zCurr").textContent = `Z = ${detection.channel_scores.current_a.z_score}`;
  el("zVolt").textContent = `Z = ${detection.channel_scores.voltage_v.z_score}`;
  el("maxZText").textContent = `|Z| max = ${detection.max_z_score.toFixed(2)}`;

  // Status Banner
  const strip = el("statusStrip");
  strip.className = `status-strip ${detection.status}`;
  el("statusMessage").textContent = detection.summary_vi;
  el("statusPill").textContent = detection.status;
  el("statusPill").className = `badge ${detection.status === "NORMAL" ? "live" : detection.status.toLowerCase()}`;
  el("tickCounter").textContent = `TICK #${reading.tick}`;

  if (typeof incident_count === "number") {
    el("incidentCountBadge").textContent = `${incident_count} ${incident_count === 1 ? "incident" : "incidents"}`;
  }

  drawChart();
  if (!useLiveApi) {
    renderIncidents(engine.incidents);
  } else if (payload.incident_logged) {
    refreshIncidents();
  }
}

function drawChart() {
  const rect = canvas.parentElement.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.max(300, Math.floor(rect.width * dpr));
  canvas.height = Math.max(200, Math.floor(rect.height * dpr));
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const w = rect.width;
  const h = rect.height;
  const pad = { top: 20, right: 16, bottom: 26, left: 42 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  ctx.clearRect(0, 0, w, h);

  // Subtle horizontal grid
  ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
  ctx.lineWidth = 1;
  ctx.font = "11px Fira Code, monospace";
  ctx.fillStyle = "#94A3B8";
  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (plotH * i) / 4;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(pad.left + plotW, y);
    ctx.stroke();
    ctx.fillText(`${100 - i * 25}%`, 4, y + 4);
  }

  if (history.length < 2) return;

  // Highlight anomaly vertical bands
  const stepX = plotW / (MAX_POINTS - 1);
  history.forEach((pt, i) => {
    if (pt.anomalous) {
      const x = pad.left + i * stepX;
      ctx.fillStyle = "rgba(239, 68, 68, 0.12)";
      ctx.fillRect(x - stepX * 0.45, pad.top, stepX * 0.9, plotH);
    }
  });

  // Normalized scales (0..100%) so 4 heterogeneous sensors share one clear HUD plot
  const seriesList = [
    { key: "temp", color: "#38BDF8", dash: [], norm: (v) => (v - 25) / 70 },
    { key: "vib", color: "#A78BFA", dash: [5, 3], norm: (v) => v / 1.8 },
    { key: "curr", color: "#22C55E", dash: [], norm: (v) => v / 6.0 },
    { key: "volt", color: "#FBBF24", dash: [2, 3], norm: (v) => (v - 14) / 14 },
  ];

  for (const s of seriesList) {
    ctx.beginPath();
    ctx.strokeStyle = s.color;
    ctx.lineWidth = 2;
    ctx.setLineDash(s.dash);
    history.forEach((pt, i) => {
      const x = pad.left + i * stepX;
      const ratio = Math.max(0.02, Math.min(0.98, s.norm(pt[s.key])));
      const y = pad.top + plotH * (1 - ratio);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.setLineDash([]);

    // Anomaly point marker (shape + color for a11y)
    history.forEach((pt, i) => {
      if (pt.anomalous && s.key === "temp") {
        const x = pad.left + i * stepX;
        const ratio = Math.max(0.02, Math.min(0.98, s.norm(pt[s.key])));
        const y = pad.top + plotH * (1 - ratio);
        ctx.fillStyle = "#EF4444";
        ctx.beginPath();
        ctx.arc(x, y, 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
    });
  }
}

async function setFaultMode(mode, resetBaseline = false) {
  currentFault = mode;
  document.querySelectorAll(".btn-fault").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.fault === mode);
  });

  if (useLiveApi) {
    await fetch("/api/simulator/fault", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fault_mode: mode, reset_baseline: resetBaseline }),
    });
    if (resetBaseline) {
      history = [];
      await refreshIncidents();
    }
  } else {
    engine.setFault(mode, resetBaseline);
    if (resetBaseline) {
      history = [];
      renderIncidents([]);
    }
  }
}

async function runDiagnose() {
  const btn = el("btnDiagnose");
  btn.disabled = true;
  btn.textContent = "Analyzing...";
  let rep;
  try {
    if (useLiveApi) {
      const res = await fetch("/api/diagnose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      rep = await res.json();
    } else {
      rep = engine.diagnose();
    }

    el("diagCause").textContent = rep.root_cause;
    el("diagExplanation").textContent = rep.physical_explanation;
    el("diagSource").textContent = rep.source_mode === "gemini_live" ? "GEMINI 4 LIVE" : "RULE FALLBACK";
    el("diagLatency").textContent = `${rep.latency_ms} ms`;
    el("diagConf").textContent = `${Math.round(rep.confidence * 100)}%`;
    el("diagCost").textContent = `$${rep.estimated_cost_usd.toFixed(6)}`;

    const ul = el("diagActions");
    ul.innerHTML = "";
    rep.recommended_actions.forEach((act) => {
      const li = document.createElement("li");
      li.textContent = act;
      ul.appendChild(li);
    });
  } finally {
    btn.disabled = false;
    btn.textContent = "Run AI Diagnosis";
  }
}

async function refreshIncidents() {
  if (!useLiveApi) return;
  const res = await fetch("/api/incidents?limit=15");
  const data = await res.json();
  el("incidentCountBadge").textContent = `${data.count} ${data.count === 1 ? "incident" : "incidents"}`;
  renderIncidents(data.incidents);
}

function renderIncidents(list) {
  const tbody = el("incidentsBody");
  if (!list || list.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-row">No incidents yet — trigger a fault scenario above to test detection.</td></tr>`;
    return;
  }
  tbody.innerHTML = list
    .map(
      (item) => `
      <tr>
        <td class="mono">#${item.tick}</td>
        <td><span class="badge ${item.severity.toLowerCase()}">${item.severity}</span></td>
        <td class="mono">${item.fault_mode}</td>
        <td class="mono">${item.max_z_score}</td>
        <td class="mono">${item.temperature_c}°C / ${item.vibration_rms_g}g / ${item.current_a}A / ${item.voltage_v}V</td>
        <td>${item.summary_vi}</td>
      </tr>`
    )
    .join("");
}

function bindEvents() {
  document.querySelectorAll(".btn-fault").forEach((btn) => {
    btn.addEventListener("click", () => setFaultMode(btn.dataset.fault, false));
  });

  el("btnPause").addEventListener("click", () => {
    isPaused = !isPaused;
    el("btnPause").textContent = isPaused ? "Resume" : "Pause";
  });

  el("btnReset").addEventListener("click", () => setFaultMode("normal", true));
  el("btnDiagnose").addEventListener("click", runDiagnose);
  el("btnClearIncidents").addEventListener("click", async () => {
    if (useLiveApi) {
      await fetch("/api/incidents/clear", { method: "POST" });
      await refreshIncidents();
    } else {
      engine.incidents = [];
      renderIncidents([]);
      el("incidentCountBadge").textContent = "0 incidents";
    }
  });

  window.addEventListener("resize", drawChart);
}

async function init() {
  bindEvents();
  await detectBackend();
  // Seed initial smooth warmup points immediately
  for (let i = 0; i < 6; i++) {
    await fetchTick();
  }
  pollTimer = setInterval(fetchTick, 850);
}

init();
