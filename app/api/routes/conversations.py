"""Histórico de conversas e mensagens (isoladas por conta)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import DbDep, OnboardedUser, require_csrf
from app.schemas.conversation import ConversationCreate, ConversationList, ConversationOut, ConversationRename
from app.schemas.message import MessageList, MessageOut
from app.services import conversation_service

router = APIRouter(prefix="/api/conversations", tags=["conversas"])


@router.get("", response_model=ConversationList)
async def list_conversations(
    db: DbDep, user: OnboardedUser
) -> ConversationList:
    return ConversationList(
        conversations=[ConversationOut(**item) for item in conversation_service.list_conversations(db, user.id)]
    )


@router.post("", status_code=201, response_model=ConversationOut, dependencies=[Depends(require_csrf)])
async def create_conversation(
    payload: ConversationCreate, db: DbDep, user: OnboardedUser
) -> ConversationOut:
    conversation = conversation_service.create_conversation(db, user.id, payload.title)
    return ConversationOut(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=0,
    )


@router.patch("/{conversation_id}", response_model=ConversationOut, dependencies=[Depends(require_csrf)])
async def rename_conversation(
    conversation_id: int,
    payload: ConversationRename,
    db: DbDep,
    user: OnboardedUser,
) -> ConversationOut:
    conversation = conversation_service.get_conversation(db, user.id, conversation_id)
    conversation_service.rename_conversation(db, conversation, payload.title)
    return ConversationOut(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=0,
    )


@router.delete("/{conversation_id}", status_code=204, dependencies=[Depends(require_csrf)])
async def delete_conversation(
    conversation_id: int,
    db: DbDep,
    user: OnboardedUser,
) -> None:
    conversation = conversation_service.get_conversation(db, user.id, conversation_id)
    conversation_service.delete_conversation(db, conversation)


@router.get("/{conversation_id}/messages", response_model=MessageList)
async def list_messages(
    conversation_id: int,
    db: DbDep,
    user: OnboardedUser,
) -> MessageList:
    conversation = conversation_service.get_conversation(db, user.id, conversation_id)
    from sqlalchemy import select

    from app.models.conversation import Message

    rows = db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation.id,
            Message.user_id == user.id,
        )
        .order_by(Message.created_at.asc(), Message.id.asc())
        .limit(500)
    ).scalars()
    return MessageList(messages=[MessageOut.model_validate(row) for row in rows])
