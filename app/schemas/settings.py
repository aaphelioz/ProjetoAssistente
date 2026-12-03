"""Preferências e modelos disponíveis."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assistant_name: str | None
    onboarding_completed: bool
    persona_version: str
    model_id: str
    code_model_id: str | None
    temperature: float
    max_tokens: int
    theme: str
    language: str
    timezone: str
    auto_save_memories: bool
    search_provider: str
    personal_context: str | None
    memory_count: int = 0


class SettingsUpdate(BaseModel):
    model_id: str | None = Field(default=None, max_length=160)
    code_model_id: str | None = Field(default=None, max_length=160)
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=256, le=16384)
    theme: str | None = Field(default=None, max_length=30)
    language: str | None = Field(default=None, max_length=20)
    timezone: str | None = Field(default=None, max_length=64)
    auto_save_memories: bool | None = None
    search_provider: str | None = Field(default=None, max_length=20)
    personal_context: str | None = Field(default=None, max_length=2000)


class AssistantNameUpdate(BaseModel):
    assistant_name: str = Field(min_length=1, max_length=60)


class ModelOut(BaseModel):
    id: str
    name: str
    provider: str
    context_length: int | None = None
    prompt_price: str | None = None
    completion_price: str | None = None
    is_free: bool = False
    capabilities: list[str] = Field(default_factory=list)
    is_recommended: bool = False
    availability: str = "available"
    modality: str = "text"


class ModelList(BaseModel):
    models: list[ModelOut]
    source: str  # "openrouter" | "local"
    warning: str | None = None


class ModelCatalogOut(BaseModel):
    """Catálogo completo com abas."""
    recommended: list[ModelOut]
    all_free: list[ModelOut]
    providers: list[str]
    stats: dict[str, Any] = Field(default_factory=dict)


class ModelSearchParams(BaseModel):
    query: str | None = None
    provider: str | None = None
    tab: str = "all"  # "recommended" | "all"


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: object
    last_seen_at: object
    expires_at: object
    user_agent: str | None
    ip_address: str | None
    is_current: bool = False
