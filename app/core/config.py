"""Configuração central da aplicação, carregada de variáveis de ambiente."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Todas as credenciais e ajustes sensíveis vêm do ambiente/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Aplicação ---
    app_name: str = "ProjetoNina"
    environment: str = "development"
    debug: bool = True
    base_url: str = "http://localhost:8000"
    secret_key: str = "dev-only-change-this-secret-key-please-1234567890"

    # --- MySQL ---
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "nina"
    db_password: str = ""
    db_name: str = "projeto_nina"
    db_test_name: str = "projeto_nina_test"
    db_charset: str = "utf8mb4"
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_echo: bool = False

    # --- OpenRouter ---
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    default_model_id: str = "openai/gpt-4o-mini"
    memory_model_id: str = "openai/gpt-4o-mini"
    ai_request_timeout_seconds: int = 120
    ai_max_tool_rounds: int = 4

    # --- Pesquisa externa ---
    search_provider: str = "duckduckgo"
    search_max_results: int = 5
    search_timeout_seconds: int = 12
    brave_api_key: str = ""
    tavily_api_key: str = ""

    # --- Autenticação ---
    session_cookie_name: str = "nina_session"
    csrf_cookie_name: str = "nina_csrf"
    session_ttl_days: int = 7
    session_renew_threshold_hours: int = 24
    secure_cookies: bool = False
    login_max_attempts: int = 5
    login_window_seconds: int = 300
    login_lockout_seconds: int = 900
    email_token_ttl_hours: int = 24
    reset_token_ttl_minutes: int = 30

    # --- E-mail ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "nina@localhost"
    smtp_use_tls: bool = True
    dev_mailbox_path: str = "dev-mailbox.log"

    # --- Arquivos ---
    upload_dir: str = "uploads"
    max_upload_mb: int = 10

    # --- Memória ---
    memory_extraction_enabled: bool = True
    memory_max_items_in_prompt: int = 8

    @field_validator("environment")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"development", "production", "testing"}:
            raise ValueError("ENVIRONMENT deve ser development, production ou testing")
        return normalized

    @field_validator("search_provider")
    @classmethod
    def normalize_search_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"duckduckgo", "brave", "tavily"}:
            raise ValueError("SEARCH_PROVIDER deve ser duckduckgo, brave ou tavily")
        return normalized

    @model_validator(mode="after")
    def validate_production(self) -> "Settings":
        if self.environment == "production":
            if self.secret_key.startswith("dev-only") or len(self.secret_key) < 32:
                raise ValueError("SECRET_KEY deve ser substituída em produção")
            if not self.openrouter_api_key:
                raise ValueError("OPENROUTER_API_KEY é obrigatória em produção")
            if not self.db_password:
                raise ValueError("DB_PASSWORD é obrigatória em produção")
            if not self.smtp_host:
                raise ValueError("SMTP_HOST é obrigatório em produção (verificação de e-mail)")
            if not self.secure_cookies:
                raise ValueError("SECURE_COOKIES deve ser true em produção (HTTPS)")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_testing(self) -> bool:
        return self.environment == "testing"

    @property
    def secure_cookie_flag(self) -> bool:
        return self.secure_cookies or self.is_production

    def _database_url(self, database: str) -> str:
        from urllib.parse import quote_plus

        user = quote_plus(self.db_user)
        password = quote_plus(self.db_password)
        return (
            f"mysql+pymysql://{user}:{password}@{self.db_host}:{self.db_port}/"
            f"{database}?charset={self.db_charset}"
        )

    @property
    def database_url(self) -> str:
        return self._database_url(self.db_name)

    @property
    def test_database_url(self) -> str:
        return self._database_url(self.db_test_name)

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        if not path.is_absolute():
            path = Path.cwd() / path
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
