"""Fixtures de teste — MySQL exclusivamente, database separado."""

import os

os.environ["ENVIRONMENT"] = "testing"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db, make_test_engine
import app.models  # noqa: F401

test_engine = make_test_engine()
Base.metadata.drop_all(test_engine)
Base.metadata.create_all(test_engine)
TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

from app.main import app  # noqa: E402

CSRF = "test-csrf-token-value"


@pytest.fixture(autouse=True)
def clean_tables():
    with test_engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    yield


@pytest.fixture
def db():
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        test_client.cookies.set("nina_csrf", CSRF)
        yield test_client
    app.dependency_overrides.clear()


def csrf_headers() -> dict[str, str]:
    return {"X-CSRF-Token": CSRF}


def register_and_login(client: TestClient, email: str, password: str = "Senha12345") -> dict:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": password},
        headers=csrf_headers(),
    )
    assert response.status_code == 201, response.text
    # Email verification no longer required - login directly
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers=csrf_headers(),
    )
    assert login.status_code == 200, login.text
    return login.json()["user"]
