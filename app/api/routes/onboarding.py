"""Configuração inicial: escolha do nome da IA pelo dono da conta."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, DbDep, require_csrf
from app.schemas.user import OnboardingRequest
from app.services.user_service import auth_state, complete_onboarding

router = APIRouter(prefix="/api/onboarding", tags=["configuração inicial"])


@router.get("/status")
async def onboarding_status(user: CurrentUser) -> dict:
    config = user.ai_configuration
    return {
        "onboarding_completed": bool(config and config.onboarding_completed),
        "assistant_name": config.assistant_name if config else None,
    }


@router.post("/complete", dependencies=[Depends(require_csrf)])
async def complete(payload: OnboardingRequest, db: DbDep, user: CurrentUser) -> dict:
    complete_onboarding(db, user, payload)
    return {"user": auth_state(user)}
