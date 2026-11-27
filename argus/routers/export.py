"""JSON and CSV export endpoints."""
import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from argus.database import get_db
from argus.models import Alert, ScanResult, Target

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/json", summary="Export all data as JSON")
def export_json(
    target_id: int | None = Query(None, description="Limit export to one target"),
    db: Session = Depends(get_db),
):
    q = db.query(Target)
    if target_id is not None:
        q = q.filter(Target.id == target_id)
    targets = q.all()

    data = []
    for t in targets:
        scans = (
            db.query(ScanResult)
            .filter(ScanResult.target_id == t.id)
            .order_by(ScanResult.ran_at.desc())
            .all()
        )
        alerts = (
            db.query(Alert)
            .filter(Alert.target_id == t.id)
            .order_by(Alert.created_at.desc())
            .all()
        )
        data.append({
            "target": {
                "id": t.id, "name": t.name, "type": t.target_type, "value": t.value,
                "description": t.description,
                "risk_score": t.risk_score, "risk_level": t.risk_level,
                "last_scanned_at": t.last_scanned_at.isoformat() if t.last_scanned_at else None,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            },
            "scans": [
                {
                    "id": s.id, "scanner_type": s.scanner_type,
                    "ran_at": s.ran_at.isoformat(), "success": s.success,
                    "summary": s.summary,
                    "raw_data": json.loads(s.raw_data) if s.raw_data else {},
                }
                for s in scans
            ],
            "alerts": [
                {
                    "id": a.id, "type": a.alert_type, "message": a.message,
                    "severity": a.severity, "is_acknowledged": a.is_acknowledged,
                    "created_at": a.created_at.isoformat(),
                }
                for a in alerts
            ],
        })

    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "total_targets": len(targets),
        "data": data,
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": "attachment; filename=argus_export.json"},
    )


@router.get("/csv", summary="Export scan results as CSV")
def export_csv(
    target_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(ScanResult).join(Target)
    if target_id is not None:
        q = q.filter(ScanResult.target_id == target_id)
    results = q.order_by(ScanResult.ran_at.desc()).all()

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=[
        "scan_id", "target_id", "target_name", "target_value",
        "scanner_type", "ran_at", "success", "summary",
    ])
    writer.writeheader()
    for r in results:
        writer.writerow({
            "scan_id": r.id,
            "target_id": r.target_id,
            "target_name": r.target.name,
            "target_value": r.target.value,
            "scanner_type": r.scanner_type,
            "ran_at": r.ran_at.isoformat(),
            "success": r.success,
            "summary": r.summary,
        })

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=argus_scans.csv"},
    )
