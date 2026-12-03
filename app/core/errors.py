"""Erros de domínio e handlers HTTP padronizados."""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    message = "Erro interno do servidor"

    def __init__(self, message: str | None = None, *, code: str | None = None, details: Any = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        if code:
            self.code = code
        self.details = details


class BadRequest(AppError):
    status_code = 400
    code = "bad_request"
    message = "Requisição inválida"


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"
    message = "Autenticação necessária"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"
    message = "Acesso negado"


class NotFound(AppError):
    status_code = 404
    code = "not_found"
    message = "Recurso não encontrado"


class Conflict(AppError):
    status_code = 409
    code = "conflict"
    message = "Conflito com recurso existente"


class RateLimited(AppError):
    status_code = 429
    code = "rate_limited"
    message = "Muitas tentativas. Tente novamente mais tarde."


class ServiceUnavailable(AppError):
    status_code = 503
    code = "service_unavailable"
    message = "Serviço externo indisponível"


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    headers = {}
    if exc.status_code == 429:
        headers["Retry-After"] = "60"
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        headers=headers,
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = []
    for item in exc.errors():
        location = [str(part) for part in item.get("loc", []) if part != "body"]
        errors.append(
            {
                "field": ".".join(location) or "body",
                "message": item.get("msg", "Valor inválido"),
            }
        )
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error", "message": "Dados inválidos", "details": errors}},
    )
