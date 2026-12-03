"""Preferências da conta, nome da IA e gerenciamento de sessões."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, NotFound
from app.db.base import utcnow
from app.models.memory import Memory
from app.models.user import Session as SessionModel
from app.models.user import User
from app.schemas.settings import AssistantNameUpdate, SettingsUpdate


def settings_view(db: Session, user: User) -> dict:
    config = user.ai_configuration
    prefs = user.user_settings
    count = db.execute(
        select(func.count(Memory.id)).where(Memory.user_id == user.id)
    ).scalar_one()
    return {
        "assistant_name": config.assistant_name if config else None,
        "onboarding_completed": bool(config and config.onboarding_completed),
        "persona_version": config.persona_version if config else "core-v1",
        "model_id": prefs.model_id,
        "code_model_id": prefs.code_model_id,
        "temperature": prefs.temperature,
        "max_tokens": prefs.max_tokens,
        "theme": prefs.theme,
        "language": prefs.language,
        "timezone": prefs.timezone,
        "auto_save_memories": prefs.auto_save_memories,
        "search_provider": prefs.search_provider,
        "personal_context": prefs.personal_context,
        "memory_count": count,
    }


def update_settings(db: Session, user: User, payload: SettingsUpdate) -> dict:
    prefs = user.user_settings
    if payload.model_id is not None:
        model_id = payload.model_id.strip()
        if not model_id or len(model_id) > 160:
            raise BadRequest("Modelo inválido")
        prefs.model_id = model_id
    if payload.code_model_id is not None:
        model_id = payload.code_model_id.strip()
        if model_id and len(model_id) > 160:
            raise BadRequest("Modelo de programação inválido")
        prefs.code_model_id = model_id or None
    if payload.temperature is not None:
        prefs.temperature = float(payload.temperature)
    if payload.max_tokens is not None:
        prefs.max_tokens = int(payload.max_tokens)
    if payload.theme is not None:
        if payload.theme not in {"noir", "obsidian", "wine"}:
            raise BadRequest("Tema não suportado")
        prefs.theme = payload.theme
    if payload.language is not None:
        if payload.language not in {"pt-BR", "en-US", "es-ES"}:
            raise BadRequest("Idioma não suportado")
        prefs.language = payload.language
    if payload.timezone is not None:
        prefs.timezone = payload.timezone[:64]
    if payload.auto_save_memories is not None:
        prefs.auto_save_memories = bool(payload.auto_save_memories)
    if payload.search_provider is not None:
        if payload.search_provider not in {"duckduckgo", "brave", "tavily"}:
            raise BadRequest("Provedor de pesquisa não suportado")
        prefs.search_provider = payload.search_provider
    if payload.personal_context is not None:
        prefs.personal_context = payload.personal_context[:2000] or None
    db.commit()
    db.refresh(user)
    return settings_view(db, user)


def update_assistant_name(db: Session, user: User, payload: AssistantNameUpdate) -> str:
    config = user.ai_configuration
    config.assistant_name = payload.assistant_name
    config.onboarding_completed = True
    db.commit()
    return config.assistant_name


def list_sessions(db: Session, user_id: int, current_id: int) -> list[dict]:
    rows = db.execute(
        select(SessionModel)
        .where(
            SessionModel.user_id == user_id,
            SessionModel.revoked_at.is_(None),
            SessionModel.expires_at > utcnow(),
        )
        .order_by(SessionModel.last_seen_at.desc())
    ).scalars()
    return [
        {
            "id": row.id,
            "created_at": row.created_at,
            "last_seen_at": row.last_seen_at,
            "expires_at": row.expires_at,
            "user_agent": row.user_agent,
            "ip_address": row.ip_address,
            "is_current": row.id == current_id,
        }
        for row in rows
    ]


def revoke_session(db: Session, user_id: int, session_id: int) -> None:
    row = db.execute(
        select(SessionModel).where(
            SessionModel.id == session_id, SessionModel.user_id == user_id
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFound("Sessão não encontrada")
    if row.revoked_at is None:
        row.revoked_at = utcnow()
        db.commit()


def revoke_all_others(db: Session, user_id: int, current_id: int) -> int:
    rows = db.execute(
        select(SessionModel).where(
            SessionModel.user_id == user_id,
            SessionModel.id != current_id,
            SessionModel.revoked_at.is_(None),
        )
    ).scalars()
    count = 0
    for row in rows:
        row.revoked_at = utcnow()
        count += 1
    if count:
        db.commit()
    return count
