"""Mensagens e requisição de chat."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.file import FileOut


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    conversation_id: int | None = None
    attachment_ids: list[int] = Field(default_factory=list, max_length=10)
    # Autorização explícita para pesquisa na internet nesta mensagem.
    allow_web_search: bool = False

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A mensagem não pode ser vazia")
        return value


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    created_at: datetime
    model_id: str | None = None
    meta_json: dict[str, Any] | None = None
    attachments: list[FileOut] = Field(default_factory=list)


class ChatResponse(BaseModel):
    conversation_id: int
    user_message: MessageOut
    assistant_message: MessageOut
    notes: list[str] = Field(default_factory=list)


class MessageList(BaseModel):
    messages: list[MessageOut]
