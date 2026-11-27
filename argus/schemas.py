"""Pydantic schemas for request validation and API responses."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator


# ── Targets ──────────────────────────────────────────────────────────────────

class TargetCreate(BaseModel):
    name: str
    target_type: str          # domain | ip | url
    value: str
    description: Optional[str] = None
    scan_interval_minutes: int = 60

    @field_validator("target_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        allowed = {"domain", "ip", "url"}
        if v not in allowed:
            raise ValueError(f"target_type must be one of: {', '.join(sorted(allowed))}")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name cannot be empty")
        if len(v) > 100:
            raise ValueError("name must be 100 characters or fewer")
        return v

    @field_validator("value")
    @classmethod
    def validate_value(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("value cannot be empty")
        if len(v) > 500:
            raise ValueError("value must be 500 characters or fewer")
        return v

    @field_validator("scan_interval_minutes")
    @classmethod
    def validate_interval(cls, v: int) -> int:
        if v < 1:
            raise ValueError("scan_interval_minutes must be ≥ 1")
        if v > 10080:
            raise ValueError("scan_interval_minutes must be ≤ 10080 (1 week)")
        return v


class TargetUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    scan_interval_minutes: Optional[int] = None


class TargetResponse(BaseModel):
    id: int
    name: str
    target_type: str
    value: str
    description: Optional[str]
    is_active: bool
    scan_interval_minutes: int
    risk_score: int
    risk_level: str
    created_at: datetime
    last_scanned_at: Optional[datetime]

    model_config = {"from_attributes": True}


# ── Scan Results ──────────────────────────────────────────────────────────────

class ScanResultResponse(BaseModel):
    id: int
    target_id: int
    scanner_type: str
    ran_at: datetime
    success: bool
    raw_data: Optional[str]
    summary: Optional[str]

    model_config = {"from_attributes": True}


# ── Alerts ───────────────────────────────────────────────────────────────────

class AlertResponse(BaseModel):
    id: int
    target_id: Optional[int] = None
    scan_result_id: Optional[int]
    alert_type: str
    message: str
    severity: str
    is_acknowledged: bool
    triage_status: str
    assigned_to: Optional[str]
    notes: Optional[str]
    resolved_at: Optional[datetime]
    sla_minutes: Optional[int]
    is_simulated: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertTriage(BaseModel):
    triage_status: Optional[str] = None   # new|investigating|escalated|resolved|false_positive
    assigned_to: Optional[str] = None
    notes: Optional[str] = None


# ── Stats ─────────────────────────────────────────────────────────────────────

class StatsResponse(BaseModel):
    total_targets: int
    open_alerts: int
    critical_alerts: int
    high_alerts: int
    medium_alerts: int
    low_alerts: int
    avg_risk_score: float
    simulated_mode: bool


# ── Misc ──────────────────────────────────────────────────────────────────────

class ScanTriggerResponse(BaseModel):
    message: str
    target_id: int
