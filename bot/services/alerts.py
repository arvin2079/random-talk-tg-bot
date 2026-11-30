import logging

from aiogram import Bot
from redis.asyncio import Redis

log = logging.getLogger(__name__)


class Alerter:
    """Sends ops alerts to the admin chat, rate-limited per alert key."""

    def __init__(self, bot: Bot, redis: Redis, chat_id: int | None) -> None:
        self.bot = bot
        self.redis = redis
        self.chat_id = chat_id

    async def alert(self, text: str, *, key: str, every_seconds: int = 3600) -> None:
        log.warning("alert: %s", text)
        if self.chat_id is None:
            return
        try:
            if not await self.redis.set(f"alert:{key}", "1", nx=True, ex=every_seconds):
                return
            await self.bot.send_message(self.chat_id, f"⚠️ {text}"[:4000], parse_mode=None)
        except Exception:  # alerts must never break the caller
            log.exception("failed to send admin alert")
