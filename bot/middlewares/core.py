import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from aiogram.types import User as TgUser
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot import strings_fa as S
from bot.db.models import User

log = logging.getLogger(__name__)

Handler = Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]]


async def notify(event: TelegramObject, text: str, *, alert: bool = False) -> None:
    if isinstance(event, CallbackQuery):
        await event.answer(text, show_alert=alert)
    elif isinstance(event, Message):
        await event.answer(text)


class PrivateOnlyMiddleware(BaseMiddleware):
    """The bot only talks in private chats; it is admin in required channels/groups and must ignore them."""

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        chat = data.get("event_chat")
        user: TgUser | None = data.get("event_from_user")
        if user is None or user.is_bot:
            return None
        if chat is not None and chat.type != "private":
            return None
        return await handler(event, data)


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self, redis: Redis, rate: int = 8, per_seconds: int = 4) -> None:
        self.redis = redis
        self.rate = rate
        self.per = per_seconds

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        user: TgUser = data["event_from_user"]
        key = f"rl:{user.id}"
        n = await self.redis.incr(key)
        if n == 1:
            await self.redis.expire(key, self.per)
        if n > self.rate:
            if n == self.rate + 1:
                await notify(event, S.SLOW_DOWN)
            elif isinstance(event, CallbackQuery):
                await event.answer()
            return None
        return await handler(event, data)


class DbSessionMiddleware(BaseMiddleware):
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self.sm = sessionmaker

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        async with self.sm() as session:
            data["session"] = session
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise


class UserMiddleware(BaseMiddleware):
    """Loads/creates the DB user, keeps username fresh, blocks banned users."""

    def __init__(self, admin_ids: frozenset[int], redis: Redis) -> None:
        self.admin_ids = admin_ids
        self.redis = redis

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        tg: TgUser = data["event_from_user"]
        session: AsyncSession = data["session"]
        is_new = False

        user = await session.get(User, tg.id)
        if user is None:
            user = User(id=tg.id, username=tg.username, first_name=(tg.first_name or "")[:128])
            session.add(user)
            try:
                await session.flush()
                is_new = True
            except IntegrityError:  # concurrent first updates
                await session.rollback()
                user = await session.get(User, tg.id)
                if user is None:
                    raise

        now = datetime.now(UTC)
        if user.deleted_at is None and (
            user.username != tg.username or user.first_name != (tg.first_name or "")[:128]
        ):
            user.username = tg.username
            user.first_name = (tg.first_name or "")[:128]
        last_seen = user.last_seen_at
        if last_seen is not None and last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=UTC)
        if last_seen is None or now - last_seen > timedelta(minutes=5):
            user.last_seen_at = now
        if user.bot_blocked:
            user.bot_blocked = False

        is_admin = tg.id in self.admin_ids
        if user.is_banned and not is_admin:
            if await self.redis.set(f"bannote:{tg.id}", "1", nx=True, ex=86400):
                await notify(event, S.BANNED, alert=True)
            elif isinstance(event, CallbackQuery):
                await event.answer()
            return None

        data["user"] = user
        data["is_new_user"] = is_new
        data["is_admin"] = is_admin
        return await handler(event, data)
