"""Application configuration loaded and validated from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated runtime settings for the TRACEX AI FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_NAME: str = "TRACEX AI"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    CORS_ORIGINS: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        description="Comma-separated list of allowed frontend origins.",
    )

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""
    SUPABASE_STORAGE_BUCKET: str = "tracex-documents"
    MAX_UPLOAD_SIZE_MB: int = 20
    SIGNED_URL_EXPIRES_SECONDS: int = 300
    PLATFORM_ADMIN_EMAILS: str = ""

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    EXTRACTION_MAX_PAGES: int = 10

    TESSERACT_CMD: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    @field_validator(
        "APP_NAME",
        "APP_ENV",
        "API_V1_PREFIX",
        "LOG_LEVEL",
        "CORS_ORIGINS",
        "SUPABASE_URL",
        "SUPABASE_ANON_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "SUPABASE_JWT_SECRET",
        "SUPABASE_STORAGE_BUCKET",
        "PLATFORM_ADMIN_EMAILS",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "TESSERACT_CMD",
        mode="before",
    )
    @classmethod
    def strip_env_whitespace(cls, value: object) -> object:
        """Strip accidental leading/trailing tabs, spaces, or newlines from env vars."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("API_V1_PREFIX")
    @classmethod
    def normalize_api_prefix(cls, value: str) -> str:
        """Ensure the API prefix starts with a leading slash and has no trailing slash."""
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            cleaned = f"/{cleaned}"
        return cleaned.rstrip("/") or "/api/v1"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list without trailing slashes."""
        return [origin.strip().rstrip("/") for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_supabase_configured(self) -> bool:
        """Return True only if non-placeholder Supabase URL and keys are provided."""
        return bool(
            self.SUPABASE_URL.strip()
            and not self.SUPABASE_URL.startswith("https://your-project-ref")
            and self.SUPABASE_ANON_KEY.strip()
            and not self.SUPABASE_ANON_KEY.startswith("your-")
        )

    @property
    def is_gemini_configured(self) -> bool:
        """Return True only if a non-placeholder Gemini API key is provided."""
        return bool(
            self.GEMINI_API_KEY.strip()
            and not self.GEMINI_API_KEY.startswith("your-")
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
