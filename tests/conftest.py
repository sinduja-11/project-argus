"""Pytest fixtures: in-memory SQLite DB and FastAPI TestClient."""
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from argus.config import settings
from argus.database import Base, get_db
from argus.main import app

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session, monkeypatch):
    # Reset security settings to safe defaults for tests
    monkeypatch.setattr(settings, "ARGUS_API_KEY", "")
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_TARGETS", False)
    monkeypatch.setattr(settings, "MAX_TARGETS", 50)

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with patch("argus.main.start_scheduler"), patch("argus.main.stop_scheduler"):
        with TestClient(app) as c:
            yield c
    app.dependency_overrides.clear()
