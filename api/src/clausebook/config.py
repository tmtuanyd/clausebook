"""Settings, read once from environment variables and validated at start-up."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DATABASE_URL = "postgresql://clausebook@127.0.0.1:54342/clausebook"
_LOCAL_SECRET = "local-development"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = LOCAL_DATABASE_URL
    data_dir: Path = Path(__file__).resolve().parents[3] / "data"
    model_cache_dir: Path = Path(__file__).resolve().parents[2] / ".models"

    anthropic_api_key: SecretStr | None = None
    answer_model: str = "claude-opus-5-6"
    answer_effort: Literal["low", "medium", "high"] = "low"
    use_claude_login: bool = Field(
        default=False,
        description="Local development only: call the model through the Claude Code login.",
    )

    questions_per_visitor_per_day: int = 10
    questions_per_address_per_day: int = 30
    daily_budget_usd: float = 3.0
    max_parallel_answers: int = 4
    model_timeout_seconds: float = 90

    max_upload_bytes: int = 4_000_000
    max_upload_pages: int = 60
    max_uploads_per_visitor: int = 3
    max_uploads_total: int = 200
    upload_lifetime_hours: int = 24

    secure_cookies: bool = False
    hash_secret: SecretStr = Field(
        default=SecretStr(_LOCAL_SECRET),
        description="Keyed hash for network addresses, so stored hashes cannot be reversed.",
    )
    trusted_proxy_hops: int = Field(
        default=0,
        description="Proxies in front of the service that append to X-Forwarded-For.",
    )
    mcp_allowed_hosts: list[str] = ["127.0.0.1:*", "localhost:*"]
    log_format: Literal["console", "json"] = "console"

    @model_validator(mode="after")
    def require_a_secret_in_production(self) -> Self:
        """Secure cookies mean a real deployment, where the public default protects nothing."""
        if self.secure_cookies and self.hash_secret.get_secret_value() == _LOCAL_SECRET:
            raise ValueError("HASH_SECRET must be set when SECURE_COOKIES is on")
        return self

    @field_validator("database_url")
    @classmethod
    def drop_unsupported_options(cls, url: str) -> str:
        """Hosted Postgres links often carry a libpq option that asyncpg does not know."""
        parts = urlsplit(url)
        query = [(key, value) for key, value in parse_qsl(parts.query) if key != "channel_binding"]
        return urlunsplit(parts._replace(query=urlencode(query)))


@lru_cache
def get_settings() -> Settings:
    return Settings()
