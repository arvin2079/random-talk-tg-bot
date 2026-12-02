"""«One live screen»: when a new main screen (hub, quiz card) is sent, the buttons of the previous one
are removed, so old messages can't be tapped by mistake later."""

import contextlib

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from redis.asyncio import Redis

TTL_SECONDS = 7 * 24 * 3600


def _key(user_id: int) -> str:
    return f"panel:{user_id}"


async def strip_buttons(bot: Bot, chat_id: int, message_id: int) -> None:
    # Already without buttons, deleted, or too old to edit: nothing to do.
    with contextlib.suppress(TelegramBadRequest):
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=message_id, reply_markup=None)


async def forget(redis: Redis, user_id: int) -> None:
    await redis.delete(_key(user_id))


async def replace(redis: Redis, user_id: int, new: Message | None) -> None:
    """Record `new` as the live screen and strip the buttons of the previous one."""
    if new is None or new.bot is None:
        return
    old = await redis.get(_key(user_id))
    if old and str(old).isdigit() and int(old) != new.message_id:
        await strip_buttons(new.bot, new.chat.id, int(old))
    await redis.set(_key(user_id), str(new.message_id), ex=TTL_SECONDS)
