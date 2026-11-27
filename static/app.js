/* Project Argus frontend helpers */

function getApiHeaders(extra = {}) {
  const headers = { ...extra };
  const key = localStorage.getItem("argus_api_key");
  if (key) {
    headers["X-API-Key"] = key;
  }
  return headers;
}

function promptApiKey() {
  const current = localStorage.getItem("argus_api_key") || "";
  const val = window.prompt("Enter ARGUS_API_KEY (leave blank to clear):", current);
  if (val === null) return;
  if (val.trim()) {
    localStorage.setItem("argus_api_key", val.trim());
    showToast("API key saved in browser storage.");
  } else {
    localStorage.removeItem("argus_api_key");
    showToast("API key cleared.");
  }
}

function showToast(message, isError = false) {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = "toast" + (isError ? " toast-error" : "");
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

function openAddModal() {
  document.getElementById("add-modal")?.classList.remove("hidden");
}

function closeAddModal() {
  document.getElementById("add-modal")?.classList.add("hidden");
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    ...options,
    headers: getApiHeaders(options.headers || {}),
  });
  if (res.status === 401) {
    showToast("Unauthorized: set your API key using the 'API Key' button.", true);
    throw new Error("Unauthorized");
  }
  return res;
}

async function submitAddTarget(event) {
  event.preventDefault();
  const form = event.target;
  const payload = {
    name: form.name.value.trim(),
    target_type: form.target_type.value,
    value: form.value.value.trim(),
    scan_interval_minutes: parseInt(form.scan_interval_minutes.value, 10) || 60,
    description: form.description.value.trim() || null,
  };

  try {
    const res = await apiFetch("/api/targets/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(err.detail || "Failed to add target", true);
      return;
    }
    showToast("Target added!");
    closeAddModal();
    window.location.reload();
  } catch (e) {
    console.error(e);
  }
}

async function triggerScan(targetId) {
  try {
    const res = await apiFetch(`/api/targets/${targetId}/scan`, { method: "POST" });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(err.detail || "Failed to start scan", true);
      return;
    }
    showToast("Scan queued — refreshing shortly...");
    setTimeout(() => window.location.reload(), 2500);
  } catch (e) {
    console.error(e);
  }
}

async function deleteTarget(targetId, name) {
  if (!window.confirm(`Delete target '${name}' and all its scan history?`)) return;
  try {
    const res = await apiFetch(`/api/targets/${targetId}`, { method: "DELETE" });
    if (!res.ok) {
      showToast("Failed to delete target", true);
      return;
    }
    document.getElementById(`target-row-${targetId}`)?.remove();
    showToast("Target deleted.");
  } catch (e) {
    console.error(e);
  }
}

async function ackAlert(alertId) {
  try {
    const res = await apiFetch(`/api/alerts/${alertId}/acknowledge`, { method: "POST" });
    if (!res.ok) {
      showToast("Failed to acknowledge alert", true);
      return;
    }
    showToast("Alert acknowledged.");
    window.location.reload();
  } catch (e) {
    console.error(e);
  }
}

async function deleteAlert(alertId) {
  try {
    const res = await apiFetch(`/api/alerts/${alertId}`, { method: "DELETE" });
    if (!res.ok) {
      showToast("Failed to delete alert", true);
      return;
    }
    document.getElementById(`alert-row-${alertId}`)?.remove();
    showToast("Alert deleted.");
  } catch (e) {
    console.error(e);
  }
}
