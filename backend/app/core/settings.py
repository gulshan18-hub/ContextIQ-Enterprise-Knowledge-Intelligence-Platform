from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = (
    BACKEND_ROOT.parent
    if (BACKEND_ROOT.parent / "frontend").is_dir()
    else BACKEND_ROOT
)
ROOT_ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ContextIQ API"
    app_env: Literal["development", "test", "production"] = "development"
    api_v1_prefix: str = "/api/v1"
    app_secret_key: SecretStr | None = None
    database_url: str = f"sqlite:///{PROJECT_ROOT.as_posix()}/contextiq.db"
    frontend_origin: str = "http://localhost:5173"
    allow_registration: bool = True
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    max_upload_size_mb: int = Field(default=25, ge=1, le=1024)
    chunk_size: int = Field(default=900, ge=100, le=10000)
    chunk_overlap: int = Field(default=120, ge=0, le=9999)
    retrieval_top_k: int = Field(default=8, ge=1, le=100)
    upload_dir: Path = PROJECT_ROOT / "uploads"
    llm_provider: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    llm_api_base_url: str = "https://api.openai.com/v1"
    embedding_provider: str | None = None
    embedding_api_key: SecretStr | None = None
    embedding_model: str | None = None
    embedding_api_base_url: str = "https://api.openai.com/v1"
    embedding_dimensions: int = Field(default=1536, ge=1, le=10000)

    @model_validator(mode="after")
    def validate_configuration(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        if self.app_env == "production":
            if self.app_secret_key is None or len(self.app_secret_key.get_secret_value()) < 32:
                raise ValueError("APP_SECRET_KEY must contain at least 32 characters in production")
            if self.allow_registration:
                raise ValueError("ALLOW_REGISTRATION must be false in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
