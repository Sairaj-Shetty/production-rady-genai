import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-not-for-production"
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db.database import Base, engine


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def user_token(client):
    client.post(
        "/auth/register",
        json={
            "email": "user@example.com",
            "name": "Test User",
            "password": "strong-password-123",
        },
    )
    return client.post(
        "/auth/login",
        json={"email": "user@example.com", "password": "strong-password-123"},
    ).json()["access_token"]
