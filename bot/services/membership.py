"""Force-join: checks the user is a member of every required channel/group."""

import logging
import time

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.db.models import RequiredChat
from bot.services.alerts import Alerter

log = logging.getLogger(__name__)

_MEMBER_STATUSES = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}
_OK_CACHE_SECONDS = 300


class MembershipService:
    def __init__(
        self, bot: Bot, redis: Redis, sessionmaker: async_sessionmaker[AsyncSession], alerter: Alerter
    ) -> None:
        self.bot = bot
        self.redis = redis
        self._sm = sessionmaker
        self.alerter = alerter
        self._chats: list[RequiredChat] = []
        self._loaded_at = 0.0

    async def required_chats(self) -> list[RequiredChat]:
        if time.monotonic() - self._loaded_at > 60:
            async with self._sm() as s:
                self._chats = list((await s.execute(select(RequiredChat))).scalars().all())
            self._loaded_at = time.monotonic()
        return self._chats

    async def invalidate(self) -> None:
        self._loaded_at = 0.0
        # Force everyone to be re-checked against the new list.
        async for key in self.redis.scan_iter(match="member_ok:*", count=500):
            await self.redis.delete(key)

    async def missing_chats(self, user_id: int, *, use_cache: bool = True) -> list[RequiredChat]:
        chats = await self.required_chats()
        if not chats:
            return []
        cache_key = f"member_ok:{user_id}"
        if use_cache and await self.redis.exists(cache_key):
            return []

        missing: list[RequiredChat] = []
        for chat in chats:
            try:
                member = await self.bot.get_chat_member(chat.chat_id, user_id)
            except TelegramAPIError as e:
                # Bot was removed / lost admin rights: don't lock every user out; alert admins instead.
                log.warning("membership check failed for chat %s: %s", chat.chat_id, e.__class__.__name__)
                await self.alerter.alert(
                    f"ربات نمی‌تواند عضویت کانال/گروه «{chat.title}» ({chat.chat_id}) را بررسی کند. "
                    "مطمئن شوید ربات در آن ادمین است.",
                    key=f"chatcheck:{chat.chat_id}",
                )
                continue
            is_member = member.status in _MEMBER_STATUSES or (
                member.status == ChatMemberStatus.RESTRICTED and getattr(member, "is_member", False)
            )
            if not is_member:
                missing.append(chat)

        if not missing:
            await self.redis.set(cache_key, "1", ex=_OK_CACHE_SECONDS)
        return missing

    async def check_bot_rights(self) -> None:
        """Periodic: verify the bot is still admin in all required chats."""
        me = await self.bot.me()
        for chat in await self.required_chats():
            try:
                member = await self.bot.get_chat_member(chat.chat_id, me.id)
                ok = member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
            except TelegramAPIError:
                ok = False
            if not ok:
                await self.alerter.alert(
                    f"ربات دیگر در «{chat.title}» ({chat.chat_id}) ادمین نیست؛ بررسی عضویت برای آن غیرفعال است.",
                    key=f"botrights:{chat.chat_id}",
                    every_seconds=6 * 3600,
                )
