"""Conversas com verificação obrigatória de propriedade."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.models.conversation import Conversation, Message


def list_conversations(db: Session, user_id: int) -> list[dict]:
    rows = db.execute(
        select(
            Conversation,
            func.count(Message.id).label("message_count"),
        )
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.user_id == user_id, Conversation.deleted_at.is_(None))
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc())
    ).all()
    return [
        {
            "id": conversation.id,
            "title": conversation.title,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
            "message_count": count,
        }
        for conversation, count in rows
    ]


def create_conversation(
    db: Session, user_id: int, title: str | None = None, *, commit: bool = True
) -> Conversation:
    conversation = Conversation(
        user_id=user_id,
        title=(title or "Nova conversa")[:200],
    )
    db.add(conversation)
    db.flush()
    if commit:
        db.commit()
        db.refresh(conversation)
    return conversation


def get_conversation(db: Session, user_id: int, conversation_id: int) -> Conversation:
    conversation = db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
            Conversation.deleted_at.is_(None),
        )
    ).scalar_one_or_none()
    if conversation is None:
        raise NotFound("Conversa não encontrada")
    return conversation


def rename_conversation(db: Session, conversation: Conversation, title: str) -> Conversation:
    conversation.title = title[:200]
    db.commit()
    db.refresh(conversation)
    return conversation


def delete_conversation(db: Session, conversation: Conversation) -> None:
    """Exclusão lógica: nenhum dado é descartado definitivamente."""
    from app.db.base import utcnow

    conversation.deleted_at = utcnow()
    db.commit()


def suggest_title(text: str) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) > 48:
        cleaned = cleaned[:45].rstrip() + "..."
    return cleaned or "Nova conversa"
