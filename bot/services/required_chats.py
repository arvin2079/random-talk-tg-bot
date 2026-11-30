"""Adding/removing the channels & groups users must join (used by the web dashboard)."""

import logging

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import RequiredChat

log = logging.getLogger(__name__)


class ChatError(Exception):
    """code: not_found | not_admin | bad_ref"""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def parse_ref(raw: str) -> int | str:
    t = raw.strip()
    if "t.me/" in t:
        t = "@" + t.rsplit("t.me/", 1)[1].strip("/").split("/")[0].split("?")[0]
    if t.lstrip("-").isdigit():
        return int(t)
    if t.startswith("@") and 5 <= len(t) <= 33 and t[1:].replace("_", "").isalnum():
        return t
    raise ChatError("bad_ref")


async def add_chat(session: AsyncSession, bot: Bot, raw_ref: str) -> tuple[RequiredChat, bool]:
    """Returns (chat, has_invite_link). Bot must be an admin of the chat."""
    ref = parse_ref(raw_ref)
    try:
        chat = await bot.get_chat(ref)
    except TelegramAPIError as e:
        log.warning("add_chat: get_chat(%r) failed: %s", ref, e)
        raise ChatError("not_found") from e
    try:
        me = await bot.me()
        member = await bot.get_chat_member(chat.id, me.id)
    except TelegramAPIError as e:
        log.warning("add_chat: get_chat_member(chat=%s type=%s) failed: %s", chat.id, chat.type, e)
        raise ChatError("not_admin") from e
    log.info(
        "add_chat: ref=%r -> chat=%s type=%s title=%r bot_status=%s",
        ref,
        chat.id,
        chat.type,
        chat.title,
        member.status,
    )
    if member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
        raise ChatError("not_admin")

    link = chat.invite_link or (f"https://t.me/{chat.username}" if chat.username else None)
    if link is None:
        try:
            link = await bot.export_chat_invite_link(chat.id)
        except TelegramAPIError:
            link = None
    title = (chat.title or chat.username or str(chat.id))[:256]
    row = await session.get(RequiredChat, chat.id)
    if row is None:
        row = RequiredChat(chat_id=chat.id, title=title, invite_link=link)
        session.add(row)
    else:
        row.title, row.invite_link = title, link
    await session.flush()
    return row, link is not None


async def reset_membership_cache(redis: Redis) -> None:
    """Make every user be re-checked against the new list (bot reloads the list within 60s)."""
    async for key in redis.scan_iter(match="member_ok:*", count=500):
        await redis.delete(key)
