"""Application configuration management."""

from functools import lru_cache
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "EurW&B"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "change-this-in-production"

    # API
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_HOSTS: list[str] = ["*"]
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Database
    DATABASE_URL: str = "postgresql://eurwb:eurwb_dev_password@localhost:5432/eurwb"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # MinIO / S3
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "eurwb_minio"
    MINIO_SECRET_KEY: str = "eurwb_minio_secret"
    MINIO_SECURE: bool = False
    ARTIFACTS_BUCKET: str = "artifacts"
    MODELS_BUCKET: str = "models"
    REPORTS_BUCKET: str = "reports"

    # Authentication
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    JWT_ALGORITHM: str = "HS256"

    # OIDC (optional)
    OIDC_ENABLED: bool = False
    OIDC_DISCOVERY_URL: Optional[str] = None
    OIDC_CLIENT_ID: Optional[str] = None
    OIDC_CLIENT_SECRET: Optional[str] = None

    # Claude Agent SDK
    ANTHROPIC_API_KEY: Optional[str] = None
    AGENT_MODEL: str = "claude-sonnet-4-20250514"
    AGENT_MAX_TOKENS: int = 4096

    # EU Compliance
    DATA_REGION: str = "eu-central-1"  # Default to EU
    RETENTION_DAYS_DEFAULT: int = 365 * 2  # 2 years default
    GDPR_ENABLED: bool = True

    # Observability
    LOG_LEVEL: str = "INFO"
    OTEL_ENABLED: bool = False
    OTEL_EXPORTER_ENDPOINT: Optional[str] = None

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("ALLOWED_HOSTS", mode="before")
    @classmethod
    def parse_allowed_hosts(cls, v):
        if isinstance(v, str):
            return [host.strip() for host in v.split(",")]
        return v

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
