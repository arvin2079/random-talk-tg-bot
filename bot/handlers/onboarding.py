"""Signup: sex → province (optional) → name (optional) → bio. Filters default to «both sexes» and «all provinces»."""

from datetime import UTC, datetime

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import NAME_MAX_LEN, SeePref, Sex, User
from bot.keyboards.callbacks import OnboardCb
from bot.keyboards.main import main_menu, name_step_kb, province_kb, sex_kb
from bot.provinces import PROVINCES
from bot.repo.settings import RuntimeSettings
from bot.services.limits import Limits
from bot.services.referral import credit_referral
from bot.services.text import telegram_name, validate_name, validate_text
from bot.states import Onboarding
from bot.views import fa, text_error

router = Router(name="onboarding")


async def _ask_bio(message: Message, rs: RuntimeSettings, *, edit: bool) -> None:
    text = S.ASK_BIO.format(min=fa(await rs.get_int("bio_min_len")), max=fa(await rs.get_int("bio_max_len")))
    if edit:
        await message.edit_text(text)
    else:
        await message.answer(text)


async def _ask_name(message: Message, user: User, *, edit: bool) -> None:
    text = S.ASK_NAME.format(max=fa(NAME_MAX_LEN))
    kb = name_step_kb(
        OnboardCb(action="name", value="skip"),
        OnboardCb(action="name", value="tg"),
        telegram_name(user.first_name, NAME_MAX_LEN),
    )
    if edit:
        await message.edit_text(text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)


def _province_step_kb() -> InlineKeyboardMarkup:
    return province_kb(
        lambda code: OnboardCb(action="prov", value=code),
        extra=[(S.BTN_SKIP_STEP, OnboardCb(action="prov", value="skip"))],
    )


async def start_onboarding(message: Message, state: FSMContext, user: User, rs: RuntimeSettings) -> None:
    await state.clear()
    await message.answer(S.WELCOME)
    if user.sex not in Sex.ALL:
        await state.set_state(Onboarding.sex)
        await message.answer(S.ASK_SEX, reply_markup=sex_kb())
    elif user.province is None:  # e.g. a deleted account signing up again: sex stays locked
        await state.set_state(Onboarding.province)
        await message.answer(S.ASK_PROVINCE, reply_markup=_province_step_kb())
    elif user.display_name is None:
        await state.set_state(Onboarding.name)
        await _ask_name(message, user, edit=False)
    else:
        await state.set_state(Onboarding.bio)
        await _ask_bio(message, rs, edit=False)


@router.callback_query(Onboarding.sex, OnboardCb.filter(F.action == "sex"))
async def on_sex(
    cb: CallbackQuery, callback_data: OnboardCb, state: FSMContext, user: User, rs: RuntimeSettings
) -> None:
    if callback_data.value not in Sex.ALL:
        await cb.answer()
        return
    if user.sex is None:  # a returning user keeps theirs; it can be changed from the profile
        user.sex = callback_data.value
    await state.set_state(Onboarding.province)
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ASK_PROVINCE, reply_markup=_province_step_kb())


@router.callback_query(Onboarding.province, OnboardCb.filter(F.action == "prov"))
async def on_province(
    cb: CallbackQuery, callback_data: OnboardCb, state: FSMContext, user: User, rs: RuntimeSettings
) -> None:
    if callback_data.value != "skip":
        if callback_data.value not in PROVINCES:
            await cb.answer()
            return
        user.province = callback_data.value
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    if user.display_name is None:
        await state.set_state(Onboarding.name)
        await _ask_name(cb.message, user, edit=True)
    else:
        await state.set_state(Onboarding.bio)
        await _ask_bio(cb.message, rs, edit=True)


@router.message(Onboarding.name)
async def on_name(message: Message, state: FSMContext, user: User, rs: RuntimeSettings) -> None:
    name, err = validate_name(message.text, max_len=NAME_MAX_LEN)
    if err:
        await message.answer(text_error(err, max_len=NAME_MAX_LEN))
        return
    user.display_name = name
    await state.set_state(Onboarding.bio)
    await _ask_bio(message, rs, edit=False)


@router.callback_query(Onboarding.name, OnboardCb.filter(F.action == "name"))
async def on_name_skip(
    cb: CallbackQuery, callback_data: OnboardCb, state: FSMContext, user: User, rs: RuntimeSettings
) -> None:
    """«⏭ رد کردن», or «👤 همان اسم تلگرامم» (the name is re-read from the DB, not the button)."""
    if callback_data.value == "tg":
        user.display_name = telegram_name(user.first_name, NAME_MAX_LEN) or user.display_name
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
    await message.answer(S.ONBOARD_DONE, reply_markup=main_menu(user))
    if not (message.from_user and message.from_user.username):
        await message.answer(S.NO_USERNAME_WARN)

    from bot.handlers.play import open_shared_quiz  # local import avoids a cycle

    # Came from a quiz link? Show that quiz right away, ready to start.
    await open_shared_quiz(message, user, session, rs, limits, redis)


@router.callback_query(OnboardCb.filter())
async def stale_onboarding_button(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)
