"""Memórias, arquivos, sessões e validações de recurso."""

from fastapi.testclient import TestClient

from app.services import memory_service
from tests.conftest import CSRF, csrf_headers, register_and_login


def setup_account(client: TestClient, email: str) -> None:
    register_and_login(client, email)
    client.post(
        "/api/onboarding/complete",
        json={"assistant_name": "Tese"},
        headers=csrf_headers(),
    )


def test_memory_crud_and_deduplication(client: TestClient, db):
    setup_account(client, "mem@example.com")
    created = client.post(
        "/api/memories",
        json={
            "title": "Formação",
            "content": "Estudo engenharia de software na UFMG",
            "category": "estudos",
            "importance": 8,
        },
        headers=csrf_headers(),
    )
    assert created.status_code == 201
    memory_id = created.json()["id"]

    duplicate = client.post(
        "/api/memories",
        json={
            "title": "Formação",
            "content": "Estudo engenharia de software na UFMG",
            "category": "estudos",
            "importance": 6,
        },
        headers=csrf_headers(),
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == memory_id  # reforçou, não duplicou
    assert duplicate.json()["importance"] == 8

    from app.models.user import User

    user = db.query(User).filter(User.email == "mem@example.com").one()
    relevant = memory_service.retrieve_relevant(db, user.id, "engenharia software UFMG")
    assert [m.id for m in relevant] == [memory_id]

    updated = client.patch(
        f"/api/memories/{memory_id}",
        json={"content": "Formado em engenharia de software pela UFMG"},
        headers=csrf_headers(),
    )
    assert updated.status_code == 200
    assert "Formado" in updated.json()["content"]

    assert client.delete(f"/api/memories/{memory_id}", headers=csrf_headers()).status_code == 204
    assert client.get("/api/memories").json()["memories"] == []


def test_file_upload_download_and_ownership(client: TestClient):
    setup_account(client, "files@example.com")
    upload = client.post(
        "/api/files/upload",
        files={"file": ("exemplo.py", b"print('oi')\n", "text/x-python")},
        headers=csrf_headers(),
    )
    assert upload.status_code == 201, upload.text
    file_id = upload.json()["id"]
    assert upload.json()["original_name"] == "exemplo.py"

    downloaded = client.get(f"/api/files/{file_id}/download")
    assert downloaded.status_code == 200
    assert downloaded.content == b"print('oi')\n"

    client.post("/api/auth/logout", json={}, headers=csrf_headers())
    setup_account(client, "files2@example.com")
    assert client.get(f"/api/files/{file_id}/download").status_code == 404
    assert client.delete(f"/api/files/{file_id}", headers=csrf_headers()).status_code == 404


def test_session_management(client: TestClient):
    setup_account(client, "sess@example.com")
    sessions = client.get("/api/sessions").json()
    assert len(sessions) == 1
    assert sessions[0]["is_current"] is True

    # Outro "dispositivo" faz login e recebe uma sessão independente.
    other = TestClient(client.app)
    other.cookies.set("nina_csrf", CSRF)
    login = other.post(
        "/api/auth/login",
        json={"email": "sess@example.com", "password": "Senha12345"},
        headers=csrf_headers(),
    )
    assert login.status_code == 200

    sessions = client.get("/api/sessions").json()
    assert len(sessions) == 2
    remote = next(item for item in sessions if not item["is_current"])

    assert other.get("/api/auth/me").status_code == 200
    revoked = client.delete(f"/api/sessions/{remote['id']}", headers=csrf_headers())
    assert revoked.status_code == 204
    assert other.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 200


def test_duplicate_email_and_weak_password(client: TestClient):
    register_and_login(client, "dup@example.com")
    conflict = client.post(
        "/api/auth/register",
        json={"email": "dup@example.com", "password": "Senha12345"},
        headers=csrf_headers(),
    )
    assert conflict.status_code == 409
    weak = client.post(
        "/api/auth/register",
        json={"email": "fraca@example.com", "password": "1234567"},
        headers=csrf_headers(),
    )
    assert weak.status_code == 422
