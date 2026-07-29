from __future__ import annotations

import json

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database / queue
    database_url: str = "postgresql+psycopg://resume_optimizer:resume_optimizer@localhost:5432/resume_optimizer"
    redis_url: str = "redis://localhost:6379/0"
    celery_task_always_eager: bool = False

    # Upload limits
    max_upload_bytes: int = 5 * 1024 * 1024
    allowed_upload_types: tuple[str, ...] = (
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

    # JWT
    jwt_secret_key: str = "replace-with-a-32-byte-secret"
    jwt_issuer: str = "ai-resume-optimizer"
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    # Storage
    storage_backend: str = "local"        # "local" | "s3" | "azure"
    storage_local_path: str = "./uploads"
    storage_s3_bucket: str = ""
    storage_azure_container: str = ""

    # CORS — stored as str so pydantic-settings never auto-JSON-parses it;
    # the validator below normalises it to a list.
    cors_origins: str = "http://localhost:8010,http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=[".env.local", ".env"],   # .env.local takes priority
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors(cls, v: object) -> str:
        """
        Accept three formats from .env files:
          1. JSON array:  ["http://a","http://b"]
          2. Comma-separated: http://a,http://b
          3. Already a list (when passed programmatically)
        Always returns a comma-joined str so the field stays type=str.
        """
        if isinstance(v, list):
            return ",".join(v)
        s = str(v).strip()
        if s.startswith("["):
            try:
                parsed = json.loads(s)
                return ",".join(parsed)
            except json.JSONDecodeError:
                pass
        return s

    def get_cors_origins_list(self) -> list[str]:
        """Return CORS origins as a list for use in FastAPI middleware."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @field_validator("jwt_secret_key")
    @classmethod
    def _validate_secret(cls, v: str) -> str:
        placeholder = "replace-with-a-32-byte-secret"
        if v == placeholder:
            import warnings
            warnings.warn(
                "jwt_secret_key is set to the placeholder value. "
                "Set a strong random secret in your .env file before deploying.",
                stacklevel=2,
            )
        if len(v) < 16:
            raise ValueError("jwt_secret_key must be at least 16 characters")
        return v


settings = Settings()
