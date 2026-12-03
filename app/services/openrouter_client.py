"""Cliente HTTP da API do OpenRouter (chave nunca exposta ao navegador)."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import ServiceUnavailable

logger = logging.getLogger(__name__)


class OpenRouterClient:
    def __init__(self) -> None:
        self._base_url = settings.openrouter_base_url.rstrip("/")

    def _headers(self) -> dict[str, str]:
        if not settings.openrouter_api_key:
            raise ServiceUnavailable(
                "OPENROUTER_API_KEY não configurada no servidor. "
                "Configure a variável no arquivo .env e reinicie a aplicação."
            )
        return {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.base_url,
            "X-Title": settings.app_name,
        }

    async def chat_completion(
        self,
        *,
        model: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        try:
            async with httpx.AsyncClient(
                timeout=settings.ai_request_timeout_seconds
            ) as client:
                response = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            logger.warning("Timeout ao chamar OpenRouter")
            raise ServiceUnavailable("O modelo demorou para responder. Tente novamente.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Erro de conexão com OpenRouter: %s", exc)
            raise ServiceUnavailable("Não foi possível conectar ao OpenRouter.") from exc

        if response.status_code == 401:
            raise ServiceUnavailable("Chave do OpenRouter inválida ou expirada.")
        if response.status_code == 429:
            raise ServiceUnavailable("Limite de requisições do OpenRouter atingido.")
        if response.status_code >= 500:
            raise ServiceUnavailable("OpenRouter temporariamente indisponível.")
        if response.status_code >= 400:
            detail = response.text[:400]
            logger.warning("Erro %s do OpenRouter: %s", response.status_code, detail)
            raise ServiceUnavailable(f"O modelo rejeitou a requisição: {detail}")

        try:
            data = response.json()
            choice = data["choices"][0]
            message = choice["message"]
            return {
                "content": message.get("content") or "",
                "tool_calls": message.get("tool_calls") or [],
                "finish_reason": choice.get("finish_reason"),
                "usage": data.get("usage") or {},
                "model": data.get("model") or model,
            }
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.exception("Resposta inesperada do OpenRouter")
            raise ServiceUnavailable("Resposta inválida do provedor de IA.") from exc

    async def list_models(self) -> list[dict[str, Any]]:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    f"{self._base_url}/models", headers=self._headers()
                )
            response.raise_for_status()
            return response.json().get("data", [])
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha ao listar modelos: %s", exc)
            raise ServiceUnavailable("Não foi possível consultar os modelos do OpenRouter.") from exc


openrouter_client = OpenRouterClient()

# Lista local usada apenas como fallback de UI quando a API de modelos estiver fora.
LOCAL_MODELS = [
    {"id": "openai/gpt-4o-mini", "name": "GPT-4o mini", "provider": "OpenAI", "prompt_price": "0.00000015", "completion_price": "0.0000006"},
    {"id": "openai/gpt-4o", "name": "GPT-4o", "provider": "OpenAI", "prompt_price": "0.0000025", "completion_price": "0.00001"},
    {"id": "anthropic/claude-3.5-haiku", "name": "Claude 3.5 Haiku", "provider": "Anthropic", "prompt_price": "0.0000008", "completion_price": "0.000004"},
    {"id": "google/gemini-2.0-flash-001", "name": "Gemini 2.0 Flash", "provider": "Google", "prompt_price": "0.0000001", "completion_price": "0.0000004"},
    {"id": "deepseek/deepseek-chat", "name": "DeepSeek V3", "provider": "DeepSeek", "prompt_price": "0.00000027", "completion_price": "0.0000011"},
]
