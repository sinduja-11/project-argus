"""Target CRUD API and manual scan trigger."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from argus.config import settings
from argus.database import get_db
from argus.models import Target
from argus.schemas import ScanTriggerResponse, TargetCreate, TargetResponse, TargetUpdate
from argus.utils import validate_target_network

router = APIRouter(prefix="/targets", tags=["targets"])


@router.get("/", response_model=list[TargetResponse], summary="List all targets")
def list_targets(db: Session = Depends(get_db)):
    return db.query(Target).order_by(Target.created_at.desc()).all()


@router.post("/", response_model=TargetResponse, status_code=status.HTTP_201_CREATED,
             summary="Add a new target")
def create_target(payload: TargetCreate, db: Session = Depends(get_db)):
    total = db.query(Target).count()
    if total >= settings.MAX_TARGETS:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum target limit ({settings.MAX_TARGETS}) reached.",
        )

    try:
        validate_target_network(payload.target_type, payload.value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    existing = db.query(Target).filter(Target.value == payload.value).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Target '{payload.value}' already exists (id={existing.id}).",
        )
    target = Target(**payload.model_dump())
    db.add(target)
    db.commit()
    db.refresh(target)
    return target


@router.get("/{target_id}", response_model=TargetResponse, summary="Get a single target")
def get_target(target_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, target_id)


@router.patch("/{target_id}", response_model=TargetResponse, summary="Update a target")
def update_target(target_id: int, payload: TargetUpdate, db: Session = Depends(get_db)):
    target = _get_or_404(db, target_id)
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(target, field, value)
    db.commit()
    db.refresh(target)
    return target


@router.delete("/{target_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Delete a target and all its data")
def delete_target(target_id: int, db: Session = Depends(get_db)):
    target = _get_or_404(db, target_id)
    db.delete(target)
    db.commit()


@router.post("/{target_id}/scan", response_model=ScanTriggerResponse,
             summary="Trigger an immediate scan (runs in background)")
def trigger_scan(
    target_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    target = _get_or_404(db, target_id)

    def _do_scan() -> None:
        from argus.database import SessionLocal  # noqa: PLC0415
        from argus.services.scanner_service import run_all_scans  # noqa: PLC0415
        scan_db = SessionLocal()
        try:
            t = scan_db.query(Target).filter(Target.id == target_id).first()
            if t:
                run_all_scans(scan_db, t)
        except Exception as exc:
            import logging
            logging.getLogger(__name__).error("Background scan failed: %s", exc)
            scan_db.rollback()
        finally:
            scan_db.close()

    background_tasks.add_task(_do_scan)
    return ScanTriggerResponse(
        message=f"Scan for '{target.name}' has been queued.",
        target_id=target.id,
    )


def _get_or_404(db: Session, target_id: int) -> Target:
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail=f"Target {target_id} not found.")
    return target
