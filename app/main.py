"""Ponto de entrada FastAPI: middlewares, handlers, routers e SPA estática."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.routes import (
    auth,
    conversations,
    files,
    health,
    memories,
    messages,
    onboarding,
    settings as settings_routes,
)
from app.core.config import settings
from app.core.errors import AppError, app_error_handler, validation_error_handler
from app.core.security import new_csrf_token

logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.DEBUG,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description="Assistente conversacional multi-usuário com MySQL e OpenRouter.",
    docs_url="/api/docs" if settings.debug else None,
    redoc_url=None,
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)


@app.middleware("http")
async def csrf_cookie_middleware(request: Request, call_next):
    response = await call_next(request)
    if settings.csrf_cookie_name not in request.cookies:
        response.set_cookie(
            settings.csrf_cookie_name,
            new_csrf_token(),
            httponly=False,  # o frontend precisa ler para o double-submit
            secure=settings.secure_cookie_flag,
            samesite="lax",
            path="/",
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


for router in (
    health.router,
    auth.router,
    onboarding.router,
    conversations.router,
    messages.router,
    memories.router,
    settings_routes.router,
    files.router,
):
    app.include_router(router)

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str):
    """Entrega o SPA em rotas de navegação; nunca mascará erros de API."""
    if full_path.startswith("api/"):
        return JSONResponse(
            status_code=404,
            content={"error": {"code": "not_found", "message": "Endpoint não encontrado"}},
        )
    index = STATIC_DIR / "index.html"
    if not index.exists():
        return JSONResponse(
            status_code=503,
            content={"error": {"code": "frontend_missing", "message": "Interface não publicada"}},
        )
    return FileResponse(index)
