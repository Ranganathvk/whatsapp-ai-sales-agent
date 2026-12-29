from __future__ import annotations

from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DRIVER_SCHEME = "postgresql+psycopg://"


class DatabaseSettings(BaseSettings):
    """Postgres settings, read from environment variables or a local `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,  # keep the password out of validation errors
    )

    database_url: SecretStr
    db_connect_timeout_seconds: int = Field(default=5, ge=1)
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=5, ge=0)
    db_pool_timeout_seconds: int = Field(default=10, ge=1)

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: SecretStr) -> SecretStr:
        url = value.get_secret_value()
        for scheme in (_DRIVER_SCHEME, "postgresql://", "postgres://"):
            if url.startswith(scheme):
                return SecretStr(_DRIVER_SCHEME + url.removeprefix(scheme))
        raise ValueError("DATABASE_URL must be a postgresql:// URL")


_DEFAULT_UPLOAD_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB (plan.md Task 7 default)


class UploadSettings(BaseSettings):
    """Local upload directory for knowledge source files (CSV stage 1)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    upload_root: Path = Field(default=Path("uploads"))
    upload_max_bytes: int = Field(default=_DEFAULT_UPLOAD_MAX_BYTES, ge=1)


class AdminSettings(DatabaseSettings, UploadSettings):
    """Admin API: Postgres, uploads, and ingest worker callback settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    ingest_base_url: str = Field(
        default="http://127.0.0.1:8001",
        description="Base URL for the ingest HTTP service (no trailing slash).",
    )
    ingest_internal_token: SecretStr = Field(
        default=SecretStr("dev-ingest-token"),
        description="Shared secret for admin → ingest internal calls.",
    )


class IngestHttpSettings(DatabaseSettings, UploadSettings):
    """Ingest HTTP shell: Postgres, shared upload root, internal auth token."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    ingest_internal_token: SecretStr = Field(
        default=SecretStr("dev-ingest-token"),
        description="Expected value for internal service auth (Task 12).",
    )
