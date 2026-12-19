"""Application configuration using Pydantic Settings."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _find_env_file() -> str | None:
    candidates = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parents[2] / ".env",
        Path(__file__).resolve().parents[3] / ".env",
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_find_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "DealMind AI"
    APP_ENV: Literal["development", "test", "production"] = "development"
    DEMO_MODE: bool = True

    # Security
    SECRET_KEY: str = Field(default="dev-only-insecure-secret-change-in-production-64-chars-min")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=1440)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=90)

    # Database
    DATABASE_URL: str = Field(
        default_factory=lambda: os.environ.get("DEALMIND_DB_URL")
        or (
            f"sqlite:///{os.environ['DEALMIND_DB']}"
            if os.environ.get("DEALMIND_DB")
            else "sqlite:///./dealmind.db"
        )
    )

    # Networking / CORS
    BACKEND_PORT: int = 8000
    FRONTEND_PORT: int = 3000
    FRONTEND_ORIGIN: str = "http://localhost:3000"

    # Uploads
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = Field(default=10, ge=1, le=100)

    # AI Provider
    AI_PROVIDER: Literal["local", "azure_foundry", "openai_compatible"] = "local"
    EMBEDDING_DIM: int = Field(default=1536, ge=64, le=4096)
    LLM_TIMEOUT_SECONDS: int = Field(default=30, ge=5, le=300)
    LLM_MAX_RETRIES: int = Field(default=2, ge=0, le=5)

    # Azure AI Foundry
    AZURE_AI_FOUNDRY_ENDPOINT: str = ""
    AZURE_AI_FOUNDRY_API_KEY: str = ""
    AZURE_AI_FOUNDRY_API_VERSION: str = "2024-10-21"
    AZURE_CHAT_DEPLOYMENT: str = ""
    AZURE_EMBEDDING_DEPLOYMENT: str = ""
    AZURE_USE_ENTRA_AUTH: bool = False

    # OpenAI-Compatible
    OPENAI_COMPATIBLE_BASE_URL: str = ""
    OPENAI_COMPATIBLE_API_KEY: str = ""
    OPENAI_COMPATIBLE_MODEL: str = ""
    OPENAI_COMPATIBLE_EMBEDDING_MODEL: str = ""

    # Rate limits (per minute)
    RATE_LIMIT_AUTH_PER_MIN: int = Field(default=30, ge=1)
    RATE_LIMIT_UPLOAD_PER_MIN: int = Field(default=20, ge=1)
    RATE_LIMIT_CHAT_PER_MIN: int = Field(default=40, ge=1)

    # Runtime warning accumulator (populated during validation)
    config_warnings: list[str] = Field(default_factory=list, exclude=True)

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def allowed_origins(self) -> list[str]:
        origins = [o.strip() for o in self.FRONTEND_ORIGIN.split(",") if o.strip()]
        if "http://127.0.0.1:3000" not in origins and "http://localhost:3000" in origins:
            origins.append("http://127.0.0.1:3000")
        return origins

    @model_validator(mode="after")
    def _validate_runtime_settings(self) -> "Settings":
        warnings: list[str] = []
        if "change-me" in self.SECRET_KEY or "dev-only" in self.SECRET_KEY:
            if self.APP_ENV == "production":
                raise ValueError("SECRET_KEY must be set to a strong random value in production.")
            warnings.append("Using development SECRET_KEY placeholder; set SECRET_KEY in .env for production.")

        if self.AI_PROVIDER == "azure_foundry":
            missing = []
            if not self.AZURE_AI_FOUNDRY_ENDPOINT:
                missing.append("AZURE_AI_FOUNDRY_ENDPOINT")
            if not self.AZURE_AI_FOUNDRY_API_KEY and not self.AZURE_USE_ENTRA_AUTH:
                missing.append("AZURE_AI_FOUNDRY_API_KEY (or AZURE_USE_ENTRA_AUTH=true)")
            if not self.AZURE_CHAT_DEPLOYMENT:
                missing.append("AZURE_CHAT_DEPLOYMENT")
            if missing:
                warnings.append(
                    f"AI_PROVIDER=azure_foundry missing {', '.join(missing)}; falling back to local deterministic mode."
                )
        elif self.AI_PROVIDER == "openai_compatible":
            missing = []
            if not self.OPENAI_COMPATIBLE_BASE_URL:
                missing.append("OPENAI_COMPATIBLE_BASE_URL")
            if not self.OPENAI_COMPATIBLE_API_KEY:
                missing.append("OPENAI_COMPATIBLE_API_KEY")
            if not self.OPENAI_COMPATIBLE_MODEL:
                missing.append("OPENAI_COMPATIBLE_MODEL")
            if missing:
                warnings.append(
                    f"AI_PROVIDER=openai_compatible missing {', '.join(missing)}; falling back to local deterministic mode."
                )

        self.config_warnings = warnings
        return self


def get_settings() -> Settings:
    return Settings()


settings = get_settings()
