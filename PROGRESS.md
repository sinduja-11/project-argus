# Project Argus — Progress

## Status: COMPLETE ✅

All planned features are implemented, tested, and confirmed running.

---

## Done

- [x] **Project scaffold** — FastAPI app, SQLAlchemy/SQLite models (`Target`, `ScanResult`, `Alert`), Pydantic schemas, settings from `.env`, lifespan init
- [x] **Target management** — CRUD API (`GET/POST/PATCH/DELETE /api/targets/`), duplicate prevention, `MAX_TARGETS` limit
- [x] **HTTP scanner** — Uptime, status code, response time, redirect chain (httpx)
- [x] **SSL scanner** — TLS certificate validity, expiry, issuer, SANs, days-until-expiry (stdlib `ssl`)
- [x] **DNS scanner** — A, AAAA, MX, NS, TXT, CNAME, SOA record lookup (dnspython), NXDOMAIN detection
- [x] **Port scanner** — 16 common TCP ports, dangerous-service flagging (FTP/Telnet/SMB/RDP)
- [x] **Scanner service** — Orchestrates all 4 scanners per target with per-scanner error isolation
- [x] **Risk scorer** — Clamped 0–100 score with mutually exclusive SSL expiry tiers → Low/Medium/High/Critical
- [x] **Alert service** — Change-detection: site down/up, SSL invalid/expiring/recovered, port opened/closed, DNS record changed
- [x] **Scheduler** — APScheduler background job, checks targets at their configured interval, `MAX_CONCURRENT_SCANS` semaphore
- [x] **Private-IP blocking** — Rejects loopback, link-local, private, reserved IPs (resolved via socket); `ALLOW_PRIVATE_TARGETS=true` override
- [x] **API-key auth** — `ARGUS_API_KEY` enforced on all `/api/*` routes via `X-API-Key` header or `Bearer` token; HTML dashboard unprotected
- [x] **Dashboard (HTML)** — Jinja2 templates: dashboard overview, target detail, alerts view; dark-themed vanilla CSS
- [x] **JavaScript** — Vanilla JS: add-target modal, scan-now, delete-target, acknowledge/delete alerts, API-key storage, toast notifications
- [x] **Export** — JSON export (`/api/export/json`) and CSV export (`/api/export/csv`), optionally scoped to one target
- [x] **Security defaults** — Binds to `127.0.0.1`, private-IP SSRF guard, no hardcoded secrets, `.env.example` provided
- [x] **Tests** — 25 tests, all passing: risk scoring, clamping, SSL tier exclusivity, private-IP blocking (6 parametrised IPs), hostname resolution guard, API-key auth, target CRUD, scanners, alerts, export
- [x] **README** — Full setup, feature list, env-var table, authorized-use disclaimer

## Remaining

- [ ] **httpx2 migration** — Starlette 1.10 prints a deprecation warning about `httpx` vs `httpx2` in `TestClient`. The app itself is unaffected; only the test client triggers it. Upgrade path: `pip install httpx2` and update test imports when `httpx2` stabilises.
- [ ] **Postgres support** — `DATABASE_URL` accepts any SQLAlchemy URL; Postgres is untested.
- [ ] **Authentication on dashboard** — The HTML routes (`/`, `/targets/*`, `/alerts-view`) are intentionally unprotected so a browser can open them without header manipulation. Add session/cookie auth if the dashboard will be exposed beyond localhost.
