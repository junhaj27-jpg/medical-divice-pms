import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.app.main import app
from backend.app.repositories.db import db
from backend.app.models.entities import Base
from backend.app.core.config import settings
from backend.app.security.auth import windows


@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    import backend.app.repositories.db as db_module

    monkeypatch.setattr(db_module, "Session", factory)

    def override():
        with factory() as session:
            yield session

    settings.forge_api_key = "test-api-key"
    settings.jwt_secret = "x" * 40
    windows.clear()
    app.dependency_overrides[db] = override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()
