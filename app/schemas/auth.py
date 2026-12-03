"""Requisições e respostas de autenticação."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PasswordMixin(BaseModel):
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        if not any(char.isalpha() for char in value):
            raise ValueError("A senha deve conter ao menos uma letra")
        if not any(char.isdigit() for char in value):
            raise ValueError("A senha deve conter ao menos um número")
        return value


class RegisterRequest(PasswordMixin):
    email: EmailStr
    display_name: str | None = Field(default=None, max_length=80)

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class RequestResetRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(PasswordMixin):
    token: str = Field(min_length=10, max_length=200)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_new_password(cls, value: str) -> str:
        if not any(char.isalpha() for char in value):
            raise ValueError("A senha deve conter ao menos uma letra")
        if not any(char.isdigit() for char in value):
            raise ValueError("A senha deve conter ao menos um número")
        return value


class MessageResponse(BaseModel):
    message: str


class VerificationResponse(BaseModel):
    verified: bool
    message: str
