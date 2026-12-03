"""Cadastro, verificação de e-mail, login, sessões e recuperação de senha."""

from __future__ import annotations

from datetime import timedelta

from fastapi import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.email import password_reset_email, verification_email
from app.core.errors import BadRequest, Conflict, Forbidden, Unauthorized
from app.core.rate_limit import login_limiter
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_password,
)
from app.db.base import utcnow
from app.models.user import AIConfiguration, EmailToken, Session as SessionModel
from app.models.user import User, UserSettings
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)


def _create_email_token(db: Session, user: User, purpose: str) -> str:
    # Invalida tokens anteriores do mesmo tipo antes de emitir outro.
    existing = db.execute(
        select(EmailToken).where(
            EmailToken.user_id == user.id,
            EmailToken.purpose == purpose,
            EmailToken.consumed_at.is_(None),
        )
    ).scalars()
    for token_row in existing:
        token_row.consumed_at = utcnow()

    raw = generate_token()
    ttl = (
        timedelta(minutes=settings.reset_token_ttl_minutes)
        if purpose == "reset"
        else timedelta(hours=settings.email_token_ttl_hours)
    )
    db.add(
        EmailToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            purpose=purpose,
            expires_at=utcnow() + ttl,
        )
    )
    db.flush()
    return raw


def register(db: Session, payload: RegisterRequest) -> User:
    email = str(payload.email).lower().strip()
    if db.execute(select(User).where(User.email == email)).scalar_one_or_none():
        raise Conflict("Já existe uma conta com este e-mail")

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        email_verified=True,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserSettings(user_id=user.id))
    db.add(AIConfiguration(user_id=user.id, onboarding_completed=False))
    db.commit()
    db.refresh(user)
    return user


def verify_email(db: Session, token: str) -> None:
    row = db.execute(
        select(EmailToken).where(EmailToken.token_hash == hash_token(token))
    ).scalar_one_or_none()
    if row is None or row.purpose != "verify":
        raise BadRequest("Link de verificação inválido")
    if row.consumed_at is not None:
        raise BadRequest("Este link já foi utilizado")
    if row.expires_at <= utcnow():
        raise BadRequest("Este link expirou. Solicite um novo.")

    user = db.get(User, row.user_id)
    if user is None:
        raise BadRequest("Conta não encontrada")
    user.email_verified = True
    row.consumed_at = utcnow()
    db.commit()


def login(
    db: Session,
    payload: LoginRequest,
    *,
    ip: str,
    user_agent: str | None,
    response: Response,
) -> User:
    email = str(payload.email).lower().strip()
    login_limiter.check(email, ip)
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        login_limiter.record_failure(email, ip)
        # Mensagem genérica: não revela se a conta existe.
        raise Unauthorized("E-mail ou senha incorretos")
    if not user.is_active:
        raise Forbidden("Conta desativada")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    raw = generate_token()
    session_row = SessionModel(
        user_id=user.id,
        token_hash=hash_token(raw),
        expires_at=utcnow() + timedelta(days=settings.session_ttl_days),
        last_seen_at=utcnow(),
        user_agent=(user_agent or "")[:512] or None,
        ip_address=ip[:64] or None,
    )
    db.add(session_row)
    user.last_login_at = utcnow()
    db.commit()

    response.set_cookie(
        settings.session_cookie_name,
        raw,
        max_age=settings.session_ttl_days * 86400,
        httponly=True,
        secure=settings.secure_cookie_flag,
        samesite="lax",
        path="/",
    )
    login_limiter.clear(email, ip)
    return user


def logout(db: Session, session_row: SessionModel, response: Response) -> None:
    session_row.revoked_at = utcnow()
    db.commit()
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        secure=settings.secure_cookie_flag,
        samesite="lax",
    )


def request_password_reset(db: Session, email: str) -> str | None:
    normalized = str(email).lower().strip()
    user = db.execute(select(User).where(User.email == normalized)).scalar_one_or_none()
    if user is None:
        # Não revela se a conta existe.
        return None
    raw = _create_email_token(db, user, "reset")
    db.commit()
    return password_reset_email(user.email, raw)


def reset_password(db: Session, payload: ResetPasswordRequest) -> None:
    row = db.execute(
        select(EmailToken).where(EmailToken.token_hash == hash_token(payload.token))
    ).scalar_one_or_none()
    if row is None or row.purpose != "reset":
        raise BadRequest("Link de recuperação inválido")
    if row.consumed_at is not None:
        raise BadRequest("Este link já foi utilizado")
    if row.expires_at <= utcnow():
        raise BadRequest("Este link expirou. Solicite um novo.")
    user = db.get(User, row.user_id)
    if user is None:
        raise BadRequest("Conta não encontrada")

    user.password_hash = hash_password(payload.new_password)
    row.consumed_at = utcnow()
    # Revoga todas as sessões ativas por segurança.
    sessions = db.execute(
        select(SessionModel).where(
            SessionModel.user_id == user.id, SessionModel.revoked_at.is_(None)
        )
    ).scalars()
    for session_row in sessions:
        session_row.revoked_at = utcnow()
    db.commit()


def change_password(db: Session, user: User, payload: ChangePasswordRequest) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        raise BadRequest("Senha atual incorreta")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
