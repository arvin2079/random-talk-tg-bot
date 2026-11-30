"""Send a text message to every active user, within Telegram's rate limits."""

import asyncio
import json
import logging
import time

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from redis.asyncio import Redis
from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.db.models import User

log = logging.getLogger(__name__)

LOCK_KEY = "broadcast:running"
LAST_KEY = "broadcast:last"
_RATE_DELAY = 1 / 25  # stay under Telegram's ~30 msg/s global limit
MAX_TEXT = 4000


def recipients_filter() -> list[ColumnElement[bool]]:
    return [User.deleted_at.is_(None), User.bot_blocked.is_(False), User.is_banned.is_(False)]


async def count_recipients(session: AsyncSession) -> int:
    stmt = select(func.count()).select_from(User).where(*recipients_filter())
    return int((await session.execute(stmt)).scalar_one())


async def try_start_lock(redis: Redis) -> bool:
    return bool(await redis.set(LOCK_KEY, "1", nx=True, ex=6 * 3600))


async def is_running(redis: Redis) -> bool:
    return bool(await redis.exists(LOCK_KEY))


async def last_result(redis: Redis) -> dict[str, int] | None:
    raw = await redis.get(LAST_KEY)
    return json.loads(raw) if raw else None


async def run_broadcast(bot: Bot, redis: Redis, sm: async_sessionmaker[AsyncSession], text: str) -> None:
    """Caller must hold the lock (try_start_lock). Plain text, no parse mode → no formatting injection."""
    ok = failed = 0
    last_id = 0
    started = int(time.time())
    try:
        while True:
            async with sm() as s:
                stmt = (
                    select(User.id)
                    .where(User.id > last_id, *recipients_filter())
                    .order_by(User.id)
                    .limit(500)
                )
                ids = list((await s.execute(stmt)).scalars())
            if not ids:
                break
            last_id = ids[-1]
            blocked: list[int] = []
            for uid in ids:
                for _ in range(2):
                    try:
                        await bot.send_message(uid, text, parse_mode=None)
                        ok += 1
                        break
                    except TelegramRetryAfter as e:
                        await asyncio.sleep(e.retry_after + 1)
                    except TelegramForbiddenError:
                        blocked.append(uid)
                        failed += 1
                        break
                    except TelegramAPIError:
                        failed += 1
                        break
                await asyncio.sleep(_RATE_DELAY)
            if blocked:
                async with sm() as s, s.begin():
                    await s.execute(update(User).where(User.id.in_(blocked)).values(bot_blocked=True))
    except Exception:
        log.exception("broadcast crashed")
    finally:
        await redis.set(
            LAST_KEY,
            json.dumps({"ok": ok, "failed": failed, "started": started, "finished": int(time.time())}),
        )
        await redis.delete(LOCK_KEY)
        log.info("broadcast finished ok=%d failed=%d", ok, failed)
