from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "HireLens AI"
    APP_ENV: Literal["development", "test", "production"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:4200", "http://127.0.0.1:4200"]

    # Database
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "hirelens_db"
    POSTGRES_USER: str = "hirelens_user"
    POSTGRES_PASSWORD: str = "change_me_strong_password"
    DATABASE_URL: str = (
        "postgresql+asyncpg://hirelens_user:change_me_strong_password@localhost:5432/hirelens_db"
    )
    SYNC_DATABASE_URL: str = (
        "postgresql+psycopg://hirelens_user:change_me_strong_password@localhost:5432/hirelens_db"
    )

    # Security / JWT
    JWT_SECRET_KEY: str = "dev-only-change-this-secret-key-before-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Storage & ML
    UPLOAD_DIR: str = "backend/uploads"
    MAX_UPLOAD_SIZE_MB: int = 5
    VECTOR_STORE_DIR: str = "backend/vector_store"
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    ML_LAZY_LOAD: bool = True
    ML_CACHE_DIR: str = "ml/models"

    # External Integrations
    EXTERNAL_MODE: Literal["auto", "live", "demo"] = "auto"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""
    ADZUNA_COUNTRY: str = "in"
    JUDGE0_API_URL: str = "https://judge0-ce.p.rapidapi.com"
    JUDGE0_API_KEY: str = ""
    JUDGE0_API_HOST: str = "judge0-ce.p.rapidapi.com"
    YOUTUBE_API_KEY: str = ""
    HF_TOKEN: str = ""

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.APP_ENV == "production":
            if (
                len(self.JWT_SECRET_KEY) < 32
                or "dev-only" in self.JWT_SECRET_KEY
                or "replace_with" in self.JWT_SECRET_KEY
            ):
                raise ValueError("JWT_SECRET_KEY must be a strong 32+ char secret in production.")
            if self.POSTGRES_PASSWORD == "change_me_strong_password":
                raise ValueError("POSTGRES_PASSWORD must not use the placeholder in production.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
