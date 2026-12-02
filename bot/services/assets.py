"""Sending quiz banners/prizes by their Telegram file id, and keeping an audit copy."""

import logging
from html import escape
from typing import Any

from aiogram import Bot
from aiogram.types import Message

from bot.db.models import QuizAsset

log = logging.getLogger(__name__)


async def send(bot: Bot, chat_id: int, asset: QuizAsset, **kw: Any) -> Message:
    """Send the asset as the same kind of message it was uploaded as (files never leave Telegram)."""
    caption = escape(asset.text) if asset.text else None
    fid = asset.file_id or ""
    if asset.media == "photo":
        return await bot.send_photo(chat_id, fid, caption=caption, **kw)
    if asset.media == "document":
        return await bot.send_document(chat_id, fid, caption=caption, **kw)
    if asset.media == "video":
        return await bot.send_video(chat_id, fid, caption=caption, **kw)
    if asset.media == "audio":
        return await bot.send_audio(chat_id, fid, caption=caption, **kw)
    if asset.media == "voice":
        return await bot.send_voice(chat_id, fid, caption=caption, **kw)
    if asset.media == "video_note":  # round video message: no caption possible
        sent = await bot.send_video_note(chat_id, fid, **kw)
        if caption:
            await bot.send_message(chat_id, caption)
        return sent
    if asset.media == "animation":
        return await bot.send_animation(chat_id, fid, caption=caption, **kw)
    return await bot.send_message(chat_id, escape(asset.text or "—"), **kw)


async def archive(bot: Bot, archive_chat_id: int | None, asset: QuizAsset, note: str) -> None:
    """Copy the asset into the private archive channel (if configured) so it survives anything the
    uploader does later. Failures are logged, never shown to the user."""
    if not archive_chat_id:
        return
    try:
        await bot.send_message(archive_chat_id, note)
        sent = await send(bot, archive_chat_id, asset)
        asset.archive_message_id = sent.message_id
    except Exception:
        log.warning("could not archive asset %s of quiz %s", asset.id, asset.quiz_id, exc_info=True)
