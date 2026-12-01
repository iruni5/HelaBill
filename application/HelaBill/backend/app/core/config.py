"""Application settings, read from environment variables / backend/.env (blueprint §10)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
APP_ROOT = BACKEND_DIR.parent  # application/HelaBill


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_version: str = "0.1.0"
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    # Auth
    auth_mode: Literal["supabase", "local"] = "local"
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: SecretStr = SecretStr("")
    supabase_jwks_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    local_jwt_secret: SecretStr = SecretStr("")
    local_jwt_ttl_seconds: int = 3600

    # Database
    database_url: str = "postgresql+asyncpg://helabill:helabill_dev_only@localhost:5433/helabill"
    db_pool_size: int = 5

    # Storage
    storage_backend: Literal["local", "supabase"] = "local"
    storage_bucket: str = "bills"
    local_storage_dir: Path = BACKEND_DIR / "var" / "storage"
    signed_url_ttl_seconds: int = 300

    # AI
    gemini_api_key: SecretStr = SecretStr("")
    gemini_chat_model: str = ""
    gemini_embed_model: str = "gemini-embedding-001"
    gemini_embed_dim: int = 768
    ai_daily_limit_per_user: int = 20
    ai_global_daily_limit: int = 200
    ai_timeout_seconds: float = 30.0

    # Privacy
    account_ref_pepper: SecretStr = SecretStr("")

    # Tariffs
    tariff_dir: Path = APP_ROOT / "data" / "tariffs"
    tariff_allow_draft: bool = False

    # Documents / OCR
    tesseract_cmd: str = ""
    ocr_languages: str = "eng+sin+tam"
    ocr_page_timeout_seconds: int = 60
    max_upload_bytes: int = 10 * 1024 * 1024
    max_pdf_pages: int = 5
    upload_retention_days: int = 90

    # Background jobs
    jobs_enabled: bool = True
    jobs_poll_seconds: float = 2.0

    # Rate limits (per user / IP, in-process token bucket)
    rate_upload_per_hour: int = 10
    rate_calculator_per_minute: int = 60
    rate_search_per_minute: int = 30

    knowledge_min_score: float = Field(
        default=0.012, description="RRF score below which = no answer"
    )

    @model_validator(mode="after")
    def _check_safety(self) -> Settings:
        if self.app_env == "production":
            if self.auth_mode != "supabase":
                raise ValueError("AUTH_MODE=local is only allowed when APP_ENV=development/test")
            if self.tariff_allow_draft:
                raise ValueError("TARIFF_ALLOW_DRAFT must be false in production")
            if not self.account_ref_pepper.get_secret_value():
                raise ValueError("ACCOUNT_REF_PEPPER is required in production")
        if self.auth_mode == "local" and len(self.local_jwt_secret.get_secret_value()) < 32:
            raise ValueError("LOCAL_JWT_SECRET must be at least 32 characters in local auth mode")
        if self.auth_mode == "supabase" and not (self.supabase_jwks_url and self.supabase_url):
            raise ValueError(
                "SUPABASE_URL and SUPABASE_JWKS_URL are required in supabase auth mode"
            )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ai_configured(self) -> bool:
        return bool(self.gemini_api_key.get_secret_value() and self.gemini_chat_model)

    @property
    def embeddings_configured(self) -> bool:
        return bool(self.gemini_api_key.get_secret_value() and self.gemini_embed_model)

    @property
    def pepper(self) -> bytes:
        value = self.account_ref_pepper.get_secret_value() or "development-only-pepper"
        return value.encode("utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
