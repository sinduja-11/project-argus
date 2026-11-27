"""Extended Alerts API: triage, SSE live stream, stats, demo mode."""
import json
import random
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from argus.database import get_db
from argus.models import Alert, Target
from argus.schemas import AlertResponse, AlertTriage, StatsResponse

router = APIRouter(prefix="/alerts", tags=["alerts"])

# SLA minutes by severity (time-to-triage targets)
SLA_MAP = {"critical": 15, "high": 60, "medium": 240, "low": 1440}

VALID_STATUSES = {"new", "investigating", "escalated", "resolved", "false_positive"}

# In-memory demo-mode flag (per process)
_demo_mode: bool = False


def _sla_minutes(severity: str) -> int:
    return SLA_MAP.get(severity.lower(), 1440)


@router.get("/", response_model=list[AlertResponse])
def list_alerts(
    target_id: Optional[int] = Query(None),
    unacknowledged_only: bool = Query(False),
    severity: Optional[str] = Query(None),
    triage_status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    sort: str = Query("created_at_desc"),
    db: Session = Depends(get_db),
):
    q = db.query(Alert)
    if target_id is not None:
        q = q.filter(Alert.target_id == target_id)
    if unacknowledged_only:
        q = q.filter(Alert.is_acknowledged.is_(False))
    if severity:
        q = q.filter(Alert.severity == severity.lower())
    if triage_status:
        q = q.filter(Alert.triage_status == triage_status.lower())
    if search:
        q = q.filter(Alert.message.ilike(f"%{search}%"))

    if sort == "severity_desc":
        from sqlalchemy import case
        sev_order = case({"critical": 0, "high": 1, "medium": 2, "low": 3}, value=Alert.severity, else_=4)
        q = q.order_by(sev_order, Alert.created_at.desc())
    else:
        q = q.order_by(Alert.created_at.desc())

    return q.limit(limit).all()


@router.get("/stats", response_model=StatsResponse)
def get_stats(db: Session = Depends(get_db)):
    targets = db.query(Target).all()
    open_alerts = db.query(Alert).filter(
        Alert.triage_status.in_(["new", "investigating", "escalated"])
    ).all()
    scores = [t.risk_score for t in targets]
    return StatsResponse(
        total_targets=len(targets),
        open_alerts=len(open_alerts),
        critical_alerts=sum(1 for a in open_alerts if a.severity == "critical"),
        high_alerts=sum(1 for a in open_alerts if a.severity == "high"),
        medium_alerts=sum(1 for a in open_alerts if a.severity == "medium"),
        low_alerts=sum(1 for a in open_alerts if a.severity == "low"),
        avg_risk_score=round(sum(scores) / len(scores), 1) if scores else 0.0,
        simulated_mode=_demo_mode,
    )


@router.get("/history")
def alert_history(days: int = Query(7, ge=1, le=30), db: Session = Depends(get_db)):
    """Return alert counts per day for the past N days (for the chart)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    alerts = db.query(Alert).filter(Alert.created_at >= cutoff).all()
    # bucket by UTC date
    buckets: dict[str, dict[str, int]] = {}
    for a in alerts:
        d = a.created_at.strftime("%Y-%m-%d")
        if d not in buckets:
            buckets[d] = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        sev = a.severity.lower() if a.severity.lower() in buckets[d] else "low"
        buckets[d][sev] += 1
    # fill missing days
    result = []
    for i in range(days):
        day = (datetime.now(timezone.utc) - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d")
        result.append({"date": day, **buckets.get(day, {"critical": 0, "high": 0, "medium": 0, "low": 0})})
    return result


@router.get("/{alert_id}", response_model=AlertResponse)
def get_alert(alert_id: int, db: Session = Depends(get_db)):
    a = db.query(Alert).filter(Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
    return a


@router.patch("/{alert_id}/triage", response_model=AlertResponse)
def triage_alert(alert_id: int, payload: AlertTriage, db: Session = Depends(get_db)):
    a = db.query(Alert).filter(Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
    if payload.triage_status is not None:
        if payload.triage_status not in VALID_STATUSES:
            raise HTTPException(status_code=422, detail=f"Invalid triage_status. Must be one of: {VALID_STATUSES}")
        a.triage_status = payload.triage_status
        if payload.triage_status in ("resolved", "false_positive"):
            a.is_acknowledged = True
            a.resolved_at = datetime.now(timezone.utc)
    if payload.assigned_to is not None:
        a.assigned_to = payload.assigned_to.strip() or None
    if payload.notes is not None:
        a.notes = payload.notes
    db.commit()
    db.refresh(a)
    return a


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    a = db.query(Alert).filter(Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
    a.is_acknowledged = True
    db.commit()
    db.refresh(a)
    return a


@router.delete("/{alert_id}", status_code=204)
def delete_alert(alert_id: int, db: Session = Depends(get_db)):
    a = db.query(Alert).filter(Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
    db.delete(a)
    db.commit()


# ── Demo Mode ────────────────────────────────────────────────────────────────

@router.post("/demo/enable")
def enable_demo(db: Session = Depends(get_db)):
    global _demo_mode
    _demo_mode = True
    _inject_simulated_alerts(db)
    return {"demo_mode": True, "message": "Simulated alerts injected. This data is NOT real."}


@router.post("/demo/disable")
def disable_demo(db: Session = Depends(get_db)):
    global _demo_mode
    _demo_mode = False
    db.query(Alert).filter(Alert.is_simulated.is_(True)).delete()
    db.commit()
    return {"demo_mode": False, "message": "Simulated alerts removed."}


def _inject_simulated_alerts(db: Session):
    """Create a realistic-looking set of simulated SOC alerts."""
    now = datetime.now(timezone.utc)
    targets = db.query(Target).all()
    # Always create at least some even if no targets exist
    target_id = targets[0].id if targets else None

    SIMULATED = [
        ("critical", "site_down", "SIMULATED: Target is unreachable — HTTP timeout after 10s", -2),
        ("critical", "ssl_expiring_critical", "SIMULATED: SSL certificate expires in 3 days — renew immediately", -15),
        ("high", "port_opened", "SIMULATED: New open port detected: 3389/RDP ⚠ DANGEROUS SERVICE", -45),
        ("high", "ssl_expiring_soon", "SIMULATED: SSL certificate expires in 22 days — plan renewal", -120),
        ("medium", "dns_changed", "SIMULATED: DNS A records changed — added: 203.0.113.42; removed: 203.0.113.10", -300),
        ("medium", "port_opened", "SIMULATED: New open port detected: 22/SSH", -480),
        ("low", "site_recovered", "SIMULATED: Target back online after 4-minute outage", -600),
        ("low", "port_closed", "SIMULATED: Port 8080 closed on target", -900),
    ]

    statuses = ["new", "new", "new", "investigating", "investigating", "escalated", "new", "resolved"]
    for i, (sev, atype, msg, minutes_ago) in enumerate(SIMULATED):
        a = Alert(
            target_id=target_id,
            scan_result_id=None,
            alert_type=atype,
            message=msg,
            severity=sev,
            is_acknowledged=statuses[i] in ("resolved", "false_positive"),
            triage_status=statuses[i],
            is_simulated=True,
            sla_minutes=SLA_MAP.get(sev),
            created_at=now + timedelta(minutes=minutes_ago),
        )
        db.add(a)
    db.commit()


# ── SSE Live Stream ────────────────────────────────────────────────────────────

@router.get("/stream/live")
async def sse_stream(db: Session = Depends(get_db)):
    """Server-Sent Events: pushes new alerts every 5s. Stats every 5s."""

    async def event_generator():
        last_id = db.query(Alert).count()
        yield f"data: {json.dumps({'type': 'connected'})}\n\n"
        while True:
            await asyncio.sleep(5)
            try:
                new_alerts = db.query(Alert).filter(Alert.id > last_id).order_by(Alert.id).all()
                for a in new_alerts:
                    payload = {
                        "type": "alert",
                        "id": a.id,
                        "severity": a.severity,
                        "message": a.message,
                        "alert_type": a.alert_type,
                        "triage_status": a.triage_status,
                        "is_simulated": a.is_simulated,
                        "created_at": a.created_at.isoformat(),
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
                    last_id = a.id
                # Always send a heartbeat with stats
                total = db.query(Alert).filter(Alert.triage_status.in_(["new", "investigating", "escalated"])).count()
                yield f"data: {json.dumps({'type': 'heartbeat', 'open_alerts': total})}\n\n"
            except Exception:
                yield f"data: {json.dumps({'type': 'error'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
