import asyncio
import contextlib
import logging

from aiogram import Bot, F
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from redis.asyncio import Redis
from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot import strings_fa as S
from bot.db.models import User
from bot.handlers.admin.common import admin_router, back_kb
from bot.keyboards.callbacks import AdminCb
from bot.states import AdminStates
from bot.views import fa

log = logging.getLogger(__name__)
router = admin_router("admin_broadcast")

_RATE_DELAY = 1 / 25  # stay under Telegram's ~30 msg/s global limit
_LOCK = "broadcast:running"
_tasks: set[asyncio.Task[None]] = set()


def _recipients_filter() -> list[ColumnElement[bool]]:
    return [User.deleted_at.is_(None), User.bot_blocked.is_(False), User.is_banned.is_(False)]


@router.callback_query(AdminCb.filter(F.action == "bc"))
async def cb_bc(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.broadcast)
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.answer(S.ADM_ASK_BROADCAST, reply_markup=back_kb())


@router.message(AdminStates.broadcast)
async def on_bc_message(message: Message, state: FSMContext, session: AsyncSession) -> None:
    n = int(
        (
            await session.execute(select(func.count()).select_from(User).where(*_recipients_filter()))
        ).scalar_one()
    )
    await state.update_data(from_chat=message.chat.id, message_id=message.message_id)
    await state.set_state(AdminStates.broadcast_confirm)
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_CONFIRM, callback_data=AdminCb(action="bcok"))
    b.button(text=S.BTN_CANCEL, callback_data=AdminCb(action="menu"))
    await message.answer(S.ADM_CONFIRM_BROADCAST.format(n=fa(n)), reply_markup=b.as_markup())


@router.callback_query(AdminStates.broadcast_confirm, AdminCb.filter(F.action == "bcok"))
async def cb_bc_ok(
    cb: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    redis: Redis,
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    data = await state.get_data()
    await state.clear()
    if not await redis.set(_LOCK, "1", nx=True, ex=6 * 3600):
        await cb.answer(S.ADM_BROADCAST_RUNNING, show_alert=True)
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ADM_BROADCAST_STARTED)
    task = asyncio.create_task(
        _run(bot, redis, sessionmaker, int(data["from_chat"]), int(data["message_id"]), cb.from_user.id)
    )
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _run(
    bot: Bot,
    redis: Redis,
    sm: async_sessionmaker[AsyncSession],
    from_chat: int,
    message_id: int,
    admin_id: int,
) -> None:
    ok = failed = 0
    last_id = 0
    try:
        while True:
            async with sm() as s:
                ids = list(
                    (
                        await s.execute(
                            select(User.id)
                            .where(User.id > last_id, *_recipients_filter())
                            .order_by(User.id)
                            .limit(500)
                        )
                    ).scalars()
                )
            if not ids:
                break
            last_id = ids[-1]
            blocked: list[int] = []
            for uid in ids:
                for _ in range(2):
                    try:
                        await bot.copy_message(uid, from_chat, message_id)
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
        await redis.delete(_LOCK)
        with contextlib.suppress(TelegramAPIError):
            await bot.send_message(admin_id, S.ADM_BROADCAST_DONE.format(ok=fa(ok), failed=fa(failed)))
