"""Dependências compartilhadas: sessão, usuário autenticado, onboarding e CSRF."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import Forbidden, Unauthorized
from app.core.security import hash_token, tokens_equal
from app.db.base import utcnow
from app.db.session import get_db
from app.models.user import Session as SessionModel
from app.models.user import User

DbDep = Annotated[Session, Depends(get_db)]


def _session_token(request: Request) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def get_current_session(request: Request, db: DbDep) -> tuple[User, SessionModel]:
    """Única fonte confiável de identidade: cookie de sessão validado no MySQL."""
    token = _session_token(request)
    if not token:
        raise Unauthorized("Entre na sua conta para continuar")
    row = db.execute(
        select(SessionModel).where(SessionModel.token_hash == hash_token(token))
    ).scalar_one_or_none()
    if row is None or row.revoked_at is not None:
        raise Unauthorized("Sessão inválida. Entre novamente.")
    now = utcnow()
    if row.expires_at <= now:
        raise Unauthorized("Sessão expirada. Entre novamente.")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Conta indisponível.")

    # Renovação deslizante segura.
    if row.expires_at - now < timedelta(hours=settings.session_renew_threshold_hours):
        row.expires_at = now + timedelta(days=settings.session_ttl_days)
    row.last_seen_at = now
    db.commit()
    db.refresh(user)
    return user, row


def get_current_user(
    session_data: Annotated[tuple[User, SessionModel], Depends(get_current_session)]
) -> User:
    return session_data[0]


def get_current_session_row(
    session_data: Annotated[tuple[User, SessionModel], Depends(get_current_session)]
) -> SessionModel:
    return session_data[1]


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentSessionRow = Annotated[SessionModel, Depends(get_current_session_row)]


def require_onboarding(user: CurrentUser) -> User:
    """Bloqueia o chat até que o dono da conta escolha o nome da IA."""
    config = user.ai_configuration
    if config is None or not config.onboarding_completed:
        raise Forbidden("Conclua a configuração inicial antes de usar o chat", code="onboarding_required")
    return user


OnboardedUser = Annotated[User, Depends(require_onboarding)]


def require_csrf(request: Request) -> None:
    """Double-submit cookie em toda requisição que altera estado."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    cookie = request.cookies.get(settings.csrf_cookie_name)
    header = request.headers.get("X-CSRF-Token")
    if not cookie or not header or not tokens_equal(cookie, header):
        raise Forbidden("Token CSRF inválido ou ausente", code="csrf_failed")
