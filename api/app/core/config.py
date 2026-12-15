"""Environment-driven configuration.

Every tunable lives here: nothing in the scoring engine, renderer or API
hard-codes a weight, TTL or limit. Values come from the environment (see
``.env.example``) and are validated once at import time.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Core ---------------------------------------------------------------
    environment: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"
    secret_key: str = "dev-only-insecure-secret-key-change-me-0123456789"
    project_name: str = "Sigil"
    api_v1_prefix: str = "/api/v1"

    # --- Database -----------------------------------------------------------
    postgres_user: str = "sigil"
    postgres_password: str = "sigil"
    postgres_db: str = "sigil"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    database_url: str | None = None

    # --- Redis ---------------------------------------------------------------
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_url: str | None = None

    # --- GitHub ---------------------------------------------------------------
    github_token: str = ""
    github_oauth_client_id: str = ""
    github_oauth_client_secret: str = ""
    github_oauth_redirect_uri: str = "http://localhost:8000/api/v1/auth/github/callback"
    github_oauth_scopes: str = "read:user"
    github_graphql_url: str = "https://api.github.com/graphql"
    github_rest_url: str = "https://api.github.com"
    github_request_timeout: float = 20.0

    # --- URLs ------------------------------------------------------------------
    public_web_url: str = "http://localhost:3000"
    public_api_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:3000"

    # --- Caching -----------------------------------------------------------------
    scout_cache_ttl_seconds: int = 21_600
    github_cache_ttl_seconds: int = 3_600
    card_cache_max_age: int = 3_600
    card_stale_while_revalidate: int = 86_400

    # --- Rate limiting -------------------------------------------------------------
    rate_limit_per_ip_per_minute: int = 30
    rate_limit_scout_per_ip_per_hour: int = 20
    rate_limit_default_api_key_per_hour: int = 1_000

    # --- Scoring ----------------------------------------------------------------------
    score_weight_drv: float = 0.22
    score_weight_gun: float = 0.20
    score_weight_stl: float = 0.15
    score_weight_hst: float = 0.15
    score_weight_rpt: float = 0.16
    score_weight_cha: float = 0.12
    score_min_population: int = 50

    # --- Observability ------------------------------------------------------------------
    sentry_dsn: str = ""

    @field_validator("log_level")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sqlalchemy_url(self) -> str:
        """Async URL used by the application."""
        if self.database_url:
            return self.database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def alembic_url(self) -> str:
        """Synchronous URL used by migrations."""
        return self.sqlalchemy_url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def redis_dsn(self) -> str:
        if self.redis_url:
            return self.redis_url
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def oauth_scope_list(self) -> list[str]:
        return [s.strip() for s in self.github_oauth_scopes.split(",") if s.strip()]

    @property
    def stat_weights(self) -> dict[str, float]:
        """Raw configured weights, keyed by stat code."""
        return {
            "DRV": self.score_weight_drv,
            "GUN": self.score_weight_gun,
            "STL": self.score_weight_stl,
            "HST": self.score_weight_hst,
            "RPT": self.score_weight_rpt,
            "CHA": self.score_weight_cha,
        }

    @property
    def normalised_stat_weights(self) -> dict[str, float]:
        """Weights scaled to sum to 1.0, so operators need not do the arithmetic."""
        raw = self.stat_weights
        total = sum(raw.values())
        if total <= 0:
            n = len(raw)
            return dict.fromkeys(raw, 1.0 / n)
        return {k: v / total for k, v in raw.items()}

    @property
    def oauth_configured(self) -> bool:
        return bool(self.github_oauth_client_id and self.github_oauth_client_secret)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
