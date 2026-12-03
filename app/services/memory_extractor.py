"""Extração determinística de memórias a partir de uma troca de mensagens.

Executada como etapa do próprio fluxo de chat (não em segundo plano), controlada
pela preferência `auto_save_memories` do usuário.
"""

from __future__ import annotations

import json
import logging
import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.usage import UsageLog
from app.models.user import User
from app.schemas.memory import MemoryCreate
from app.services.memory_service import upsert_memory
from app.services.openrouter_client import openrouter_client

logger = logging.getLogger(__name__)

_SENSITIVE = re.compile(
    r"(senha|password|api[_ -]?key|token|secret|credencial|cart[aã]o|cpf|rg\b)", re.I
)


def _parse_json(raw: str) -> list[dict]:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start, end = cleaned.find("["), cleaned.rfind("]")
    if start == -1 or end <= start:
        return []
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


async def extract_from_exchange(
    db: Session,
    user: User,
    user_message: str,
    assistant_message: str,
    *,
    conversation_id: int,
) -> int:
    if not settings.memory_extraction_enabled:
        return 0
    if not user.user_settings or not user.user_settings.auto_save_memories:
        return 0
    if len(user_message) < 12:
        return 0
    if _SENSITIVE.search(user_message):
        # Não tenta lembrar nada de mensagens que podem conter credenciais.
        return 0

    prompt = f"""Analise a conversa abaixo e extraia APENAS fatos duradouros sobre o usuário.
Retorne um JSON array com no máximo 3 objetos. Formato:
[{{"title":"título curto","content":"fato objetivo","category":"geral|trabalho|estudos|preferencias|projeto","importance":1..10}}]

Regras:
- Inclua apenas informações que o usuário afirmou sobre si, suas preferências ou projetos.
- Não extraia opiniões da assistente, nem conteúdo de perguntas pontuais.
- Não inclua senhas, chaves, tokens ou dados sensíveis.
- Se não houver nada relevante, retorne [].
- Responda somente com o JSON.

USUÁRIO: {user_message[:3000]}
ASSISTENTE: {assistant_message[:1500]}"""

    try:
        result = await openrouter_client.chat_completion(
            model=settings.memory_model_id,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=500,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Extração de memória falhou: %s", exc)
        return 0

    usage = result.get("usage") or {}
    try:
        db.add(
            UsageLog(
                user_id=user.id,
                conversation_id=conversation_id,
                model_id=result.get("model") or settings.memory_model_id,
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
                total_tokens=int(usage.get("total_tokens") or 0),
                is_memory_extraction=True,
            )
        )
    except Exception:  # noqa: BLE001
        logger.exception("Falha ao registrar uso da extração")

    saved = 0
    for item in _parse_json(result.get("content", ""))[:3]:
        try:
            payload = MemoryCreate(
                title=str(item["title"])[:200],
                content=str(item["content"])[:4000],
                category=str(item.get("category", "geral"))[:40],
                importance=min(10, max(1, int(item.get("importance", 5)))),
            )
            if _SENSITIVE.search(payload.content) or _SENSITIVE.search(payload.title):
                continue
            upsert_memory(
                db,
                user.id,
                payload,
                source_conversation_id=conversation_id,
                commit=False,
            )
            saved += 1
        except Exception:  # noqa: BLE001
            logger.exception("Item de memória inválido descartado")
    db.commit()
    return saved
