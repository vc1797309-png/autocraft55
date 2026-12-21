from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.seed import seed_demo
from app import storage


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTOCRAFT_INIT_DB", "false")
    monkeypatch.setenv("AUTOCRAFT_SEED_DEMO", "false")
    monkeypatch.setenv("APP_ENV", "development")
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(storage, "UPLOAD_DIR", (tmp_path / "uploads").resolve())
    with TestingSession() as db:
        seed_demo(db)
        seed_demo(db)

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    engine.dispose()
