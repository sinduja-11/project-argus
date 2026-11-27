"""HTML dashboard routes (served via Jinja2 templates)."""
import json
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from argus.database import get_db
from argus.models import Alert, ScanResult, Target

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="argus/templates")


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard(request: Request, db: Session = Depends(get_db)):
    targets = db.query(Target).order_by(Target.risk_score.desc()).all()
    unacked = db.query(Alert).filter(Alert.is_acknowledged.is_(False)).count()
    critical = sum(1 for t in targets if t.risk_level == "Critical")
    high = sum(1 for t in targets if t.risk_level == "High")

    return templates.TemplateResponse(request, "dashboard.html", {
        "targets": targets,
        "unacked_alerts": unacked,
        "critical_count": critical,
        "high_count": high,
        "total_targets": len(targets),
    })


@router.get("/targets/{target_id}", response_class=HTMLResponse, include_in_schema=False)
def target_detail(request: Request, target_id: int, db: Session = Depends(get_db)):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target not found")

    # Latest result per scanner type
    latest: dict[str, dict] = {}
    for stype in ("http", "ssl", "dns", "port"):
        result = (
            db.query(ScanResult)
            .filter(ScanResult.target_id == target_id, ScanResult.scanner_type == stype)
            .order_by(ScanResult.ran_at.desc())
            .first()
        )
        if result:
            latest[stype] = {
                "result": result,
                "data": json.loads(result.raw_data or "{}"),
            }

    history = (
        db.query(ScanResult)
        .filter(ScanResult.target_id == target_id)
        .order_by(ScanResult.ran_at.desc())
        .limit(50)
        .all()
    )
    alerts = (
        db.query(Alert)
        .filter(Alert.target_id == target_id)
        .order_by(Alert.created_at.desc())
        .limit(30)
        .all()
    )

    return templates.TemplateResponse(request, "target_detail.html", {
        "target": target,
        "latest": latest,
        "history": history,
        "alerts": alerts,
    })


@router.get("/alerts-view", response_class=HTMLResponse, include_in_schema=False)
def alerts_view(request: Request, db: Session = Depends(get_db)):
    alerts = db.query(Alert).order_by(Alert.created_at.desc()).limit(200).all()
    unacked = sum(1 for a in alerts if not a.is_acknowledged)
    return templates.TemplateResponse(request, "alerts.html", {
        "alerts": alerts,
        "unacked_count": unacked,
    })
