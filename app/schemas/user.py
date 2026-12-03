"""Perfil e configuração inicial da IA."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AuthUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str | None
    email_verified: bool
    onboarding_completed: bool
    assistant_name: str | None
    persona_version: str
    default_model_id: str


class UserProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str | None
    email_verified: bool
    created_at: datetime
    last_login_at: datetime | None


class UpdateProfileRequest(BaseModel):
    display_name: str | None = Field(default=None, max_length=80)


class OnboardingRequest(BaseModel):
    assistant_name: str = Field(min_length=1, max_length=60)
    personal_context: str | None = Field(default=None, max_length=2000)

    @field_validator("assistant_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Informe um nome para o assistente")
        return value

    @field_validator("personal_context")
    @classmethod
    def clean_context(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None
