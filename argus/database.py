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
    """Create all tables (safe to call repeatedly)."""
    import argus.models  # noqa: F401 — registers models with Base
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency: yields a DB session and closes it on exit."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
