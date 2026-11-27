"""
Detect meaningful state changes between consecutive scan results and
create Alert rows for each finding.
"""
import json
from sqlalchemy.orm import Session

from argus.models import Alert, ScanResult, Target


def detect_and_create_alerts(
    db: Session, target: Target, new_results: list[ScanResult],
) -> list[Alert]:
    """
    For each result in *new_results*, compare against the most recent
    previous result of the same scanner type. Create Alert rows for
    any changes that cross a significance threshold.

    Returned alerts are added to *db* but not yet committed.
    """
    created: list[Alert] = []

    for result in new_results:
        prev = (
            db.query(ScanResult)
            .filter(
                ScanResult.target_id == target.id,
                ScanResult.scanner_type == result.scanner_type,
                ScanResult.id != result.id,
            )
            .order_by(ScanResult.ran_at.desc())
            .first()
        )

        new_data = json.loads(result.raw_data or "{}")
        prev_data = json.loads(prev.raw_data or "{}") if prev else {}

        handlers = {
            "http": _check_http,
            "ssl":  _check_ssl,
            "port": _check_ports,
            "dns":  _check_dns,
        }
        handler = handlers.get(result.scanner_type)
        if handler:
            new_alerts = handler(target, result, new_data, prev_data)
            for a in new_alerts:
                db.add(a)
            created.extend(new_alerts)

    return created


# ── Per-scanner checkers ──────────────────────────────────────────────────────

def _check_http(target, result, new_data, prev_data) -> list[Alert]:
    new_up = new_data.get("is_up", False)
    prev_up = prev_data.get("is_up", True)   # assume was up if no history

    if not new_up and prev_up:
        return [Alert(
            target_id=target.id, scan_result_id=result.id,
            alert_type="site_down",
            message=(
                f"Target '{target.name}' ({target.value}) is DOWN. "
                f"Status: {new_data.get('status_code', 'N/A')} | "
                f"Error: {new_data.get('error') or 'N/A'}"
            ),
            severity="critical",
        )]
    if new_up and not prev_up:
        return [Alert(
            target_id=target.id, scan_result_id=result.id,
            alert_type="site_recovered",
            message=f"Target '{target.name}' ({target.value}) is back UP (HTTP {new_data.get('status_code', '?')}).",
            severity="low",
        )]
    return []


def _check_ssl(target, result, new_data, prev_data) -> list[Alert]:
    alerts: list[Alert] = []
    is_valid = new_data.get("is_valid", True)
    prev_valid = prev_data.get("is_valid", True) if prev_data else True
    days = new_data.get("days_until_expiry")
    prev_days = prev_data.get("days_until_expiry", 9999) if prev_data else 9999

    if not is_valid and prev_valid:
        alerts.append(Alert(
            target_id=target.id, scan_result_id=result.id,
            alert_type="ssl_invalid",
            message=f"SSL certificate for '{target.name}' is INVALID: {new_data.get('error', 'unknown error')}",
            severity="critical",
        ))
    elif is_valid and not prev_valid:
        alerts.append(Alert(
            target_id=target.id, scan_result_id=result.id,
            alert_type="ssl_recovered",
            message=f"SSL certificate for '{target.name}' is now valid.",
            severity="low",
        ))
    elif is_valid and days is not None:
        if days < 7 and prev_days >= 7:
            alerts.append(Alert(
                target_id=target.id, scan_result_id=result.id,
                alert_type="ssl_expiring_critical",
                message=f"SSL certificate for '{target.name}' expires in {days} day(s)! Renew immediately.",
                severity="critical",
            ))
        elif days < 30 and prev_days >= 30:
            alerts.append(Alert(
                target_id=target.id, scan_result_id=result.id,
                alert_type="ssl_expiring_soon",
                message=f"SSL certificate for '{target.name}' expires in {days} days. Plan renewal.",
                severity="high",
            ))
    return alerts


def _check_ports(target, result, new_data, prev_data) -> list[Alert]:
    if not prev_data:
        return []  # first scan — no baseline

    new_open = {p["port"] for p in new_data.get("ports", []) if p["state"] == "open"}
    prev_open = {p["port"] for p in prev_data.get("ports", []) if p["state"] == "open"}
    port_meta = {p["port"]: p for p in new_data.get("ports", [])}

    alerts: list[Alert] = []
    for port in sorted(new_open - prev_open):
        meta = port_meta.get(port, {})
        svc = meta.get("service", "unknown")
        dangerous = meta.get("is_dangerous", False)
        alerts.append(Alert(
            target_id=target.id, scan_result_id=result.id,
            alert_type="port_opened",
            message=(
                f"New open port on '{target.name}': {port}/{svc}"
                + ("  ⚠ DANGEROUS SERVICE" if dangerous else "")
            ),
            severity="critical" if dangerous else "high",
        ))
    for port in sorted(prev_open - new_open):
        alerts.append(Alert(
            target_id=target.id, scan_result_id=result.id,
            alert_type="port_closed",
            message=f"Port {port} is now CLOSED on '{target.name}'.",
            severity="low",
        ))
    return alerts


def _check_dns(target, result, new_data, prev_data) -> list[Alert]:
    if not prev_data:
        return []

    alerts: list[Alert] = []
    new_recs = new_data.get("records", {})
    prev_recs = prev_data.get("records", {})

    for rtype in ("A", "AAAA", "MX", "NS"):
        new_set = set(new_recs.get(rtype, []))
        prev_set = set(prev_recs.get(rtype, []))
        if new_set == prev_set:
            continue
        added = new_set - prev_set
        removed = prev_set - new_set
        parts = []
        if added:
            parts.append(f"added: {', '.join(sorted(added))}")
        if removed:
            parts.append(f"removed: {', '.join(sorted(removed))}")
        alerts.append(Alert(
            target_id=target.id, scan_result_id=result.id,
            alert_type="dns_changed",
            message=f"DNS {rtype} records changed for '{target.name}': {'; '.join(parts)}",
            severity="high",
        ))
    return alerts
