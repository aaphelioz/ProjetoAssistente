"""Memórias de longo prazo."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MemoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    category: str
    importance: int
    access_count: int
    created_at: datetime
    updated_at: datetime


class MemoryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=4000)
    category: str = Field(default="geral", max_length=40)
    importance: int = Field(default=5, ge=1, le=10)

    @field_validator("title", "content", "category")
    @classmethod
    def clean(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Campo obrigatório")
        return value


class MemoryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=4000)
    category: str | None = Field(default=None, max_length=40)
    importance: int | None = Field(default=None, ge=1, le=10)


class MemoryList(BaseModel):
    memories: list[MemoryOut]
