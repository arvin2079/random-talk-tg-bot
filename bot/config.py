from typing import Any

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BaseConfig(BaseSettings):
    """Settings shared by the bot and the web dashboard. Fails fast when something is missing."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: SecretStr
    database_url: SecretStr
    redis_url: SecretStr

    # Telegram chat (e.g. your own user id) that receives ops/security alerts. Optional.
    admin_alert_chat_id: int | None = None

    openrouter_model: str = "typesafe/jev-router"
    log_level: str = "INFO"
    timezone: str = "Asia/Tehran"

    @field_validator("admin_alert_chat_id", mode="before")
    @classmethod
    def _empty_to_none(cls, v: Any) -> Any:
        return None if v in ("", None) else v

    def secrets(self) -> list[str]:
        """Values that must never appear in logs."""
        return [
            self.bot_token.get_secret_value(),
            self.database_url.get_secret_value(),
            self.redis_url.get_secret_value(),
        ]


class Config(BaseConfig):
    """Bot process configuration."""

    openrouter_api_key: SecretStr
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    # Private channel where the bot keeps a copy of every banner/prize (audit). Optional.
    archive_chat_id: int | None = None

    @field_validator("archive_chat_id", mode="before")
    @classmethod
    def _archive_empty_to_none(cls, v: Any) -> Any:
        return None if v in ("", None) else v

    heartbeat_file: str = "/tmp/bot-heartbeat"

    def secrets(self) -> list[str]:
        return [*super().secrets(), self.openrouter_api_key.get_secret_value()]


class DashboardConfig(BaseConfig):
    """Web dashboard configuration."""

    dashboard_username: str
    dashboard_password_hash: SecretStr  # created with: python -m dashboard.passwd
    dashboard_cookie_secure: bool = True  # set false only for plain-HTTP access that isn't localhost
    dashboard_trust_proxy: bool = False  # true when running behind the bundled Caddy reverse proxy
    dashboard_session_hours: int = 8  # absolute session lifetime
    dashboard_idle_minutes: int = 30  # logout after inactivity

    @field_validator("dashboard_username")
    @classmethod
    def _username(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("DASHBOARD_USERNAME must be at least 3 characters")
        return v

    def secrets(self) -> list[str]:
        return [*super().secrets(), self.dashboard_password_hash.get_secret_value()]
