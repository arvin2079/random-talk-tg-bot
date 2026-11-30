from typing import Annotated, Any

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Config(BaseSettings):
    """Process configuration from environment / .env. Fails fast when something is missing."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: SecretStr
    admin_ids: Annotated[frozenset[int], NoDecode]
    admin_alert_chat_id: int | None = None

    openrouter_api_key: SecretStr
    openrouter_model: str = "anthropic/claude-haiku-5.5"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    database_url: SecretStr
    redis_url: SecretStr

    log_level: str = "INFO"
    timezone: str = "Asia/Tehran"
    heartbeat_file: str = "/tmp/bot-heartbeat"

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, v: Any) -> Any:
        if isinstance(v, str):
            return frozenset(int(p.strip()) for p in v.split(",") if p.strip())
        if isinstance(v, int):
            return frozenset({v})
        return v

    @field_validator("admin_alert_chat_id", mode="before")
    @classmethod
    def _empty_to_none(cls, v: Any) -> Any:
        return None if v in ("", None) else v

    @model_validator(mode="after")
    def _check(self) -> "Config":
        if not self.admin_ids:
            raise ValueError("ADMIN_IDS must contain at least one Telegram user id")
        if self.admin_alert_chat_id is None:
            self.admin_alert_chat_id = min(self.admin_ids)
        return self

    def secrets(self) -> list[str]:
        """Values that must never appear in logs."""
        return [
            self.bot_token.get_secret_value(),
            self.openrouter_api_key.get_secret_value(),
            self.database_url.get_secret_value(),
            self.redis_url.get_secret_value(),
        ]
