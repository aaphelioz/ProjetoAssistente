"""Teste de fumaça contra um servidor em execução (MySQL real).

Uso: python scripts/smoke_test.py [http://127.0.0.1:8000]
"""

from __future__ import annotations

import sys
import time
import uuid

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"


def check(condition: bool, label: str, detail: str = "") -> None:
    print(f"[{'OK' if condition else 'FALHA'}] {label}" + (f" — {detail}" if detail else ""))
    if not condition:
        raise SystemExit(1)


def main() -> None:
    for attempt in range(20):
        try:
            httpx.get(f"{BASE}/api/health", timeout=2)
            break
        except httpx.HTTPError:
            time.sleep(0.5)
    else:
        raise SystemExit("Servidor não respondeu")

    client = httpx.Client(base_url=BASE, timeout=30, follow_redirects=False)
    health = client.get("/api/health").json()
    check(health["database"] == "ok", "healthcheck MySQL")

    index = client.get("/")
    check(index.status_code == 200 and "PROJETO" in index.text, "SPA entregue")
    js = client.get("/static/js/app.js")
    check(js.status_code == 200 and "enterApplication" in js.text, "JavaScript estático")

    csrf = client.cookies.get("nina_csrf")
    check(bool(csrf), "cookie CSRF emitido")
    headers = {"X-CSRF-Token": csrf}

    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    password = "Senha12345"
    registered = client.post(
        "/api/auth/register",
        json={"email": email, "password": password},
        headers=headers,
    )
    check(registered.status_code == 201, "cadastro", registered.text[:200])

    # Email verification no longer required - login directly
    login = client.post(
        "/api/auth/login", json={"email": email, "password": password}, headers=headers
    )
    check(login.status_code == 200, "login", login.text[:200])
    check(bool(client.cookies.get("nina_session")), "cookie de sessão")
    user = login.json()["user"]
    check(user["onboarding_completed"] is False, "onboarding pendente")

    blocked = client.post("/api/chat", json={"content": "oi"}, headers=headers)
    check(blocked.status_code == 403, "chat protegido antes do onboarding")

    onboard = client.post(
        "/api/onboarding/complete",
        json={"assistant_name": "Solaris"},
        headers=headers,
    )
    check(onboard.status_code == 200, "nome da IA escolhido")

    conversation = client.post(
        "/api/conversations", json={"title": "Smoke"}, headers=headers
    )
    check(conversation.status_code == 201, "criar conversa")

    memory = client.post(
        "/api/memories",
        json={"title": "Pref", "content": "Gosta de respostas curtas", "importance": 7},
        headers=headers,
    )
    check(memory.status_code == 201, "criar memória")
    check(len(client.get("/api/memories").json()["memories"]) == 1, "listar memórias")

    upload = client.post(
        "/api/files/upload",
        files={"file": ("teste.py", b"print(1)\n", "text/x-python")},
        headers=headers,
    )
    check(upload.status_code == 201, "upload de arquivo")
    download = client.get(f"/api/files/{upload.json()['id']}/download")
    check(download.content == b"print(1)\n", "download do arquivo")

    models = client.get("/api/models").json()
    check(bool(models["models"]), "listagem de modelos", f"fonte={models['source']}")

    chat = client.post(
        "/api/chat",
        json={"content": "Olá, tudo bem?", "conversation_id": conversation.json()["id"]},
        headers=headers,
    )
    if chat.status_code == 503:
        print("[AVISO] Chat retornou 503: OPENROUTER_API_KEY não configurada (esperado).")
    else:
        check(chat.status_code == 200, "chat com OpenRouter", chat.text[:200])

    sessions = client.get("/api/sessions").json()
    check(len(sessions) >= 1 and sessions[0]["is_current"], "sessões ativas")

    logout = client.post("/api/auth/logout", json={}, headers=headers)
    check(logout.status_code == 200, "logout")
    check(client.get("/api/auth/me").status_code == 401, "rota privada após logout")
    print("\nFluxos principais verificados com sucesso.")


if __name__ == "__main__":
    main()
