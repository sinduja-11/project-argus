# Project Argus

Argus is a Python security-monitoring tool with a FastAPI backend and a web dashboard. It watches authorized targets (domains, IPs, and URLs), runs scheduled security checks, computes risk scores, flags state-change alerts, and exports scan reports.

> **Disclaimer — Authorized Use Only:**  
> Only add and scan targets that you own or have explicit written authorization to monitor. By default, Argus blocks loopback, link-local, and private IP addresses and binds only to `127.0.0.1`.

## Features

- **Target Management:** Add, update, list, and delete domains, IP addresses, and URLs (with configurable `MAX_TARGETS` limit and private-IP SSRF protection).
- **Automated Scanners (with per-scanner timeouts):**
  - **HTTP Check:** Uptime status, HTTP status code, response time, redirect chain, and server header.
  - **SSL Check:** TLS certificate validity, issuer, SANs, and days until expiry.
  - **DNS Lookup:** `A`, `AAAA`, `MX`, `NS`, `TXT`, `CNAME`, and `SOA` records via `dnspython`.
  - **Port Scan:** Checks 16 common TCP ports and flags dangerous exposed services (`FTP`, `Telnet`, `SMB`, `RDP`).
- **Background Scheduler:** Periodically re-scans active targets at their configured interval (`APScheduler`), bounded by `MAX_CONCURRENT_SCANS`.
- **Risk Scoring:** Computes a clamped `0–100` risk score (`Low`, `Medium`, `High`, `Critical`) from scan findings with mutually exclusive SSL expiry tiers.
- **Change-Detection Alerts:** Flags site downtime/recovery, invalid or expiring SSL certificates, newly opened/closed ports, and DNS record changes.
- **Web Dashboard:** Jinja2 + vanilla JS UI for managing targets, viewing per-target scan history, and acknowledging alerts.
- **Export:** Download full target/scan/alert data as JSON (`/api/export/json`) or CSV (`/api/export/csv`).
- **API Key Auth:** Optional `ARGUS_API_KEY` protection for all `/api/*` endpoints.

## Setup

### 1. Create a virtual environment and install dependencies

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and adjust as needed:

```bash
cp .env.example .env
```

### 3. Run the application

```bash
python -m argus.main
# or:
uvicorn argus.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser. Interactive API docs are available at `http://127.0.0.1:8000/docs`.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./argus.db` | SQLAlchemy database URL |
| `APP_HOST` | `127.0.0.1` | Host interface to bind |
| `APP_PORT` | `8000` | Port to listen on |
| `APP_DEBUG` | `false` | Enable Uvicorn auto-reload |
| `ARGUS_API_KEY` | `""` | API key for `/api/*` routes (`X-API-Key` or `Bearer` token); empty disables auth |
| `ALLOW_PRIVATE_TARGETS` | `false` | Set `true` to allow scanning loopback/private/link-local IPs |
| `MAX_CONCURRENT_SCANS` | `3` | Maximum simultaneous target scans |
| `MAX_TARGETS` | `50` | Maximum number of monitored targets |
| `HTTP_TIMEOUT` | `10` | HTTP scanner timeout (seconds) |
| `SSL_TIMEOUT` | `10` | SSL scanner timeout (seconds) |
| `DNS_TIMEOUT` | `10` | DNS lookup timeout (seconds) |
| `PORT_SCAN_TIMEOUT` | `0.5` | Per-port TCP connect timeout (seconds) |
| `DEFAULT_SCAN_INTERVAL_MINUTES` | `60` | Default interval for new targets |
| `SCHEDULER_CHECK_INTERVAL_MINUTES` | `1` | How often the scheduler checks for due targets |

## Running Tests

```bash
pytest -v
```

## License

MIT License — see [LICENSE](LICENSE).
