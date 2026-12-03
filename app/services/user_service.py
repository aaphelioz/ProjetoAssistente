"""Onboarding, perfil e montagem do estado inicial da aplicação."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.errors import Conflict
from app.models.user import User
from app.schemas.user import OnboardingRequest, UpdateProfileRequest


def complete_onboarding(db: Session, user: User, payload: OnboardingRequest) -> User:
    config = user.ai_configuration
    config.assistant_name = payload.assistant_name
    config.onboarding_completed = True
    if payload.personal_context is not None and user.user_settings is not None:
        user.user_settings.personal_context = payload.personal_context
    db.commit()
    db.refresh(user)
    return user


def update_profile(db: Session, user: User, payload: UpdateProfileRequest) -> User:
    user.display_name = payload.display_name
    db.commit()
    db.refresh(user)
    return user


def auth_state(user: User) -> dict:
    """Estado enviado ao frontend após login/onboarding."""
    config = user.ai_configuration
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "email_verified": user.email_verified,
        "onboarding_completed": bool(config and config.onboarding_completed),
        "assistant_name": config.assistant_name if config else None,
        "persona_version": config.persona_version if config else "core-v1",
        "default_model_id": user.user_settings.model_id if user.user_settings else None,
    }


def require_owned_user(user: User, expected_id: int) -> None:
    """Defesa em profundidade: nunca aceitar ID de usuário vindo do cliente."""
    if user.id != expected_id:
        raise Conflict("Recurso pertence a outra conta")
