"""SQLAlchemy engine, session factory, declarative base, and helpers."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from argus.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    # Required for SQLite to allow use across threads
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """Create all tables (safe to call repeatedly) and apply schema updates."""
    import argus.models  # noqa: F401 — registers models with Base
    Base.metadata.create_all(bind=engine)
    
    # Auto-migrate any missing columns on SQLite
    if settings.DATABASE_URL.startswith("sqlite"):
        with engine.connect() as conn:
            # Check alerts columns
            existing_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(alerts)").fetchall()}
            if existing_cols:
                if "triage_status" not in existing_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN triage_status VARCHAR(30) DEFAULT 'new' NOT NULL")
                if "assigned_to" not in existing_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN assigned_to VARCHAR(100)")
                if "notes" not in existing_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN notes TEXT")
                if "resolved_at" not in existing_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN resolved_at DATETIME")
                if "sla_minutes" not in existing_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN sla_minutes INTEGER")
                if "is_simulated" not in existing_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN is_simulated BOOLEAN DEFAULT 0 NOT NULL")
                conn.commit()


def get_db():
    """FastAPI dependency: yields a DB session and closes it on exit."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
