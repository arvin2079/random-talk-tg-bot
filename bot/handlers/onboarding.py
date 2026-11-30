from datetime import UTC, datetime

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import SeePref, Sex, User
from bot.keyboards.callbacks import OnboardCb
from bot.keyboards.main import consent_kb, main_menu, pref_kb, sex_kb
from bot.repo.settings import RuntimeSettings
from bot.services.limits import Limits
from bot.services.referral import credit_referral
from bot.services.text import validate_text
from bot.states import Onboarding
from bot.views import fa, text_error

router = Router(name="onboarding")


async def start_onboarding(message: Message, state: FSMContext, user: User, rs: RuntimeSettings) -> None:
    await state.clear()
    await message.answer(S.WELCOME)
    if user.sex in Sex.ALL:
        await state.set_state(Onboarding.pref)
        await message.answer(S.ASK_PREF, reply_markup=pref_kb())
    else:
        await state.set_state(Onboarding.sex)
        await message.answer(S.ASK_SEX, reply_markup=sex_kb())


@router.callback_query(Onboarding.sex, OnboardCb.filter(F.action == "sex"))
async def on_sex(cb: CallbackQuery, callback_data: OnboardCb, state: FSMContext, user: User) -> None:
    if callback_data.value not in Sex.ALL:
        await cb.answer()
        return
    if user.sex is None:  # set once; only admins can change it later
        user.sex = callback_data.value
    await state.set_state(Onboarding.pref)
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ASK_PREF, reply_markup=pref_kb())


@router.callback_query(Onboarding.pref, OnboardCb.filter(F.action == "pref"))
async def on_pref(
    cb: CallbackQuery, callback_data: OnboardCb, state: FSMContext, user: User, rs: RuntimeSettings
) -> None:
    if callback_data.value not in SeePref.ALL:
        await cb.answer()
        return
    user.see_pref = callback_data.value
    await state.set_state(Onboarding.bio)
    await cb.answer()
    text = S.ASK_BIO.format(min=fa(await rs.get_int("bio_min_len")), max=fa(await rs.get_int("bio_max_len")))
    if isinstance(cb.message, Message):
        await cb.message.edit_text(text)


@router.message(Onboarding.bio)
async def on_bio(message: Message, state: FSMContext, user: User, rs: RuntimeSettings) -> None:
    lo, hi = await rs.get_int("bio_min_len"), await rs.get_int("bio_max_len")
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    bio, err = validate_text(message.text, min_len=lo, max_len=hi, forbid_links=True)
    if err:
        await message.answer(text_error(err, min_len=lo, max_len=hi))
        return
    user.bio = bio
    await state.set_state(Onboarding.consent)
    await message.answer(S.CONSENT, reply_markup=consent_kb())


@router.callback_query(Onboarding.consent, OnboardCb.filter(F.action == "consent"))
async def on_consent(
    cb: CallbackQuery,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    bot: Bot,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
) -> None:
    if user.sex not in Sex.ALL or not user.bio:
        await cb.answer()
        if isinstance(cb.message, Message):
            await start_onboarding(cb.message, state, user, rs)
        return
    user.onboarded_at = datetime.now(UTC)
    user.deleted_at = None
    await credit_referral(session, bot, user, await rs.get_int("referral_bonus_cap"))
    await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
    await bot.send_message(user.id, S.ONBOARD_DONE, reply_markup=main_menu())
    if not cb.from_user.username:
        await bot.send_message(user.id, S.NO_USERNAME_WARN)
    if isinstance(cb.message, Message):
        from bot.handlers.play import open_shared_quiz  # local import avoids a cycle

        await session.flush()
        await open_shared_quiz(cb.message, user, session, rs, limits, redis)


@router.callback_query(OnboardCb.filter())
async def stale_onboarding_button(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)
