"""Configurações pessoais, modelos e sessões."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from app.api.deps import CurrentSessionRow, CurrentUser, DbDep, require_csrf
from app.models.conversation import Conversation, Message
from app.models.usage import UsageLog
from app.schemas.settings import (
    AssistantNameUpdate, ModelList, ModelOut, SessionOut, SettingsOut, SettingsUpdate,
    ModelCatalogOut, ModelSearchParams
)
from app.services.openrouter_client import LOCAL_MODELS, openrouter_client
from app.services.settings_service import (
    list_sessions,
    revoke_all_others,
    revoke_session,
    settings_view,
    update_assistant_name,
    update_settings,
)
from app.services.model_router import PROGRAMMING_MODELS, get_available_models_for_task
from app.services.model_catalog import model_catalog

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["configurações"])


@router.get("/settings", response_model=SettingsOut)
async def get_settings(db: DbDep, user: CurrentUser) -> SettingsOut:
    return SettingsOut(**settings_view(db, user))


@router.patch("/settings", response_model=SettingsOut, dependencies=[Depends(require_csrf)])
async def patch_settings(
    payload: SettingsUpdate, db: DbDep, user: CurrentUser
) -> SettingsOut:
    return SettingsOut(**update_settings(db, user, payload))


@router.patch("/settings/assistant-name", dependencies=[Depends(require_csrf)])
async def patch_assistant_name(
    payload: AssistantNameUpdate, db: DbDep, user: CurrentUser
) -> dict:
    return {"assistant_name": update_assistant_name(db, user, payload)}


@router.get("/models", response_model=ModelList)
async def list_models() -> ModelList:
    try:
        data = await openrouter_client.list_models()
        models = []
        for item in data:
            model_id = str(item.get("id", ""))
            if not model_id:
                continue
            pricing = item.get("pricing") or {}
            prompt = pricing.get("prompt")
            completion = pricing.get("completion")
            models.append(
                ModelOut(
                    id=model_id,
                    name=str(item.get("name") or model_id),
                    provider=model_id.split("/")[0] if "/" in model_id else "outros",
                    context_length=item.get("context_length"),
                    prompt_price=str(prompt) if prompt is not None else None,
                    completion_price=str(completion) if completion is not None else None,
                    is_free=bool(prompt in (None, "0", 0) and completion in (None, "0", 0)),
                )
            )
        if not models:
            raise ValueError("Lista vazia")
        return ModelList(models=models[:400], source="openrouter")
    except Exception as exc:  # noqa: BLE001
        return ModelList(
            models=[ModelOut(**item) for item in LOCAL_MODELS],
            source="local",
            warning="Não foi possível consultar o OpenRouter; exibindo modelos de referência.",
        )


@router.get("/models/programming", response_model=ModelList)
async def list_programming_models() -> ModelList:
    """Retorna modelos recomendados para tarefas de programação."""
    try:
        data = await openrouter_client.list_models()
        available = {item.get("id") for item in data if item.get("id")}
        models = []
        for model_id in PROGRAMMING_MODELS:
            if model_id in available:
                item = next((i for i in data if i.get("id") == model_id), {})
                pricing = item.get("pricing") or {}
                prompt = pricing.get("prompt")
                completion = pricing.get("completion")
                models.append(
                    ModelOut(
                        id=model_id,
                        name=str(item.get("name") or model_id),
                        provider=model_id.split("/")[0] if "/" in model_id else "outros",
                        context_length=item.get("context_length"),
                        prompt_price=str(prompt) if prompt is not None else None,
                        completion_price=str(completion) if completion is not None else None,
                        is_free=bool(prompt in (None, "0", 0) and completion in (None, "0", 0)),
                    )
                )
        if not models:
            raise ValueError("Nenhum modelo de programação disponível")
        return ModelList(models=models, source="openrouter")
    except Exception as exc:  # noqa: BLE001
        # Fallback para modelos locais conhecidos
        local_programming = [
            {"id": m, "name": m.split("/")[-1], "provider": m.split("/")[0]}
            for m in PROGRAMMING_MODELS
        ]
        return ModelList(
            models=[ModelOut(**item) for item in local_programming],
            source="local",
            warning="Não foi possível consultar o OpenRouter; exibindo modelos de referência para programação.",
        )


@router.get("/models/catalog", response_model=ModelCatalogOut)
async def get_model_catalog(
    q: str | None = Query(None, description="Termo de busca"),
    provider: str | None = Query(None, description="Filtrar por provedor"),
    tab: str = Query("all", description="Aba: 'recommended' ou 'all'"),
) -> ModelCatalogOut:
    """Retorna o catálogo completo de modelos gratuitos com abas."""
    try:
        # Atualizar catálogo se necessário
        await model_catalog.refresh()
        
        all_free = model_catalog.get_all_free(search=q, provider=provider)
        recommended = model_catalog.get_recommended()
        providers = model_catalog.get_providers()
        stats = model_catalog.get_stats()
        
        # Filtrar aba recomendada também
        if q:
            q_lower = q.lower()
            recommended = [m for m in recommended if q_lower in m.name.lower() or q_lower in m.id.lower()]
        if provider:
            recommended = [m for m in recommended if m.provider.lower() == provider.lower()]
        
        return ModelCatalogOut(
            recommended=[ModelOut(**m.to_dict()) for m in recommended],
            all_free=[ModelOut(**m.to_dict()) for m in all_free],
            providers=providers,
            stats=stats,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Falha ao obter catálogo: %s", exc)
        # Fallback vazio
        return ModelCatalogOut(
            recommended=[],
            all_free=[],
            providers=[],
            stats={"error": "Catálogo indisponível"},
        )


@router.get("/models/catalog/stats")
async def get_catalog_stats() -> dict[str, Any]:
    """Retorna estatísticas do catálogo."""
    return model_catalog.get_stats()


@router.post("/models/catalog/refresh")
async def refresh_catalog() -> dict[str, Any]:
    """Força atualização do catálogo."""
    await model_catalog.refresh()
    return {"status": "ok", "stats": model_catalog.get_stats()}


@router.get("/usage")
async def get_usage(db: DbDep, user: CurrentUser) -> dict:
    requests, tokens = db.execute(
        select(
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
        ).where(UsageLog.user_id == user.id)
    ).one()
    messages = db.execute(
        select(func.count(Message.id)).where(Message.user_id == user.id)
    ).scalar_one()
    conversations = db.execute(
        select(func.count(Conversation.id)).where(
            Conversation.user_id == user.id, Conversation.deleted_at.is_(None)
        )
    ).scalar_one()
    return {
        "requests": requests,
        "tokens": int(tokens or 0),
        "messages": messages,
        "conversations": conversations,
    }


@router.get("/sessions", response_model=list[SessionOut])
async def get_sessions(db: DbDep, user: CurrentUser, session_row: CurrentSessionRow) -> list[SessionOut]:
    return [SessionOut(**item) for item in list_sessions(db, user.id, session_row.id)]


@router.delete("/sessions/{session_id}", status_code=204, dependencies=[Depends(require_csrf)])
async def remove_session(
    session_id: int, db: DbDep, user: CurrentUser, session_row: CurrentSessionRow
) -> None:
    if session_id == session_row.id:
        return
    revoke_session(db, user.id, session_id)


@router.post("/sessions/revoke-others", dependencies=[Depends(require_csrf)])
async def remove_other_sessions(
    db: DbDep, user: CurrentUser, session_row: CurrentSessionRow
) -> dict:
    count = revoke_all_others(db, user.id, session_row.id)
    return {"revoked": count}
