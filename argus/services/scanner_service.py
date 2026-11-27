"""Orchestrates all scanners for a single target and persists results."""
import json
import logging
import threading
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from argus.config import settings
from argus.models import ScanResult, Target
from argus.scanners.dns_check import check_dns
from argus.scanners.http_check import check_http
from argus.scanners.port_check import check_ports
from argus.scanners.ssl_check import check_ssl
from argus.services.alert_service import detect_and_create_alerts
from argus.services.risk_scorer import compute_risk
from argus.utils import extract_hostname, get_scan_url, should_scan_dns, should_scan_ssl

logger = logging.getLogger(__name__)

_scan_semaphore = threading.Semaphore(max(1, settings.MAX_CONCURRENT_SCANS))


def run_all_scans(db: Session, target: Target) -> list[ScanResult]:
    """
    Run HTTP, SSL, DNS, and port scans (as applicable) for *target*.
    Enforces MAX_CONCURRENT_SCANS via a semaphore.
    Persists results, updates risk score/level, creates alerts, commits.
    Returns the list of ScanResult objects created.
    """
    with _scan_semaphore:
        return _execute_scans(db, target)


def _execute_scans(db: Session, target: Target) -> list[ScanResult]:
    logger.info("Starting scan: %s (%s)", target.name, target.value)
    hostname = extract_hostname(target)
    scan_url = get_scan_url(target)
    results: list[ScanResult] = []

    # ── HTTP (always) ─────────────────────────────────────────────────────────
    try:
        data = check_http(scan_url)
        is_up = data.get("is_up", False)
        code = data.get("status_code", "N/A")
        ms = data.get("response_time_ms", "?")
        r = ScanResult(
            target_id=target.id, scanner_type="http",
            success=is_up,
            raw_data=json.dumps(data),
            summary=f"{'UP' if is_up else 'DOWN'} | HTTP {code} | {ms} ms",
        )
        db.add(r); db.flush()
        results.append(r)
        logger.info("  HTTP: %s", r.summary)
    except Exception as exc:
        logger.error("  HTTP scan error for %s: %s", target.value, exc)

    # ── SSL (domain / https URL) ───────────────────────────────────────────────
    if should_scan_ssl(target):
        try:
            data = check_ssl(hostname)
            valid = data.get("is_valid", False)
            days = data.get("days_until_expiry")
            days_str = f"{days}d" if days is not None else "N/A"
            r = ScanResult(
                target_id=target.id, scanner_type="ssl",
                success=valid,
                raw_data=json.dumps(data),
                summary=f"{'Valid' if valid else 'INVALID'} | Expires in {days_str}",
            )
            db.add(r); db.flush()
            results.append(r)
            logger.info("  SSL: %s", r.summary)
        except Exception as exc:
            logger.error("  SSL scan error for %s: %s", target.value, exc)

    # ── DNS (domain / non-IP URL) ─────────────────────────────────────────────
    if should_scan_dns(target):
        try:
            data = check_dns(hostname)
            recs = data.get("records", {})
            r = ScanResult(
                target_id=target.id, scanner_type="dns",
                success=True,
                raw_data=json.dumps(data),
                summary=(
                    f"A:{len(recs.get('A', []))} "
                    f"MX:{len(recs.get('MX', []))} "
                    f"NS:{len(recs.get('NS', []))}"
                ),
            )
            db.add(r); db.flush()
            results.append(r)
            logger.info("  DNS: %s", r.summary)
        except Exception as exc:
            logger.error("  DNS scan error for %s: %s", target.value, exc)

    # ── Ports (always) ────────────────────────────────────────────────────────
    try:
        data = check_ports(hostname)
        open_ports = data.get("open_ports", [])
        r = ScanResult(
            target_id=target.id, scanner_type="port",
            success=True,
            raw_data=json.dumps(data),
            summary=f"Open: {open_ports if open_ports else 'none'}",
        )
        db.add(r); db.flush()
        results.append(r)
        logger.info("  Ports: %s", r.summary)
    except Exception as exc:
        logger.error("  Port scan error for %s: %s", target.value, exc)

    # ── Risk score ────────────────────────────────────────────────────────────
    if results:
        score, level = compute_risk(results)
        target.risk_score = score
        target.risk_level = level
        logger.info("  Risk: %s (%d/100)", level, score)

    # ── Alerts ────────────────────────────────────────────────────────────────
    new_alerts = detect_and_create_alerts(db, target, results)
    if new_alerts:
        logger.info("  Alerts created: %d", len(new_alerts))

    # ── Finalise ──────────────────────────────────────────────────────────────
    target.last_scanned_at = datetime.now(timezone.utc)
    db.commit()
    logger.info("Scan complete: %s — %d results", target.name, len(results))
    return results
