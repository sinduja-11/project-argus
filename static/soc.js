/**
 * Project Argus — SOC Operations Client
 * Vanilla JS: SSE feed, dynamic Canvas charts, Triage Drawer, Toast, Keyboard shortcuts
 */

let activeAlerts = [];
let currentDrawerAlertId = null;
let currentQueueIndex = -1;

// ── API Helpers ──────────────────────────────────────────────────────────────
function getHeaders(extra = {}) {
  const h = { ...extra };
  const key = localStorage.getItem("argus_api_key");
  if (key) h["X-API-Key"] = key;
  return h;
}

async function api(url, opts = {}) {
  opts.headers = getHeaders(opts.headers || {});
  const res = await fetch(url, opts);
  if (res.status === 401) {
    showToast("Unauthorized. Configure API key.", "error");
    throw new Error("401");
  }
  return res;
}

function promptApiKey() {
  const cur = localStorage.getItem("argus_api_key") || "";
  const val = prompt("Enter ARGUS_API_KEY (or leave blank to clear):", cur);
  if (val !== null) {
    if (val.trim()) {
      localStorage.setItem("argus_api_key", val.trim());
      showToast("API Key saved", "success");
    } else {
      localStorage.removeItem("argus_api_key");
      showToast("API Key cleared", "info");
    }
  }
}

function showToast(msg, type = "info") {
  const c = document.getElementById("toast-container");
  if (!c) return;
  const t = document.createElement("div");
  t.className = `toast toast-${type}`;
  t.textContent = msg;
  c.appendChild(t);
  setTimeout(() => {
    t.classList.add("out");
    setTimeout(() => t.remove(), 250);
  }, 3500);
}

// ── Clock & Keyboard Shortcuts ───────────────────────────────────────────────
function updateClock() {
  const el = document.getElementById("clock");
  if (!el) return;
  const now = new Date();
  el.textContent = now.toTimeString().split(" ")[0] + " UTC";
}
setInterval(updateClock, 1000);
updateClock();

document.addEventListener("keydown", (e) => {
  // Ignore inside inputs/textareas
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
    if (e.key === "Escape") document.activeElement.blur();
    return;
  }
  if (e.key === "/") {
    e.preventDefault();
    const s = document.getElementById("global-search");
    if (s) s.focus();
  } else if (e.key === "Escape") {
    closeDrawer();
    closeAddModal();
  } else if (e.key === "j" || e.key === "k") {
    // Navigate queue rows
    const rows = document.querySelectorAll("#queue-tbody tr[data-id]");
    if (!rows.length) return;
    if (e.key === "j") currentQueueIndex = Math.min(currentQueueIndex + 1, rows.length - 1);
    if (e.key === "k") currentQueueIndex = Math.max(currentQueueIndex - 1, 0);
    rows.forEach((r, idx) => {
      r.classList.toggle("selected", idx === currentQueueIndex);
      if (idx === currentQueueIndex) {
        r.scrollIntoView({ block: "nearest" });
        const id = parseInt(r.getAttribute("data-id"), 10);
        openAlertDrawer(id);
      }
    });
  }
});

function handleSearch(e) {
  if (e.key === "Enter") {
    const q = e.target.value.trim();
    if (q) window.location.href = `/queue?search=${encodeURIComponent(q)}`;
  }
}

// ── Target Operations ────────────────────────────────────────────────────────
function openAddModal() {
  const m = document.getElementById("add-modal");
  if (m) m.classList.add("open");
}
function closeAddModal() {
  const m = document.getElementById("add-modal");
  if (m) m.classList.remove("open");
}

function handleRefresh(btn) {
  if (btn) btn.classList.add("spinning");
  showToast("Refreshing SOC telemetry...", "info");
  setTimeout(() => {
    window.location.reload();
  }, 350);
}

async function submitAddTarget(e) {
  e.preventDefault();
  const f = e.target;
  const payload = {
    name: f.name.value.trim(),
    target_type: f.target_type.value,
    value: f.value.value.trim(),
    scan_interval_minutes: parseInt(f.scan_interval_minutes.value, 10) || 60,
    description: f.description.value.trim() || null,
  };
  try {
    const res = await api("/api/targets/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(err.detail || "Error adding target", "error");
      return;
    }
    showToast("Target registered successfully", "success");
    closeAddModal();
    setTimeout(() => window.location.reload(), 600);
  } catch (err) {
    console.error(err);
  }
}

async function triggerScan(targetId) {
  try {
    const res = await api(`/api/targets/${targetId}/scan`, { method: "POST" });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(err.detail || "Scan request failed", "error");
      return;
    }
    showToast("Target scan dispatched to worker pool", "info");
    setTimeout(() => window.location.reload(), 2500);
  } catch (err) {
    console.error(err);
  }
}

async function deleteTarget(id, name) {
  if (!confirm(`Delete target ${name} (#${id}) and remove all audit history?`)) return;
  try {
    const res = await api(`/api/targets/${id}`, { method: "DELETE" });
    if (!res.ok) {
      showToast("Could not delete target", "error");
      return;
    }
    showToast("Target deleted", "info");
    document.getElementById(`target-row-${id}`)?.remove();
  } catch (err) {
    console.error(err);
  }
}

// ── Demo Mode ────────────────────────────────────────────────────────────────
async function toggleDemoMode() {
  const btn = document.getElementById("demo-toggle-btn");
  const isEnabling = btn?.textContent === "Enable";
  const endpoint = isEnabling ? "/api/alerts/demo/enable" : "/api/alerts/demo/disable";

  try {
    const res = await api(endpoint, { method: "POST" });
    const data = await res.json();
    showToast(data.message, isEnabling ? "info" : "success");
    updateDemoUI(isEnabling);
    setTimeout(() => window.location.reload(), 800);
  } catch (err) {
    console.error(err);
  }
}

function updateDemoUI(active) {
  const indicator = document.getElementById("demo-indicator");
  const banner = document.getElementById("top-sim-banner");
  const btn = document.getElementById("demo-toggle-btn");
  if (indicator) indicator.classList.toggle("active", active);
  if (banner) banner.classList.toggle("hidden", !active);
  if (btn) btn.textContent = active ? "Disable" : "Enable";
}

// ── KPI Animation ────────────────────────────────────────────────────────────
function initKpis() {
  const kpis = document.querySelectorAll(".kpi-value[data-target]");
  kpis.forEach((el) => {
    const target = parseFloat(el.getAttribute("data-target")) || 0;
    const isFloat = target % 1 !== 0;
    let current = 0;
    const step = target / 30;
    const interval = setInterval(() => {
      current += step;
      if (current >= target) {
        current = target;
        clearInterval(interval);
      }
      el.textContent = isFloat ? current.toFixed(1) : Math.floor(current);
    }, 20);
  });
}

// ── Overview Charts (Canvas) ─────────────────────────────────────────────────
async function initOverviewCharts() {
  // Check stats for demo mode
  try {
    const sRes = await api("/api/alerts/stats");
    if (sRes.ok) {
      const stats = await sRes.json();
      updateDemoUI(stats.simulated_mode);
      renderDonutChart(stats);
    }
  } catch (e) {
    console.warn("Could not load stats for donut", e);
  }

  // Alerts history trend
  try {
    const hRes = await api("/api/alerts/history?days=7");
    if (hRes.ok) {
      const history = await hRes.json();
      renderTrendChart(history);
    }
  } catch (e) {
    console.warn("Could not load trend history", e);
  }

  // SSE Stream
  initLiveFeed();
}

function renderDonutChart(stats) {
  const canvas = document.getElementById("donutChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const size = 130;
  canvas.width = size * dpr;
  canvas.height = size * dpr;
  ctx.scale(dpr, dpr);

  const data = [
    { label: "Critical", count: stats.critical_alerts, color: "#ef4444" },
    { label: "High", count: stats.high_alerts, color: "#f97316" },
    { label: "Medium", count: stats.medium_alerts, color: "#eab308" },
    { label: "Low", count: stats.low_alerts, color: "#3b82f6" },
  ];

  const total = data.reduce((sum, d) => sum + d.count, 0);
  const legend = document.getElementById("donut-legend");
  if (legend) {
    legend.innerHTML = data
      .map(
        (d) => `
      <div class="legend-item">
        <div class="legend-dot" style="background: ${d.color};"></div>
        <span>${d.label}: <strong>${d.count}</strong></span>
      </div>`
      )
      .join("");
  }

  const cx = size / 2, cy = size / 2, r = 50, innerR = 34;
  let startAngle = -Math.PI / 2;

  if (total === 0) {
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.arc(cx, cy, innerR, Math.PI * 2, 0, true);
    ctx.fillStyle = "#1e2d44";
    ctx.fill();
    return;
  }

  data.forEach((d) => {
    if (d.count === 0) return;
    const sliceAngle = (d.count / total) * Math.PI * 2;
    ctx.beginPath();
    ctx.arc(cx, cy, r, startAngle, startAngle + sliceAngle);
    ctx.arc(cx, cy, innerR, startAngle + sliceAngle, startAngle, true);
    ctx.fillStyle = d.color;
    ctx.fill();
    startAngle += sliceAngle;
  });
}

function renderTrendChart(history) {
  const canvas = document.getElementById("trendChart");
  if (!canvas) return;
  const parent = canvas.parentElement;
  canvas.width = parent.clientWidth * (window.devicePixelRatio || 1);
  canvas.height = parent.clientHeight * (window.devicePixelRatio || 1);
  const ctx = canvas.getContext("2d");
  ctx.scale(window.devicePixelRatio || 1, window.devicePixelRatio || 1);

  const w = parent.clientWidth;
  const h = parent.clientHeight;
  const padding = { top: 20, right: 20, bottom: 30, left: 30 };

  const dates = history.map((h) => h.date.slice(5)); // MM-DD
  const totals = history.map((h) => h.critical + h.high + h.medium + h.low);
  const maxVal = Math.max(...totals, 5);

  const chartW = w - padding.left - padding.right;
  const chartH = h - padding.top - padding.bottom;

  ctx.clearRect(0, 0, w, h);

  // Grid lines
  ctx.strokeStyle = "#1e2d44";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let i = 0; i <= 4; i++) {
    const y = padding.top + (chartH / 4) * i;
    ctx.moveTo(padding.left, y);
    ctx.lineTo(w - padding.right, y);
  }
  ctx.stroke();

  // Points
  const stepX = chartW / (dates.length - 1 || 1);
  const points = totals.map((val, idx) => ({
    x: padding.left + idx * stepX,
    y: padding.top + chartH - (val / maxVal) * chartH,
  }));

  // Gradient Area
  const grad = ctx.createLinearGradient(0, padding.top, 0, h - padding.bottom);
  grad.addColorStop(0, "rgba(0, 212, 255, 0.35)");
  grad.addColorStop(1, "rgba(0, 212, 255, 0.0)");

  ctx.beginPath();
  ctx.moveTo(points[0].x, h - padding.bottom);
  points.forEach((p) => ctx.lineTo(p.x, p.y));
  ctx.lineTo(points[points.length - 1].x, h - padding.bottom);
  ctx.fillStyle = grad;
  ctx.fill();

  // Line
  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  points.forEach((p) => ctx.lineTo(p.x, p.y));
  ctx.strokeStyle = "#00d4ff";
  ctx.lineWidth = 2.5;
  ctx.stroke();

  // Labels
  ctx.fillStyle = "#64748b";
  ctx.font = "10px sans-serif";
  dates.forEach((d, i) => {
    ctx.fillText(d, points[i].x - 12, h - 8);
  });
}

function initLiveFeed() {
  const feed = document.getElementById("live-feed");
  const status = document.getElementById("feed-status");
  if (!feed) return;

  const es = new EventSource("/api/alerts/stream/live");
  es.onopen = () => {
    if (status) status.textContent = "SSE Connected";
  };
  es.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      if (data.type === "alert") {
        const item = document.createElement("div");
        item.className = `feed-item glow-${data.severity}`;
        item.onclick = () => openAlertDrawer(data.id);
        item.innerHTML = `
          <div class="feed-sev-dot" style="background: var(--${data.severity});"></div>
          <div class="feed-msg">
            <div>${data.message}</div>
            <div class="feed-meta">STATUS: ${data.triage_status.toUpperCase()} &middot; ID #${data.id}</div>
          </div>
          <div class="feed-time">Just now</div>
        `;
        feed.prepend(item);
        if (feed.children.length > 25) feed.lastElementChild.remove();
        showToast(`New ${data.severity.toUpperCase()} Alert: ${data.alert_type}`, "error");
      } else if (data.type === "heartbeat") {
        const badge = document.getElementById("nav-alert-badge");
        if (badge) {
          badge.style.display = data.open_alerts > 0 ? "flex" : "none";
          badge.textContent = data.open_alerts;
        }
      }
    } catch (err) {
      console.error("SSE parse error", err);
    }
  };
  es.onerror = () => {
    if (status) status.textContent = "SSE Reconnecting...";
  };
}

// ── Queue Management ─────────────────────────────────────────────────────────
async function loadQueue() {
  const tbody = document.getElementById("queue-tbody");
  if (!tbody) return;

  const params = new URLSearchParams(window.location.search);
  const search = document.getElementById("queue-search")?.value || params.get("search") || "";
  const severity = document.getElementById("filter-severity")?.value || "";
  const status = document.getElementById("filter-status")?.value || "";
  const sort = document.getElementById("filter-sort")?.value || "created_at_desc";

  const url = `/api/alerts/?limit=150&sort=${sort}${severity ? "&severity=" + severity : ""}${status ? "&triage_status=" + status : ""}${search ? "&search=" + encodeURIComponent(search) : ""}`;

  try {
    const res = await api(url);
    if (!res.ok) return;
    activeAlerts = await res.json();
    renderQueue(activeAlerts);
  } catch (err) {
    console.error("Error loading queue", err);
  }
}

function renderQueue(alerts) {
  const tbody = document.getElementById("queue-tbody");
  const count = document.getElementById("queue-count");
  if (!tbody) return;
  if (count) count.textContent = `${alerts.length} alerts`;

  if (!alerts.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="empty-state">No matching alerts in queue.</td></tr>`;
    return;
  }

  tbody.innerHTML = alerts
    .map((a, idx) => {
      const sla = calculateSla(a);
      const age = formatAge(a.created_at);
      return `
      <tr data-id="${a.id}" onclick="openAlertDrawer(${a.id}, ${idx})">
        <td class="mono">#${a.id}</td>
        <td><span class="sev-badge sev-${a.severity}">${a.severity}</span></td>
        <td>
          <div style="font-weight: 500;">${a.message}</div>
          <div class="text-xs text-muted mono">TYPE: ${a.alert_type}${a.is_simulated ? " &middot; SIMULATED" : ""}</div>
        </td>
        <td><code class="mono">${a.target_id ? "Target #" + a.target_id : "Perimeter"}</code></td>
        <td><span class="status-pill status-${a.triage_status}">${a.triage_status}</span></td>
        <td><span class="sla-timer ${sla.statusClass}">${sla.text}</span></td>
        <td class="text-xs text-muted mono">${age}</td>
        <td style="text-align: right;">
          <button class="btn btn-sm btn-ghost" onclick="event.stopPropagation(); openAlertDrawer(${a.id}, ${idx})">Triage</button>
        </td>
      </tr>
    `;
    })
    .join("");
}

function filterQueue() {
  loadQueue();
}

function calculateSla(alert) {
  if (["resolved", "false_positive"].includes(alert.triage_status)) {
    return { text: "RESOLVED", statusClass: "" };
  }
  const slaMins = alert.sla_minutes || (alert.severity === "critical" ? 15 : alert.severity === "high" ? 60 : 240);
  const created = new Date(alert.created_at).getTime();
  const deadline = created + slaMins * 60 * 1000;
  const now = Date.now();
  const diffMins = Math.round((deadline - now) / 60000);

  if (diffMins < 0) {
    return { text: `BREACHED (${Math.abs(diffMins)}m ago)`, statusClass: "breach" };
  } else if (diffMins <= 10) {
    return { text: `${diffMins}m remaining`, statusClass: "warn" };
  }
  return { text: `${diffMins}m remaining`, statusClass: "" };
}

function formatAge(dateStr) {
  const diffMs = Date.now() - new Date(dateStr).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

// ── Alert Drawer ─────────────────────────────────────────────────────────────
async function openAlertDrawer(alertId, queueIdx = -1) {
  currentDrawerAlertId = alertId;
  currentQueueIndex = queueIdx;

  const overlay = document.getElementById("drawer-overlay");
  const drawer = document.getElementById("alert-drawer");
  overlay?.classList.add("open");
  drawer?.classList.add("open");

  try {
    const res = await api(`/api/alerts/${alertId}`);
    if (!res.ok) return;
    const a = await res.json();
    populateDrawer(a);
  } catch (err) {
    console.error("Error opening alert drawer", err);
  }
}

function closeDrawer() {
  currentDrawerAlertId = null;
  document.getElementById("drawer-overlay")?.classList.remove("open");
  document.getElementById("alert-drawer")?.classList.remove("open");
}

function populateDrawer(a) {
  document.getElementById("drawer-title").textContent = `Alert #${a.id} — ${a.alert_type}`;
  const badge = document.getElementById("drawer-sev-badge");
  if (badge) {
    badge.className = `sev-badge sev-${a.severity}`;
    badge.textContent = a.severity.toUpperCase();
  }
  document.getElementById("drawer-message").textContent = a.message;
  document.getElementById("drawer-target").textContent = a.target_id ? `Target #${a.target_id}` : "Perimeter Host";
  document.getElementById("drawer-age").textContent = formatAge(a.created_at);

  const sla = calculateSla(a);
  const slaEl = document.getElementById("drawer-sla");
  if (slaEl) {
    slaEl.className = `sla-timer ${sla.statusClass}`;
    slaEl.textContent = sla.text;
  }

  // Form values
  const statusEl = document.getElementById("drawer-status");
  if (statusEl) statusEl.value = a.triage_status;
  const assigneeEl = document.getElementById("drawer-assignee");
  if (assigneeEl) assigneeEl.value = a.assigned_to || "";
  const notesEl = document.getElementById("drawer-notes");
  if (notesEl) notesEl.value = a.notes || "";

  // Evidence
  const evEl = document.getElementById("drawer-evidence");
  if (evEl) {
    evEl.textContent = JSON.stringify(
      {
        alert_type: a.alert_type,
        severity: a.severity,
        is_simulated: a.is_simulated,
        scan_result_id: a.scan_result_id,
        created_at: a.created_at,
      },
      null,
      2
    );
  }

  // Audit timeline
  const tl = document.getElementById("drawer-timeline");
  if (tl) {
    tl.innerHTML = `
      <div class="timeline-item">
        <div class="timeline-ts">${new Date(a.created_at).toUTCString()}</div>
        <div class="timeline-text">Alert triggered by Argus detection engine (${a.severity.toUpperCase()}).</div>
      </div>
      ${
        a.assigned_to
          ? `
      <div class="timeline-item">
        <div class="timeline-ts">Triage</div>
        <div class="timeline-text">Assigned to <strong>${a.assigned_to}</strong>.</div>
      </div>`
          : ""
      }
      ${
        a.notes
          ? `
      <div class="timeline-item">
        <div class="timeline-ts">Analyst Notes</div>
        <div class="timeline-text">${a.notes}</div>
      </div>`
          : ""
      }
    `;
  }
}

async function updateDrawerTriage() {
  if (!currentDrawerAlertId) return;
  const status = document.getElementById("drawer-status").value;
  const assigned_to = document.getElementById("drawer-assignee").value.trim();
  const notes = document.getElementById("drawer-notes").value;

  try {
    const res = await api(`/api/alerts/${currentDrawerAlertId}/triage`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ triage_status: status, assigned_to, notes }),
    });
    if (!res.ok) {
      showToast("Error updating triage status", "error");
      return;
    }
    showToast("Triage updated", "success");
    loadQueue();
  } catch (err) {
    console.error(err);
  }
}

async function saveAndAckDrawer() {
  if (!currentDrawerAlertId) return;
  try {
    await api(`/api/alerts/${currentDrawerAlertId}/acknowledge`, { method: "POST" });
    showToast("Alert acknowledged", "info");
    closeDrawer();
    loadQueue();
  } catch (err) {
    console.error(err);
  }
}
