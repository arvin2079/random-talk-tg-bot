from typing import Any

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import User
from bot.handlers.onboarding import start_onboarding
from bot.handlers.play import open_shared_quiz, remember_shared_quiz
from bot.keyboards.callbacks import JOIN_CHECK
from bot.keyboards.main import join_gate, main_menu
from bot.middlewares.gates import capture_start_payload
from bot.repo.settings import RuntimeSettings
from bot.services.limits import Limits
from bot.services.links import find_payload, has_payload
from bot.services.membership import MembershipService

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    user: User,
    rs: RuntimeSettings,
    session: AsyncSession,
    limits: Limits,
    redis: Redis,
    **data: Any,
) -> None:
    data.update(user=user, session=session, redis=redis)
    if message.text:
        await capture_start_payload(data, message.text)  # remembers a shared quiz for later
    if not user.is_onboarded:
        await start_onboarding(message, state, user, rs)
        return
    await state.clear()
    await message.answer(S.MAIN_MENU, reply_markup=main_menu(user))
    await open_shared_quiz(message, user, session, rs, limits, redis)


@router.message(F.text.func(has_payload))
async def on_pasted_link(
    message: Message,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
) -> None:
    """The user pasted a quiz/invite link into the bot instead of tapping it."""
    payload = find_payload(message.text) or ""
    if payload.startswith("ref_"):
        await message.answer(S.PASTED_INVITE_LINK)
        return
    if not user.is_onboarded:  # e.g. pasted during the bio step: open it right after signup
        await remember_shared_quiz(redis, user.id, payload[2:])
        await message.answer(S.ONBOARD_FIRST)
        return
    await open_shared_quiz(message, user, session, rs, limits, redis, code=payload[2:])


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(S.HELP)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, user: User) -> None:
    current = await state.get_state()
    if current and current.startswith("Onboarding:"):
        await message.answer(S.ONBOARD_FIRST)
        return
    await state.clear()
    await message.answer(S.CANCELLED, reply_markup=main_menu(user) if user.is_onboarded else None)


@router.callback_query(F.data == JOIN_CHECK)
async def on_join_check(
    cb: CallbackQuery,
    state: FSMContext,
    user: User,
    membership: MembershipService,
    rs: RuntimeSettings,
    session: AsyncSession,
    limits: Limits,
    redis: Redis,
) -> None:
    missing = await membership.missing_chats(user.id, use_cache=False)
    if missing:
        await cb.answer(S.JOIN_STILL_MISSING, show_alert=True)
        if isinstance(cb.message, Message):
            await cb.message.edit_reply_markup(reply_markup=join_gate(missing))
        return
    await cb.answer(S.JOIN_OK)
    if isinstance(cb.message, Message):
        await cb.message.delete()
        if user.is_onboarded:
            await cb.message.answer(S.MAIN_MENU, reply_markup=main_menu(user))
            await open_shared_quiz(cb.message, user, session, rs, limits, redis)
        else:
            await start_onboarding(cb.message, state, user, rs)
