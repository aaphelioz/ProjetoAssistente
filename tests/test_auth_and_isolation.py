"""Fluxos de autenticação, onboarding e isolamento entre contas."""

from fastapi.testclient import TestClient

from tests.conftest import csrf_headers, register_and_login


def test_full_flow_without_authentication(client: TestClient):
    assert client.get("/api/conversations").status_code == 401
    assert client.get("/api/memories").status_code == 401
    assert client.get("/api/settings").status_code == 401


def test_register_verify_login_onboarding(client: TestClient):
    user = register_and_login(client, "fluxo@example.com")
    assert user["email_verified"] is True
    assert user["onboarding_completed"] is False
    assert user["assistant_name"] is None

    # Chat bloqueado até escolher o nome.
    blocked = client.post("/api/chat", json={"content": "oi"}, headers=csrf_headers())
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "onboarding_required"

    onboarding = client.post(
        "/api/onboarding/complete",
        json={"assistant_name": "Vêspera", "personal_context": "Estudo direito"},
        headers=csrf_headers(),
    )
    assert onboarding.status_code == 200
    assert onboarding.json()["user"]["assistant_name"] == "Vêspera"

    me = client.get("/api/auth/me").json()
    assert me["user"]["assistant_name"] == "Vêspera"
    assert me["user"]["onboarding_completed"] is True


def test_name_change_preserves_identity(client: TestClient):
    register_and_login(client, "nome@example.com")
    client.post(
        "/api/onboarding/complete",
        json={"assistant_name": "Aurora"},
        headers=csrf_headers(),
    )
    changed = client.patch(
        "/api/settings/assistant-name",
        json={"assistant_name": "Cinzento"},
        headers=csrf_headers(),
    )
    assert changed.status_code == 200
    assert changed.json()["assistant_name"] == "Cinzento"
    assert client.get("/api/settings").json()["assistant_name"] == "Cinzento"


def test_data_isolation_between_accounts(client: TestClient):
    register_and_login(client, "alice@example.com")
    client.post(
        "/api/onboarding/complete",
        json={"assistant_name": "Lira"},
        headers=csrf_headers(),
    )
    conversation = client.post(
        "/api/conversations", json={"title": "Privada de Alice"}, headers=csrf_headers()
    ).json()
    client.post("/api/memories", json={"title": "Alice Studio", "content": "Alice mora em SP"}, headers=csrf_headers())

    # Logout e login com outra conta.
    assert client.post("/api/auth/logout", json={}, headers=csrf_headers()).status_code == 200
    assert client.get("/api/conversations").status_code == 401
    register_and_login(client, "bob@example.com")
    client.post(
        "/api/onboarding/complete",
        json={"assistant_name": "Sombra"},
        headers=csrf_headers(),
    )

    assert client.get("/api/conversations").json()["conversations"] == []
    assert client.get("/api/memories").json()["memories"] == []
    assert client.get(f"/api/conversations/{conversation['id']}/messages").status_code == 404
    assert client.delete(f"/api/conversations/{conversation['id']}", headers=csrf_headers()).status_code == 404

    # Volta para a conta original: dados intactos.
    client.post("/api/auth/logout", json={}, headers=csrf_headers())
    client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Senha12345"},
        headers=csrf_headers(),
    )
    assert client.get("/api/conversations").json()["conversations"][0]["title"] == "Privada de Alice"
    assert client.get("/api/memories").json()["memories"][0]["title"] == "Alice Studio"


def test_csrf_required(client: TestClient):
    register_and_login(client, "csrf@example.com")
    response = client.post("/api/conversations", json={"title": "sem csrf"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"


def test_wrong_password_does_not_create_session(client: TestClient):
    register_and_login(client, "senha@example.com")
    client.post("/api/auth/logout", json={}, headers=csrf_headers())
    response = client.post(
        "/api/auth/login",
        json={"email": "senha@example.com", "password": "Errada123"},
        headers=csrf_headers(),
    )
    assert response.status_code == 401
    assert client.get("/api/auth/me").status_code == 401
