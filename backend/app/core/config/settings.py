from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[3]
REPOSITORY_ROOT = BACKEND_ROOT.parent


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class StorageBackend(StrEnum):
    LOCAL = "local"
    S3 = "s3"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SYNORA_",
        env_file=(REPOSITORY_ROOT / ".env", BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Environment = Environment.DEVELOPMENT
    app_name: str = "Synora"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    log_transcripts: bool = False

    database_url: str = "postgresql+psycopg://synora:synora@localhost:5432/synora"
    redis_url: str = "redis://localhost:6379/0"
    test_database_url: str = ""

    secret_key: SecretStr = SecretStr("")
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    cookie_secure: bool = False
    allow_public_registration: bool = False
    login_attempts_per_minute: int = 10
    api_requests_per_minute: int = 600

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3100"]
    )
    max_request_bytes: int = 2 * 1024 * 1024

    storage_backend: StorageBackend = StorageBackend.LOCAL
    storage_root: Path = REPOSITORY_ROOT / "storage"
    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    s3_region: str = "us-east-1"
    s3_access_key_id: SecretStr = SecretStr("")
    s3_secret_access_key: SecretStr = SecretStr("")

    max_upload_bytes: int = 2 * 1024 * 1024 * 1024
    max_media_seconds: int = 4 * 60 * 60
    workspace_quota_bytes: int = 50 * 1024 * 1024 * 1024
    temporary_retention_hours: int = 24
    preview_retention_days: int = 7

    models_root: Path = REPOSITORY_ROOT / "models"
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"
    ffmpeg_timeout_seconds: int = 3600

    kokoro_enabled: bool = True
    whisper_model_size: str = "small"
    whisper_device: str = "auto"
    whisper_compute_type: str = "auto"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    maya_runtime_url: str = ""
    maya_runtime_token: SecretStr = SecretStr("")
    maya_info_cache_seconds: int = 3600
    alignment_runtime_url: str = ""
    alignment_runtime_token: SecretStr = SecretStr("")
    runtime_timeout_seconds: int = 600

    inference_concurrency: int = 1
    celery_task_always_eager: bool = False

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str) and not value.startswith("["):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == Environment.PRODUCTION

    def require_secret_key(self) -> str:
        secret = self.secret_key.get_secret_value()
        if len(secret) < 32:
            raise RuntimeError("SYNORA_SECRET_KEY must be set to at least 32 characters")
        return secret


@lru_cache
def get_settings() -> Settings:
    return Settings()
