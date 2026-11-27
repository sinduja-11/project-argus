# Project Argus — Security Operations Center (SOC)

Argus is an enterprise-grade Security Operations Center (SOC) perimeter monitoring and threat intelligence platform. Built on FastAPI, SQLAlchemy, SQLite, and vanilla HTML5 Canvas, Argus continuously watches scoped assets, tracks telemetry across HTTP uptime, SSL/TLS certificates, DNS resolution, and TCP port exposure, provides real-time SLA-bound alert triage workflows, and displays real-time threat telemetry over an interactive 3D rotating canvas globe.

> **Authorized Use Only Disclaimer:**  
> Only add and scan targets that you own or have explicit authorization to monitor. By default, Argus blocks loopback, link-local, and private RFC1918 IP addresses (with `ALLOW_PRIVATE_TARGETS=true` override) and binds exclusively to `127.0.0.1`.

> **Demo & Simulation Notice:**  
> The dashboard contains a built-in "Demo Mode" toggle that generates simulated attack trajectories, telemetry events, and AI attribution metrics clearly flagged as simulated for demonstration and training purposes.

---

## Key SOC Capabilities

1. **3D Dotted Canvas Globe:**
   - Real-time rotating spherical projection drawn purely on HTML5 Canvas without external CDN or libraries.
   - Animated parabolic attack arcs connecting external threat origins to monitored assets.
   - Pulsing target nodes and responsive atmosphere halo glow. Respects `prefers-reduced-motion`.

2. **Operations Command Center & Analytics:**
   - **Threat Activity Timeline:** 24-hour visual trend sparkline.
   - **KPI Overview Tiles:** Live count-up animations for Security Score, Threats Blocked, Protected Assets, and Active Incidents.
   - **Alert Sequence Panel:** High-visibility aggregate detection counts with an integrated temporal event baseline.
   - **Global Threat Radar:** Semicircular vector gauge showing active perimeter threat probes.
   - **Attack Volume Trend & AI Confidence:** Heuristic rule-based attribution and anomaly confidence meters.
   - **Threat Intel Query Bar:** Quick-query threat intelligence interface.

3. **Alert Triage & Incident Queue:**
   - Sortable, filterable queue with real-time countdown SLA breach timers (15m Critical, 60m High, 240m Medium).
   - Slide-in Triage Drawer with investigation status lifecycle (`new` &rarr; `investigating` &rarr; `escalated` &rarr; `resolved` &rarr; `false_positive`), analyst assignment, remediation notes, raw scanner findings, and audit timelines.
   - Server-Sent Events (SSE) `/api/alerts/stream/live` for instantaneous zero-refresh alert delivery.

4. **Automated Perimeter Scanners:**
   - **HTTP/S Check:** Uptime, latency, status codes, redirect chains, server banners.
   - **SSL/TLS Inspector:** Expiry countdown, issuer identity, Subject Alternative Names (SANs), TLS handshake verification.
   - **DNS Resolver:** `A`, `AAAA`, `MX`, `NS`, `TXT`, `CNAME`, `SOA` checks and NXDOMAIN alerting.
   - **TCP Port Scanner:** Multi-threaded verification of common service ports with elevated alerting on dangerous services (`FTP 21`, `Telnet 23`, `SMB 445`, `RDP 3389`).

5. **Compliance & Export:**
   - Single-click comprehensive JSON (`/api/export/json`) and CSV (`/api/export/csv`) reports.

---

## Quickstart

### 1. Environment & Dependencies
```powershell
cd "d:\New folder\project-argus"
.\.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment
```powershell
copy .env.example .env
```

### 3. Launch the SOC Console
```powershell
python -m argus.main
```
Open your browser at **http://127.0.0.1:8000**

- **SOC Command Center:** `http://127.0.0.1:8000/`
- **Alert Triage Queue:** `http://127.0.0.1:8000/queue`
- **Target Inventory:** `http://127.0.0.1:8000/targets-view`
- **Compliance Reports:** `http://127.0.0.1:8000/reports`
- **Swagger OpenAPI:** `http://127.0.0.1:8000/docs`

---

## Keyboard Shortcuts

- `/` : Focus global threat search
- `j` / `k` : Navigate up and down through the alert queue
- `Esc` : Close triage drawer / modals

---

## Running Test Suite

```powershell
pytest -v
```

## License

MIT License — see [LICENSE](LICENSE).
