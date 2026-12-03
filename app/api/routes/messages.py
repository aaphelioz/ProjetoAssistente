"""Envio de mensagens e geração da resposta."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import DbDep, OnboardedUser, require_csrf
from app.schemas.message import ChatRequest, ChatResponse
from app.services.chat_service import handle_chat

router = APIRouter(tags=["mensagens"])


@router.post("/api/chat", response_model=ChatResponse, dependencies=[Depends(require_csrf)])
async def send_message(payload: ChatRequest, db: DbDep, user: OnboardedUser) -> ChatResponse:
    result = await handle_chat(db, user, payload)
    return ChatResponse(**result)
