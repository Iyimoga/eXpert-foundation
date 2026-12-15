from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = Field(default="eXpert", min_length=1, max_length=100)
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^/")
    allowed_dashboard_origins: str = "http://localhost:3000"
    llm_provider: Literal["mock", "openai", "openrouter"] = "mock"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = Field(default=30, gt=0, le=120)
    llm_max_output_tokens: int = Field(default=500, ge=1, le=4096)
    support_email_timeout_seconds: float = Field(default=10, gt=0, le=30)
    embedding_provider: str = Field(default="local", min_length=1)
    embedding_model: str = Field(default="sentence-transformers/all-MiniLM-L6-v2", min_length=1)
    embedding_dimensions: int = Field(default=384, ge=1, le=16384)
    max_upload_mb: int = Field(default=10, ge=1, le=100)
    max_crawl_pages: int = Field(default=100, ge=1, le=1000)
    rate_limit_per_minute: int = Field(default=20, ge=1, le=10000)
    support_email_provider: Literal["disabled", "resend"] = "disabled"
    support_email_api_key: str = ""
    support_email_from: str = ""
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_jwks_url: str = ""
    database_url: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    @model_validator(mode="after")
    def validate_live_llm_configuration(self) -> "Settings":
        if self.llm_provider != "mock" and not self.llm_api_key:
            raise ValueError("LLM_API_KEY is required when LLM_PROVIDER is not mock")
        if self.llm_provider != "mock" and not self.llm_model:
            raise ValueError("LLM_MODEL is required when LLM_PROVIDER is not mock")
        if self.support_email_provider != "disabled":
            if not self.support_email_api_key:
                raise ValueError("SUPPORT_EMAIL_API_KEY is required when support email is enabled")
            if not self.support_email_from:
                raise ValueError("SUPPORT_EMAIL_FROM is required when support email is enabled")
        oidc_values = (self.oidc_issuer, self.oidc_audience, self.oidc_jwks_url)
        if any(oidc_values) and not all(oidc_values):
            raise ValueError("OIDC_ISSUER, OIDC_AUDIENCE, and OIDC_JWKS_URL must be configured together")
        return self

    @property
    def dashboard_origins(self) -> list[str]:
        """Configured dashboard origins, normalized for CORS middleware."""
        return [origin.strip() for origin in self.allowed_dashboard_origins.split(",") if origin.strip()]


settings = Settings()
