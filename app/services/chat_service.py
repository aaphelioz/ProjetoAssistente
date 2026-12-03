"""Fluxo completo de conversação: histórico, memórias, ferramentas e persistência."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ServiceUnavailable
from app.db.base import utcnow
from app.models.conversation import Message
from app.models.file import StoredFile
from app.models.usage import UsageLog
from app.models.user import User
from app.schemas.memory import MemoryCreate, MemoryUpdate
from app.schemas.message import ChatRequest
from app.services.conversation_service import (
    create_conversation,
    get_conversation,
    suggest_title,
)
from app.services.file_service import get_files_by_ids
from app.services.memory_extractor import extract_from_exchange
from app.services.memory_service import (
    format_memories_for_prompt,
    get_memory,
    retrieve_relevant,
    upsert_memory,
)
from app.services.openrouter_client import openrouter_client
from app.services.persona import build_system_prompt
from app.services.tools.authorization import is_web_search_authorized
from app.services.tools.code_tools import (
    tool_analyze_code,
    tool_list_files,
    tool_read_file,
    tool_search_code,
)
from app.services.tools.registry import TOOL_DEFINITIONS
from app.services.tools.web_search import web_search
from app.services.model_router import is_programming_task, select_model_for_task

logger = logging.getLogger(__name__)


def _format_attachments(files: list[StoredFile]) -> str:
    if not files:
        return ""
    parts = ["ARQUIVOS ANEXADOS PELO USUÁRIO NESTA MENSAGEM:"]
    for file in files:
        parts.append(f'- {file.original_name} ({file.mime_type}, {file.size_bytes} bytes)')
        if file.text_excerpt:
            parts.append(f"  Conteúdo (até 20.000 caracteres):\n{file.text_excerpt}")
        else:
            parts.append("  Conteúdo binário: apenas metadados disponíveis.")
    return "\n".join(parts)


def _parse_arguments(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw or "{}")
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, TypeError):
        return {}


async def _execute_tool(
    db: Session,
    user: User,
    name: str,
    arguments: dict[str, Any],
    *,
    web_search_authorized: bool,
    conversation_id: int,
    sources: list[dict[str, Any]],
    tools_used: list[str],
) -> dict[str, Any]:
    tools_used.append(name)
    if name == "web_search":
        if not web_search_authorized:
            return {
                "error": (
                    "O usuário não autorizou pesquisa na internet nesta mensagem. "
                    "Peça permissão antes de pesquisar; não responda como se tivesse pesquisado."
                )
            }
        query = str(arguments.get("query", "")).strip()
        try:
            results = await web_search(
                query, provider=user.user_settings.search_provider if user.user_settings else "duckduckgo"
            )
        except ServiceUnavailable as exc:
            return {"error": str(exc.message)}
        sources.extend(results)
        return {
            "results": [
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("snippet", "")[:400],
                }
                for item in results
            ],
            "instruction": (
                "Cite as fontes no texto com [1], [2] etc. na ordem desta lista. "
                "Diferencie o que veio da busca do seu próprio conhecimento."
            ),
        }

    # --- Ferramentas de Análise de Código ---
    if name == "read_file":
        try:
            return await tool_read_file(db, user, int(arguments.get("file_id")))
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Erro ao ler arquivo: {exc}"}

    if name == "list_user_files":
        try:
            return await tool_list_files(
                db, user, arguments.get("conversation_id")
            )
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Erro ao listar arquivos: {exc}"}

    if name == "analyze_code":
        try:
            return await tool_analyze_code(
                db, user, int(arguments.get("file_id")), str(arguments.get("language", ""))
            )
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Erro ao analisar código: {exc}"}

    if name == "search_code":
        try:
            return await tool_search_code(
                db,
                user,
                str(arguments.get("pattern", "")),
                arguments.get("language"),
                arguments.get("conversation_id"),
            )
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Erro ao buscar no código: {exc}"}

    if not user.user_settings or not user.user_settings.auto_save_memories:
        return {
            "error": "O usuário desativou o salvamento automático de memórias. Não insista."
        }

    if name == "save_memory":
        try:
            payload = MemoryCreate(
                title=str(arguments.get("title", ""))[:200],
                content=str(arguments.get("content", ""))[:4000],
                category=str(arguments.get("category", "geral") or "geral")[:40],
                importance=min(10, max(1, int(arguments.get("importance", 5)))),
            )
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Dados de memória inválidos: {exc}"}
        memory, created = upsert_memory(
            db, user.id, payload, source_conversation_id=conversation_id, commit=False
        )
        return {"ok": True, "memory_id": memory.id, "created": created}

    if name == "update_memory":
        memory_id = arguments.get("memory_id")
        try:
            memory = get_memory(db, user.id, int(memory_id))
        except (TypeError, ValueError):
            return {"error": "ID de memória inválido"}
        except Exception:  # noqa: BLE001 - NotFound
            return {"error": "Memória não encontrada nesta conta"}
        try:
            payload = MemoryUpdate(
                content=str(arguments.get("content", ""))[:4000],
                importance=min(10, max(1, int(arguments.get("importance", memory.importance)))),
            )
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Dados inválidos: {exc}"}
        if payload.content is not None:
            memory.content = payload.content
        if payload.importance is not None:
            memory.importance = payload.importance
        db.flush()
        return {"ok": True, "memory_id": memory.id}

    return {"error": f"Ferramenta desconhecida: {name}"}


async def handle_chat(db: Session, user: User, payload: ChatRequest) -> dict[str, Any]:
    """Persiste a troca completa somente se a resposta for gerada com sucesso."""
    created_conversation = False
    if payload.conversation_id is not None:
        conversation = get_conversation(db, user.id, payload.conversation_id)
    else:
        conversation = create_conversation(
            db, user.id, title=suggest_title(payload.content), commit=False
        )
        created_conversation = True

    files = get_files_by_ids(db, user.id, payload.attachment_ids)
    file_meta = [
        {
            "id": file.id,
            "original_name": file.original_name,
            "mime_type": file.mime_type,
            "size_bytes": file.size_bytes,
        }
        for file in files
    ]
    attachment_text = _format_attachments(files)

    user_message = Message(
        conversation_id=conversation.id,
        user_id=user.id,
        role="user",
        content=payload.content,
        meta_json={"attachments": file_meta} if file_meta else None,
    )
    db.add(user_message)
    db.flush()
    if created_conversation and conversation.title == suggest_title(payload.content):
        conversation.title = suggest_title(payload.content)

    history = list(
        db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation.id,
                Message.user_id == user.id,
            )
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(40)
        ).scalars()
    )

    memories = retrieve_relevant(db, user.id, payload.content)
    system_prompt = build_system_prompt(
        assistant_name=user.ai_configuration.assistant_name or "",
        personal_context=user.user_settings.personal_context if user.user_settings else None,
        memories_text=format_memories_for_prompt(memories),
        current_date=utcnow().strftime("%d/%m/%Y"),
        auto_save_memories=bool(user.user_settings and user.user_settings.auto_save_memories),
    )

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for message in history:
        content = message.content
        if message.id == user_message.id and attachment_text:
            content = f"{content}\n\n{attachment_text}"
        messages.append({"role": message.role, "content": content})

    web_authorized = is_web_search_authorized(
        payload.content, explicit_flag=payload.allow_web_search
    )
    
    # Selecionar modelo apropriado baseado no tipo de tarefa
    task_type = "programming" if is_programming_task(payload.content, file_meta) else "general"
    used_model = select_model_for_task(user, task_type, payload.content, file_meta)
    
    sources: list[dict[str, Any]] = []
    tools_used: list[str] = []
    final_content = ""
    usage: dict[str, Any] = {}
    notes: list[str] = []

    try:
        for _round in range(settings.ai_max_tool_rounds):
            result = await openrouter_client.chat_completion(
                model=used_model,
                messages=messages,
                temperature=user.user_settings.temperature if user.user_settings else 0.7,
                max_tokens=user.user_settings.max_tokens if user.user_settings else 2048,
                tools=TOOL_DEFINITIONS,
            )
            used_model = result.get("model") or used_model
            usage = result.get("usage") or {}
            tool_calls = result.get("tool_calls") or []

            if not tool_calls:
                final_content = (result.get("content") or "").strip()
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": result.get("content") or "",
                    "tool_calls": [
                        {
                            "id": call.get("id"),
                            "type": "function",
                            "function": {
                                "name": call.get("function", {}).get("name"),
                                "arguments": call.get("function", {}).get("arguments", "{}"),
                            },
                        }
                        for call in tool_calls
                    ],
                }
            )
            for call in tool_calls:
                function = call.get("function") or {}
                name = function.get("name") or ""
                arguments = _parse_arguments(function.get("arguments"))
                tool_result = await _execute_tool(
                    db,
                    user,
                    name,
                    arguments,
                    web_search_authorized=web_authorized,
                    conversation_id=conversation.id,
                    sources=sources,
                    tools_used=tools_used,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id"),
                        "content": json.dumps(tool_result, ensure_ascii=False)[:8000],
                    }
                )
        else:
            notes.append("O limite de etapas de ferramentas foi atingido.")
            final_content = final_content or (
                "Não consegui concluir a operação com as ferramentas disponíveis nesta rodada."
            )
    except Exception:
        db.rollback()
        raise

    if not final_content:
        final_content = "Não recebi uma resposta do modelo. Tente novamente."

    meta: dict[str, Any] = {}
    if sources:
        meta["sources"] = sources
    if tools_used:
        meta["tools_used"] = list(dict.fromkeys(tools_used))
    if web_authorized and "web_search" not in tools_used:
        notes.append("A pesquisa estava autorizada, mas o modelo não achou necessário usá-la.")

    assistant_message = Message(
        conversation_id=conversation.id,
        user_id=user.id,
        role="assistant",
        content=final_content,
        model_id=used_model,
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        meta_json=meta or None,
    )
    db.add(assistant_message)
    db.flush()
    db.add(
        UsageLog(
            user_id=user.id,
            conversation_id=conversation.id,
            message_id=assistant_message.id,
            model_id=used_model,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            total_tokens=int(usage.get("total_tokens") or 0),
        )
    )
    conversation.updated_at = utcnow()
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)

    try:
        saved_memories = await extract_from_exchange(
            db,
            user,
            payload.content,
            final_content,
            conversation_id=conversation.id,
        )
        if saved_memories:
            notes.append(f"{saved_memories} memória(s) atualizada(s).")
    except Exception:  # noqa: BLE001
        logger.exception("Extração de memória não interrompeu a resposta")

    return {
        "conversation_id": conversation.id,
        "user_message": user_message,
        "assistant_message": assistant_message,
        "notes": notes,
    }
