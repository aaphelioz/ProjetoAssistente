"""Autenticação: cadastro, verificação, login, logout e recuperação."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.api.deps import CurrentSessionRow, CurrentUser, DbDep, require_csrf
from app.core.config import settings
from app.core.security import new_csrf_token
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    RequestResetRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.services import auth_service
from app.services.user_service import auth_state

router = APIRouter(prefix="/api/auth", tags=["autenticação"])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


@router.post("/register", status_code=201, dependencies=[Depends(require_csrf)])
async def register(payload: RegisterRequest, request: Request, db: DbDep) -> dict:
    user = auth_service.register(db, payload)
    return {
        "message": "Conta criada com sucesso. Você já pode entrar.",
        "email": user.email,
    }


@router.post("/verify-email", dependencies=[Depends(require_csrf)])
async def verify_email(payload: VerifyEmailRequest, db: DbDep) -> MessageResponse:
    auth_service.verify_email(db, payload.token)
    return MessageResponse(message="E-mail confirmado. Você já pode entrar.")


@router.get("/verify-email")
async def verify_email_link(
    db: DbDep, token: str = Query(min_length=10)
) -> RedirectResponse:
    auth_service.verify_email(db, token)
    return RedirectResponse(f"{settings.base_url}/login?verified=1", status_code=303)


@router.post("/login", dependencies=[Depends(require_csrf)])
async def login(payload: LoginRequest, request: Request, db: DbDep, response: Response) -> dict:
    user = auth_service.login(
        db,
        payload,
        ip=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        response=response,
    )
    return {"user": auth_state(user), "csrf_token": new_csrf_token()}


@router.post("/logout", dependencies=[Depends(require_csrf)])
async def logout(db: DbDep, session_row: CurrentSessionRow, response: Response) -> MessageResponse:
    auth_service.logout(db, session_row, response)
    return MessageResponse(message="Sessão encerrada.")


@router.get("/me")
async def me(user: CurrentUser, db: DbDep, request: Request) -> dict:
    return {
        "user": auth_state(user),
        "csrf_token": request.cookies.get(settings.csrf_cookie_name),
    }


@router.post("/request-password-reset", dependencies=[Depends(require_csrf)])
async def request_reset(payload: RequestResetRequest, db: DbDep) -> dict:
    link = auth_service.request_password_reset(db, str(payload.email))
    body = {"message": "Se a conta existir, enviamos um link de recuperação."}
    if link and not settings.is_production:
        body["dev_reset_link"] = link
    return body


@router.post("/reset-password", dependencies=[Depends(require_csrf)])
async def reset_password(payload: ResetPasswordRequest, db: DbDep) -> MessageResponse:
    auth_service.reset_password(db, payload)
    return MessageResponse(message="Senha alterada. Entre novamente.")


@router.post("/change-password", dependencies=[Depends(require_csrf)])
async def change_password(
    payload: ChangePasswordRequest, db: DbDep, user: CurrentUser
) -> MessageResponse:
    auth_service.change_password(db, user, payload)
    return MessageResponse(message="Senha atualizada.")
