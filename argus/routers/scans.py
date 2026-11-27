"""Scan history API."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from argus.database import get_db
from argus.models import ScanResult
from argus.schemas import ScanResultResponse

router = APIRouter(prefix="/scans", tags=["scans"])


@router.get("/", response_model=list[ScanResultResponse])
def list_scans(
    target_id: Optional[int] = Query(None, description="Filter by target ID"),
    scanner_type: Optional[str] = Query(None, description="http | ssl | dns | port"),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    q = db.query(ScanResult)
    if target_id is not None:
        q = q.filter(ScanResult.target_id == target_id)
    if scanner_type is not None:
        q = q.filter(ScanResult.scanner_type == scanner_type)
    return q.order_by(ScanResult.ran_at.desc()).limit(limit).all()


@router.get("/{scan_id}", response_model=ScanResultResponse)
def get_scan(scan_id: int, db: Session = Depends(get_db)):
    result = db.query(ScanResult).filter(ScanResult.id == scan_id).first()
    if not result:
        raise HTTPException(status_code=404, detail=f"Scan {scan_id} not found.")
    return result
