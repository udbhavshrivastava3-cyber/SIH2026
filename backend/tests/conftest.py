"""Test session configuration: in-memory SQLite shared across sessions."""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["LLM_PROVIDER"] = ""  # AI tests use fakes
os.environ["SECRET_KEY"] = "test_secret_key_for_pytest_only"
os.environ["RATELIMIT_ENABLED"] = "false"  # TestClient shares one IP; limits would cascade

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture()
def test_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one shared in-memory DB for all connections
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine):
    TestingSession = sessionmaker(bind=test_engine)
    db = TestingSession()
    yield db
    db.close()


@pytest.fixture()
def client(test_engine):
    """TestClient with DB dependency override."""
    TestingSession = sessionmaker(bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
