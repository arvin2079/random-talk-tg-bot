"""Signup in two short steps: sex → bio. The quiz filter defaults to «both» and can be changed in the profile."""

from datetime import UTC, datetime

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import SeePref, Sex, User
from bot.keyboards.callbacks import OnboardCb
from bot.keyboards.main import main_menu, sex_kb
from bot.repo.settings import RuntimeSettings
from bot.services.limits import Limits
from bot.services.referral import credit_referral
from bot.services.text import validate_text
from bot.states import Onboarding
from bot.views import fa, text_error

router = Router(name="onboarding")


async def _ask_bio(message: Message, rs: RuntimeSettings, *, edit: bool) -> None:
    text = S.ASK_BIO.format(min=fa(await rs.get_int("bio_min_len")), max=fa(await rs.get_int("bio_max_len")))
    if edit:
        await message.edit_text(text)
    else:
        await message.answer(text)


async def start_onboarding(message: Message, state: FSMContext, user: User, rs: RuntimeSettings) -> None:
    await state.clear()
    await message.answer(S.WELCOME)
    if user.sex in Sex.ALL:  # e.g. a deleted account signing up again: sex stays locked
        await state.set_state(Onboarding.bio)
        await _ask_bio(message, rs, edit=False)
    else:
        await state.set_state(Onboarding.sex)
        await message.answer(S.ASK_SEX, reply_markup=sex_kb())


@router.callback_query(Onboarding.sex, OnboardCb.filter(F.action == "sex"))
async def on_sex(
    cb: CallbackQuery, callback_data: OnboardCb, state: FSMContext, user: User, rs: RuntimeSettings
) -> None:
    if callback_data.value not in Sex.ALL:
        await cb.answer()
        return
    if user.sex is None:  # set once; only admins can change it later
        user.sex = callback_data.value
    await state.set_state(Onboarding.bio)
    await cb.answer()
    if isinstance(cb.message, Message):
        await _ask_bio(cb.message, rs, edit=True)


@router.message(Onboarding.bio)
async def on_bio(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    bot: Bot,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
) -> None:
    lo, hi = await rs.get_int("bio_min_len"), await rs.get_int("bio_max_len")
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    bio, err = validate_text(message.text, min_len=lo, max_len=hi, forbid_links=True)
    if err:
        await message.answer(text_error(err, min_len=lo, max_len=hi))
        return
    if user.sex not in Sex.ALL:
        await start_onboarding(message, state, user, rs)
        return

    # Sending the bio = accepting the terms shown in the bio prompt.
    user.bio = bio
    user.see_pref = user.see_pref or SeePref.BOTH  # recommend both until the user picks a filter
    user.onboarded_at = datetime.now(UTC)
    user.deleted_at = None
    await credit_referral(session, bot, user, await rs.get_int("referral_bonus_cap"))
    await state.clear()
    await session.flush()
    await message.answer(S.ONBOARD_DONE, reply_markup=main_menu())
    if not (message.from_user and message.from_user.username):
        await message.answer(S.NO_USERNAME_WARN)

    from bot.handlers.play import open_shared_quiz  # local import avoids a cycle

    # Came from a quiz link? Show that quiz right away, ready to start.
    await open_shared_quiz(message, user, session, rs, limits, redis)


@router.callback_query(OnboardCb.filter())
async def stale_onboarding_button(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)
