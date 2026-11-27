"""ORM models: Target, ScanResult, Alert."""
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import relationship

from argus.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Target(Base):
    __tablename__ = "targets"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    target_type = Column(String(20), nullable=False)   # domain | ip | url
    value = Column(String(500), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    scan_interval_minutes = Column(Integer, default=60, nullable=False)

    # Updated after every scan run
    risk_score = Column(Integer, default=0, nullable=False)
    risk_level = Column(String(20), default="Unknown", nullable=False)
    last_scanned_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=_now)

    scan_results = relationship(
        "ScanResult", back_populates="target",
        cascade="all, delete-orphan", lazy="select",
    )
    alerts = relationship(
        "Alert", back_populates="target",
        cascade="all, delete-orphan", lazy="select",
    )


class ScanResult(Base):
    __tablename__ = "scan_results"

    id = Column(Integer, primary_key=True, index=True)
    target_id = Column(Integer, ForeignKey("targets.id", ondelete="CASCADE"), nullable=False)
    scanner_type = Column(String(50), nullable=False)  # http | ssl | dns | port
    ran_at = Column(DateTime, default=_now)
    success = Column(Boolean, nullable=False, default=False)
    raw_data = Column(Text, nullable=True)   # JSON string
    summary = Column(Text, nullable=True)

    target = relationship("Target", back_populates="scan_results")
    alerts = relationship("Alert", back_populates="scan_result")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    target_id = Column(Integer, ForeignKey("targets.id", ondelete="CASCADE"), nullable=True)
    scan_result_id = Column(
        Integer, ForeignKey("scan_results.id", ondelete="SET NULL"), nullable=True,
    )
    alert_type = Column(String(50), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(20), nullable=False, default="medium")  # low|medium|high|critical
    is_acknowledged = Column(Boolean, default=False, nullable=False)
    # Triage workflow
    triage_status = Column(String(30), default="new", nullable=False)  # new|investigating|escalated|resolved|false_positive
    assigned_to = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    # SLA breach minutes (derived from severity if None)
    sla_minutes = Column(Integer, nullable=True)
    # Demo / simulated data flag
    is_simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=_now)

    target = relationship("Target", back_populates="alerts")
    scan_result = relationship("ScanResult", back_populates="alerts")
