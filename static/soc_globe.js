/**
 * Project Argus — 3D Dotted Rotating Canvas Globe with Attack Arcs & SOC Visualizations
 * Pure Vanilla Canvas & Math — Zero CDN / External dependencies
 */

class DottedGlobe {
  constructor(canvasId) {
    this.canvas = document.getElementById(canvasId);
    if (!this.canvas) return;
    this.ctx = this.canvas.getContext("2d");
    this.dots = [];
    this.arcs = [];
    this.angleY = 0;
    this.radius = 135;
    this.reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    this.initDots();
    this.initArcs();
    this.resize();
    window.addEventListener("resize", () => this.resize());
    this.animate();
  }

  resize() {
    if (!this.canvas) return;
    const rect = this.canvas.parentElement.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    this.width = rect.width;
    this.height = rect.height;
    this.canvas.width = this.width * dpr;
    this.canvas.height = this.height * dpr;
    this.ctx.scale(dpr, dpr);
    this.cx = this.width / 2;
    this.cy = this.height / 2;
  }

  initDots() {
    // Generate pseudo-continental dots on sphere surface (Fibonacci sphere lattice)
    const samples = 480;
    const phi = Math.PI * (Math.sqrt(5) - 1); // golden ratio
    for (let i = 0; i < samples; i++) {
      const y = 1 - (i / (samples - 1)) * 2; // -1 to 1
      const radiusAtY = Math.sqrt(1 - y * y);
      const theta = phi * i;
      const x = Math.cos(theta) * radiusAtY;
      const z = Math.sin(theta) * radiusAtY;

      // Filter to simulate land clusters (rough continent noise)
      const noise = Math.sin(x * 3.5) * Math.cos(y * 3.5) + Math.sin(z * 2);
      if (noise > -0.35) {
        this.dots.push({ x, y, z, baseZ: z });
      }
    }
  }

  initArcs() {
    // Generate simulated attack trajectories from source to target nodes
    this.arcs = [
      { from: { lat: 0.7, lon: 0.2 }, to: { lat: -0.2, lon: 2.1 }, progress: 0.1, speed: 0.008, color: "#ff3366" },
      { from: { lat: -0.4, lon: 1.5 }, to: { lat: 0.5, lon: -0.8 }, progress: 0.5, speed: 0.012, color: "#2de2e6" },
      { from: { lat: 0.2, lon: -2.2 }, to: { lat: 0.6, lon: 0.4 }, progress: 0.7, speed: 0.009, color: "#ff7700" },
      { from: { lat: -0.6, lon: -1.0 }, to: { lat: 0.3, lon: 1.9 }, progress: 0.3, speed: 0.011, color: "#2de2e6" },
    ];
  }

  animate() {
    if (!this.canvas) return;
    if (!this.reducedMotion) {
      this.angleY += 0.004; // slow continuous auto-rotation
    }
    this.draw();
    requestAnimationFrame(() => this.animate());
  }

  draw() {
    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.width, this.height);

    const cosY = Math.cos(this.angleY);
    const sinY = Math.sin(this.angleY);

    // 1. Atmosphere halo glow
    const haloGrad = ctx.createRadialGradient(this.cx, this.cy, this.radius * 0.8, this.cx, this.cy, this.radius * 1.25);
    haloGrad.addColorStop(0, "rgba(45, 226, 230, 0.08)");
    haloGrad.addColorStop(0.7, "rgba(45, 226, 230, 0.03)");
    haloGrad.addColorStop(1, "transparent");
    ctx.fillStyle = haloGrad;
    ctx.beginPath();
    ctx.arc(this.cx, this.cy, this.radius * 1.25, 0, Math.PI * 2);
    ctx.fill();

    // 2. Outer atmosphere ring
    ctx.strokeStyle = "rgba(45, 226, 230, 0.3)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(this.cx, this.cy, this.radius + 1, 0, Math.PI * 2);
    ctx.stroke();

    // 3. Transform and project sphere dots
    const projectedDots = [];
    for (let i = 0; i < this.dots.length; i++) {
      const d = this.dots[i];
      // Rotate around Y axis
      const rx = d.x * cosY - d.z * sinY;
      const rz = d.x * sinY + d.z * cosY;
      const ry = d.y;

      const px = this.cx + rx * this.radius;
      const py = this.cy + ry * this.radius;

      projectedDots.push({ px, py, rz, ry, rx });
    }

    // Sort by Z so background dots draw behind
    projectedDots.sort((a, b) => a.rz - b.rz);

    for (let i = 0; i < projectedDots.length; i++) {
      const p = projectedDots[i];
      const alpha = Math.max(0.12, (p.rz + 1) / 2); // front dots are brighter
      const size = p.rz > 0 ? 1.6 : 1.0;

      ctx.fillStyle = p.rz > 0 ? `rgba(45, 226, 230, ${alpha * 0.85})` : `rgba(30, 90, 110, ${alpha * 0.4})`;
      ctx.beginPath();
      ctx.arc(p.px, p.py, size, 0, Math.PI * 2);
      ctx.fill();
    }

    // 4. Draw Animated Trajectory Arcs
    this.arcs.forEach((arc) => {
      if (!this.reducedMotion) {
        arc.progress += arc.speed;
        if (arc.progress > 1) arc.progress = 0;
      }

      // Convert lat/lon with rotation to 3D
      const getCoord = (lat, lon) => {
        const theta = lon + this.angleY;
        const x = Math.cos(lat) * Math.sin(theta);
        const y = Math.sin(lat);
        const z = Math.cos(lat) * Math.cos(theta);
        return {
          px: this.cx + x * this.radius,
          py: this.cy + y * this.radius,
          z,
        };
      };

      const p1 = getCoord(arc.from.lat, arc.from.lon);
      const p2 = getCoord(arc.to.lat, arc.to.lon);

      // Only draw arc if primarily on front hemisphere
      if (p1.z > -0.2 || p2.z > -0.2) {
        // Curve control point lifted outwards
        const midX = (p1.px + p2.px) / 2;
        const midY = (p1.py + p2.py) / 2 - 35;

        ctx.strokeStyle = arc.color === "#ff3366" ? "rgba(255, 51, 102, 0.4)" : "rgba(45, 226, 230, 0.4)";
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.moveTo(p1.px, p1.py);
        ctx.quadraticCurveTo(midX, midY, p2.px, p2.py);
        ctx.stroke();

        // Pulsing projectile along the quadratic curve
        const t = arc.progress;
        const curX = (1 - t) * (1 - t) * p1.px + 2 * (1 - t) * t * midX + t * t * p2.px;
        const curY = (1 - t) * (1 - t) * p1.py + 2 * (1 - t) * t * midY + t * t * p2.py;

        ctx.fillStyle = arc.color;
        ctx.shadowColor = arc.color;
        ctx.shadowBlur = 8;
        ctx.beginPath();
        ctx.arc(curX, curY, 2.8, 0, Math.PI * 2);
        ctx.fill();
        ctx.shadowBlur = 0;

        // Node at destination
        ctx.fillStyle = arc.color;
        ctx.beginPath();
        ctx.arc(p2.px, p2.py, 2.5, 0, Math.PI * 2);
        ctx.fill();
      }
    });
  }
}

// ── Radar Semicircle Gauge ────────────────────────────────────────────────────
function drawRadarGauge(canvasId, value, maxVal = 100) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = (canvas.width = 160);
  const h = (canvas.height = 85);
  const cx = w / 2;
  const cy = h - 6;
  const r = 68;

  ctx.clearRect(0, 0, w, h);

  // Background arc
  ctx.beginPath();
  ctx.arc(cx, cy, r, Math.PI, 0);
  ctx.strokeStyle = "rgba(45, 226, 230, 0.12)";
  ctx.lineWidth = 8;
  ctx.lineCap = "round";
  ctx.stroke();

  // Active value arc
  const pct = Math.min(1, Math.max(0, value / maxVal));
  ctx.beginPath();
  ctx.arc(cx, cy, r, Math.PI, Math.PI + Math.PI * pct);
  ctx.strokeStyle = "#2de2e6";
  ctx.lineWidth = 8;
  ctx.lineCap = "round";
  ctx.stroke();
}

// ── Spark / Bar Mini Chart ────────────────────────────────────────────────────
function drawSparkTimeline(canvasId, bars = 18) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = (canvas.width = canvas.parentElement.clientWidth || 240);
  const h = (canvas.height = 42);

  ctx.clearRect(0, 0, w, h);
  const barW = Math.max(3, (w / bars) - 3);

  for (let i = 0; i < bars; i++) {
    const heightRatio = Math.sin(i * 0.45) * 0.4 + 0.5 + Math.random() * 0.15;
    const barH = Math.max(4, h * heightRatio);
    const x = i * (barW + 3);
    const y = h - barH;

    ctx.fillStyle = i > bars - 5 ? "#2de2e6" : "rgba(45, 226, 230, 0.35)";
    ctx.fillRect(x, y, barW, barH);
  }
}

// ── Alert Sequence Timeline Dots ─────────────────────────────────────────────
function drawSequenceTimeline(canvasId) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = (canvas.width = canvas.parentElement.clientWidth || 500);
  const h = (canvas.height = 48);

  ctx.clearRect(0, 0, w, h);

  // Center horizontal baseline
  const cy = h / 2;
  ctx.strokeStyle = "rgba(45, 226, 230, 0.2)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(10, cy);
  ctx.lineTo(w - 10, cy);
  ctx.stroke();

  // Time sequence node points
  const points = [
    { pos: 0.08, sev: "#00c8ff" },
    { pos: 0.22, sev: "#ffbb00" },
    { pos: 0.38, sev: "#ff7700" },
    { pos: 0.52, sev: "#ff3366" },
    { pos: 0.70, sev: "#2de2e6" },
    { pos: 0.88, sev: "#00ffaa" },
  ];

  points.forEach((p) => {
    const x = 10 + (w - 20) * p.pos;
    ctx.fillStyle = p.sev;
    ctx.beginPath();
    ctx.arc(x, cy, 4, 0, Math.PI * 2);
    ctx.fill();

    // Pulse outer halo
    ctx.strokeStyle = p.sev;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(x, cy, 7, 0, Math.PI * 2);
    ctx.stroke();
  });
}

// ── Ask Threat Intel Form Handler ─────────────────────────────────────────────
function handleIntelQuery(e) {
  e.preventDefault();
  const input = document.getElementById("intelQueryInput");
  const val = input ? input.value.trim() : "";
  if (!val) return;

  showToast(`Querying Threat Intelligence: "${val}"...`, "info");
  setTimeout(() => {
    showToast(`ARGUS Intel: Scanned database for [${val}] — 0 active CVEs on local perimeter.`, "info");
    if (input) input.value = "";
  }, 900);
}

window.DottedGlobe = DottedGlobe;
window.drawRadarGauge = drawRadarGauge;
window.drawSparkTimeline = drawSparkTimeline;
window.drawSequenceTimeline = drawSequenceTimeline;
window.handleIntelQuery = handleIntelQuery;
