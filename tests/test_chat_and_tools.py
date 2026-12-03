"""Chat persistido, tool calling, autorização de pesquisa e tratamento de erros."""

import json

from fastapi.testclient import TestClient

from app.core.errors import ServiceUnavailable
from app.services import chat_service
from tests.conftest import csrf_headers, register_and_login


def onboard(client: TestClient, email: str) -> None:
    register_and_login(client, email)
    result = client.post(
        "/api/onboarding/complete",
        json={"assistant_name": "Noma"},
        headers=csrf_headers(),
    )
    assert result.status_code == 200


async def fake_completion(**kwargs):
    return {
        "content": "Resposta gerada pelo modelo de teste.",
        "tool_calls": [],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
        "model": kwargs["model"],
    }


def test_chat_persists_and_recovers_history(client: TestClient, monkeypatch):
    monkeypatch.setattr(chat_service.openrouter_client, "chat_completion", fake_completion)
    onboard(client, "chat@example.com")

    response = client.post(
        "/api/chat",
        json={"content": "Explorei padrões de arquitetura hoje"},
        headers=csrf_headers(),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    conversation_id = body["conversation_id"]
    assert body["assistant_message"]["content"] == "Resposta gerada pelo modelo de teste."

    messages = client.get(f"/api/conversations/{conversation_id}/messages").json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[0]["content"] == "Explorei padrões de arquitetura hoje"

    conversations = client.get("/api/conversations").json()["conversations"]
    assert conversations[0]["message_count"] == 2
    assert conversations[0]["title"] == "Explorei padrões de arquitetura hoje"

    client.post("/api/auth/logout", json={}, headers=csrf_headers())
    client.post(
        "/api/auth/login",
        json={"email": "chat@example.com", "password": "Senha12345"},
        headers=csrf_headers(),
    )
    assert client.get(f"/api/conversations/{conversation_id}/messages").json()["messages"] == messages


def test_web_search_requires_authorization(client: TestClient, monkeypatch):
    calls = []

    async def search(query, **kwargs):
        calls.append(query)
        return [{"title": "Fonte", "url": "https://example.com", "snippet": "trecho", "source": "teste"}]

    async def tool_then_answer(**kwargs):
        if len(calls) == 0 and not any(
            message.get("role") == "tool" for message in kwargs["messages"]
        ):
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "web_search",
                            "arguments": json.dumps({"query": "notícias de hoje"}),
                        },
                    }
                ],
                "usage": {},
                "model": kwargs["model"],
            }
        return await fake_completion(**kwargs)

    monkeypatch.setattr(chat_service.openrouter_client, "chat_completion", tool_then_answer)
    monkeypatch.setattr(chat_service, "web_search", search)
    onboard(client, "search@example.com")

    result = client.post(
        "/api/chat",
        json={"content": "Me explique como funciona uma pilha de chamadas", "allow_web_search": False},
        headers=csrf_headers(),
    )
    assert result.status_code == 200
    assert calls == []  # ferramenta externa NÃO executada sem autorização
    assert result.json()["assistant_message"]["meta_json"]["tools_used"] == ["web_search"]


def test_web_search_authorized_returns_sources(client: TestClient, monkeypatch):
    calls = []

    async def search(query, **kwargs):
        calls.append(query)
        return [{"title": "Fonte real", "url": "https://example.org/a", "snippet": "conteúdo", "source": "teste"}]

    async def tool_then_answer(**kwargs):
        if not any(message.get("role") == "tool" for message in kwargs["messages"]):
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_2",
                        "type": "function",
                        "function": {"name": "web_search", "arguments": '{"query":"python 3.15"}'},
                    }
                ],
                "usage": {},
                "model": kwargs["model"],
            }
        return await fake_completion(**kwargs)

    monkeypatch.setattr(chat_service.openrouter_client, "chat_completion", tool_then_answer)
    monkeypatch.setattr(chat_service, "web_search", search)
    onboard(client, "search2@example.com")

    result = client.post(
        "/api/chat",
        json={"content": "Quais as novidades?", "allow_web_search": True},
        headers=csrf_headers(),
    )
    assert result.status_code == 200
    assert calls == ["python 3.15"]
    meta = result.json()["assistant_message"]["meta_json"]
    assert meta["sources"][0]["url"] == "https://example.org/a"


def test_provider_failure_does_not_persist_message(client: TestClient, monkeypatch):
    async def broken(**kwargs):
        raise ServiceUnavailable("OpenRouter indisponível para teste")

    monkeypatch.setattr(chat_service.openrouter_client, "chat_completion", broken)
    onboard(client, "erro@example.com")

    response = client.post("/api/chat", json={"content": "Mensagem que falha"}, headers=csrf_headers())
    assert response.status_code == 503
    assert client.get("/api/conversations").json()["conversations"] == []
