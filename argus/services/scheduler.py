"""APScheduler background job: re-scans targets when their interval is due."""
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.background import BackgroundScheduler

from argus.config import settings
from argus.database import SessionLocal
from argus.models import Target

logger = logging.getLogger(__name__)

_scheduler = BackgroundScheduler(
    executors={"default": ThreadPoolExecutor(max_workers=4)},
    job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 60},
)


def _scan_due_targets() -> None:
    """Runs every SCHEDULER_CHECK_INTERVAL_MINUTES. Scans targets that are due."""
    # Import here to avoid circular imports at module load time
    from argus.services.scanner_service import run_all_scans  # noqa: PLC0415

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        targets: list[Target] = db.query(Target).filter(Target.is_active.is_(True)).all()
        for target in targets:
            if _is_due(target, now):
                logger.info("Scheduler: scanning '%s'", target.name)
                try:
                    run_all_scans(db, target)
                except Exception as exc:
                    logger.error("Scheduler: scan failed for '%s': %s", target.name, exc)
                    db.rollback()
    except Exception as exc:
        logger.error("Scheduler job error: %s", exc)
    finally:
        db.close()


def _is_due(target: Target, now: datetime) -> bool:
    if target.last_scanned_at is None:
        return True
    last = target.last_scanned_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    return (now - last) >= timedelta(minutes=target.scan_interval_minutes)


def start_scheduler() -> None:
    _scheduler.add_job(
        _scan_due_targets,
        trigger="interval",
        minutes=settings.SCHEDULER_CHECK_INTERVAL_MINUTES,
        id="global_scan_check",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Argus scheduler started (checks every %d min).", settings.SCHEDULER_CHECK_INTERVAL_MINUTES)


def stop_scheduler() -> None:
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Argus scheduler stopped.")
