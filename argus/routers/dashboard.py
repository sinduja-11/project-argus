"""HTML dashboard routes — SOC edition."""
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
def soc_overview(request: Request, db: Session = Depends(get_db)):
    targets = db.query(Target).order_by(Target.risk_score.desc()).all()
    open_alerts = db.query(Alert).filter(
        Alert.triage_status.in_(["new", "investigating", "escalated"])
    ).order_by(Alert.created_at.desc()).limit(20).all()
    scores = [t.risk_score for t in targets]
    avg_risk = round(sum(scores) / len(scores), 1) if scores else 0
    return templates.TemplateResponse(request, "soc_overview.html", {
        "targets": targets,
        "open_alerts": open_alerts,
        "total_targets": len(targets),
        "avg_risk": avg_risk,
        "critical_count": sum(1 for a in open_alerts if a.severity == "critical"),
        "unacked_alerts": sum(1 for a in open_alerts if not a.is_acknowledged),
    })


@router.get("/queue", response_class=HTMLResponse, include_in_schema=False)
def alert_queue(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(request, "soc_queue.html", {})


@router.get("/targets-view", response_class=HTMLResponse, include_in_schema=False)
def targets_view(request: Request, db: Session = Depends(get_db)):
    targets = db.query(Target).order_by(Target.risk_score.desc()).all()
    return templates.TemplateResponse(request, "soc_targets.html", {"targets": targets})


@router.get("/reports", response_class=HTMLResponse, include_in_schema=False)
def reports_view(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(request, "soc_reports.html", {})


@router.get("/targets/{target_id}", response_class=HTMLResponse, include_in_schema=False)
def target_detail(request: Request, target_id: int, db: Session = Depends(get_db)):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target not found")
    latest: dict[str, dict] = {}
    for stype in ("http", "ssl", "dns", "port"):
        result = (
            db.query(ScanResult)
            .filter(ScanResult.target_id == target_id, ScanResult.scanner_type == stype)
            .order_by(ScanResult.ran_at.desc()).first()
        )
        if result:
            latest[stype] = {"result": result, "data": json.loads(result.raw_data or "{}")}
    history = (
        db.query(ScanResult).filter(ScanResult.target_id == target_id)
        .order_by(ScanResult.ran_at.desc()).limit(50).all()
    )
    alerts = (
        db.query(Alert).filter(Alert.target_id == target_id)
        .order_by(Alert.created_at.desc()).limit(30).all()
    )
    return templates.TemplateResponse(request, "soc_target_detail.html", {
        "target": target, "latest": latest, "history": history, "alerts": alerts,
    })


@router.get("/alerts-view", response_class=HTMLResponse, include_in_schema=False)
def alerts_legacy(request: Request):
    """Redirect legacy URL to queue page."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/queue")
