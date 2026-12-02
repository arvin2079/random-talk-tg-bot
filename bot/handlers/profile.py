import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, ReplyKeyboardRemove
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import NAME_MAX_LEN, SeePref, Sex, User
from bot.handlers.menu import profile_text, provinces_label
from bot.keyboards.callbacks import ProfileCb
from bot.keyboards.main import (
    cancel_kb,
    confirm_delete_account_kb,
    main_menu,
    name_step_kb,
    pref_kb,
    profile_incomplete,
    profile_kb,
    profile_sex_kb,
    province_kb,
)
from bot.provinces import PROVINCES, clean_selection
from bot.repo.settings import RuntimeSettings
from bot.repo.users import delete_account
from bot.services import panel
from bot.services.limits import Limits
from bot.services.text import telegram_name, validate_name, validate_text
from bot.states import ProfileEdit
from bot.views import fa, text_error

log = logging.getLogger(__name__)
router = Router(name="profile")


# ---------------------------------------------------------------- text edits (message for others, name)
# The profile message itself turns into the prompt (with «❌ انصراف» back to the profile); after a valid
# answer the prompt loses its buttons and a fresh profile is sent with a confirmation on top.
async def _prompt_in_place(cb: CallbackQuery, state: FSMContext, new_state: State, text: str) -> None:
    await state.set_state(new_state)
    await cb.answer()
    if isinstance(cb.message, Message):
        await state.update_data(prompt_id=cb.message.message_id, complete=False)
        await cb.message.edit_text(text, reply_markup=cancel_kb(ProfileCb(action="back")))


async def _done_show_profile(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
    note: str,
) -> None:
    prompt_id = (await state.get_data()).get("prompt_id")
    await state.clear()
    if isinstance(prompt_id, int) and message.bot is not None:
        await panel.strip_buttons(message.bot, message.chat.id, prompt_id)
    sent = await message.answer(
        f"{note}\n\n" + await profile_text(user, session, rs, limits), reply_markup=profile_kb()
    )
    await panel.replace(redis, user.id, sent)


@router.callback_query(ProfileCb.filter(F.action == "bio"))
async def cb_bio(cb: CallbackQuery, state: FSMContext, rs: RuntimeSettings) -> None:
    lo, hi = await rs.get_int("bio_min_len"), await rs.get_int("bio_max_len")
    await _prompt_in_place(cb, state, ProfileEdit.bio, S.ASK_BIO_EDIT.format(min=fa(lo), max=fa(hi)))


@router.message(ProfileEdit.bio)
async def on_bio(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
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
    user.bio = bio
    await _done_show_profile(message, state, user, session, rs, limits, redis, S.BIO_UPDATED)


async def ask_name(target: Message, state: FSMContext, user: User, *, complete: bool = True) -> None:
    """The name step of «✨ تکمیل پروفایل» (one tap for the Telegram name, or skip)."""
    await state.set_state(ProfileEdit.name)
    await state.update_data(complete=True, prompt_id=None)
    await target.answer(
        S.COMPLETE_PROFILE_NAME.format(max=fa(NAME_MAX_LEN)),
        reply_markup=name_step_kb(
            ProfileCb(action="nameskip"),
            ProfileCb(action="nametg"),
            telegram_name(user.first_name, NAME_MAX_LEN),
        ),
    )


@router.callback_query(ProfileCb.filter(F.action == "nametg"))
async def cb_name_tg(cb: CallbackQuery, state: FSMContext, user: User) -> None:
    name = telegram_name(user.first_name, NAME_MAX_LEN)
    if await state.get_state() == ProfileEdit.name.state:
        await state.clear()
    if not name:
        await cb.answer(S.NOT_FOUND)
        return
    was_incomplete = profile_incomplete(user)
    user.display_name = name
    await cb.answer(S.NAME_UPDATED)
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
        if was_incomplete and not profile_incomplete(user):
            await cb.message.answer(S.COMPLETE_PROFILE_DONE, reply_markup=main_menu(user))


@router.callback_query(ProfileCb.filter(F.action == "name"))
async def cb_name(cb: CallbackQuery, state: FSMContext) -> None:
    await _prompt_in_place(cb, state, ProfileEdit.name, S.ASK_NAME_EDIT.format(max=fa(NAME_MAX_LEN)))


@router.message(ProfileEdit.name)
async def on_name(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
) -> None:
    name, err = validate_name(message.text, max_len=NAME_MAX_LEN)
    if err:
        await message.answer(text_error(err, max_len=NAME_MAX_LEN))
        return
    was_incomplete = profile_incomplete(user)
    user.display_name = name
    if not (await state.get_data()).get("complete"):
        await _done_show_profile(message, state, user, session, rs, limits, redis, S.NAME_UPDATED)
        if was_incomplete and not profile_incomplete(user):
            await message.answer(S.COMPLETE_PROFILE_DONE, reply_markup=main_menu(user))  # drops the button
        return
    await state.clear()
    if was_incomplete and not profile_incomplete(user):
        await message.answer(S.COMPLETE_PROFILE_DONE, reply_markup=main_menu(user))  # drops the button
    else:
        await message.answer(S.NAME_UPDATED)


@router.callback_query(ProfileCb.filter(F.action == "nameskip"))
async def cb_name_skip(cb: CallbackQuery, state: FSMContext) -> None:
    if await state.get_state() == ProfileEdit.name.state:
        await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)


@router.callback_query(ProfileCb.filter(F.action == "sex"))
async def cb_sex(cb: CallbackQuery, user: User) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ASK_SEX_EDIT, reply_markup=profile_sex_kb(user.sex))


@router.callback_query(ProfileCb.filter(F.action == "setsex"))
async def cb_set_sex(
    cb: CallbackQuery,
    callback_data: ProfileCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    if callback_data.value in Sex.ALL and callback_data.value != user.sex:
        log.info("user %s changed sex %s -> %s", user.id, user.sex, callback_data.value)  # audit trail
        user.sex = callback_data.value
        await session.flush()
    await cb.answer(S.SEX_UPDATED)
    if isinstance(cb.message, Message):
        await cb.message.edit_text(await profile_text(user, session, rs, limits), reply_markup=profile_kb())


@router.callback_query(ProfileCb.filter(F.action == "pref"))
async def cb_pref(cb: CallbackQuery) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ASK_PREF, reply_markup=pref_kb(ProfileCb))


@router.callback_query(ProfileCb.filter(F.action == "setpref"))
async def cb_setpref(
    cb: CallbackQuery,
    callback_data: ProfileCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    if callback_data.value in SeePref.ALL:
        user.see_pref = callback_data.value
        await session.flush()
    await cb.answer(S.PREF_UPDATED)
    if isinstance(cb.message, Message):
        await cb.message.edit_text(await profile_text(user, session, rs, limits), reply_markup=profile_kb())


@router.callback_query(ProfileCb.filter(F.action == "back"))
async def cb_back(
    cb: CallbackQuery,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    """Back to the profile view; also «❌ انصراف» of a text prompt (ends that edit)."""
    if (await state.get_state() or "").startswith("ProfileEdit:"):
        await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(await profile_text(user, session, rs, limits), reply_markup=profile_kb())


@router.message(Command("delete"))
async def cmd_delete(message: Message) -> None:
    await message.answer(S.CONFIRM_DELETE_ACCOUNT, reply_markup=confirm_delete_account_kb())


@router.callback_query(ProfileCb.filter(F.action == "delete"))
async def cb_delete(cb: CallbackQuery) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.CONFIRM_DELETE_ACCOUNT, reply_markup=confirm_delete_account_kb())


@router.callback_query(ProfileCb.filter(F.action == "delok"))
async def cb_delete_ok(cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession) -> None:
    await delete_account(session, user)
    await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ACCOUNT_DELETED)
        await cb.message.answer("👋", reply_markup=ReplyKeyboardRemove())


# ---------------------------------------------------------------- province (own) and province filter
@router.callback_query(ProfileCb.filter(F.action == "prov"))
async def cb_province(cb: CallbackQuery) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(
            S.ASK_PROVINCE_EDIT,
            reply_markup=province_kb(
                lambda code: ProfileCb(action="setprov", value=code),
                extra=[(S.BTN_BACK, ProfileCb(action="back"))],
            ),
        )


@router.callback_query(ProfileCb.filter(F.action == "setprov"))
async def cb_set_province(
    cb: CallbackQuery,
    callback_data: ProfileCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    was_incomplete = profile_incomplete(user)
    if callback_data.value in PROVINCES:
        user.province = callback_data.value
        await session.flush()
    await cb.answer(S.PROVINCE_UPDATED)
    if isinstance(cb.message, Message):
        await cb.message.edit_text(await profile_text(user, session, rs, limits), reply_markup=profile_kb())
        if was_incomplete and not profile_incomplete(user):
            await cb.message.answer(S.COMPLETE_PROFILE_DONE, reply_markup=main_menu(user))  # drops the button


@router.callback_query(ProfileCb.filter(F.action == "cprov"))
async def cb_complete_province(
    cb: CallbackQuery, callback_data: ProfileCb, user: User, session: AsyncSession, state: FSMContext
) -> None:
    """Province picked (or skipped) from the «complete profile» menu button; then the name, if missing."""
    if callback_data.value == "skip":
        await cb.answer()
        if isinstance(cb.message, Message):
            await cb.message.delete()
    elif callback_data.value in PROVINCES:
        user.province = callback_data.value
        await session.flush()
        await cb.answer(S.PROVINCE_UPDATED)
        if isinstance(cb.message, Message):
            await cb.message.edit_text(f"{S.PROVINCE_UPDATED}\n📍 {PROVINCES[user.province]}")
    else:
        await cb.answer()
        return
    if isinstance(cb.message, Message):
        if user.display_name is None:
            await ask_name(cb.message, state, user, complete=True)
        elif not profile_incomplete(user):
            await cb.message.answer(
                S.COMPLETE_PROFILE_DONE, reply_markup=main_menu(user)
            )  # new menu, no button


def _see_provinces_view(user: User) -> tuple[str, InlineKeyboardMarkup]:
    selected = set(clean_selection(user.see_provinces))
    text = S.ASK_SEE_PROVINCES.format(current=provinces_label(sorted(selected)))
    markup = province_kb(
        lambda code: ProfileCb(action="seeprov", value=code),
        selected=selected,
        extra=[
            (S.BTN_ALL_PROVINCES, ProfileCb(action="seeprov", value="all")),
            (S.BTN_DONE, ProfileCb(action="back")),
        ],
    )
    return text, markup


@router.callback_query(ProfileCb.filter(F.action == "seeprov"))
async def cb_see_provinces(
    cb: CallbackQuery, callback_data: ProfileCb, user: User, session: AsyncSession
) -> None:
    """Multi-select: tap a province to toggle it; «all» clears the filter (= every province)."""
    value = callback_data.value
    if value == "all":
        user.see_provinces = None
    elif value in PROVINCES:
        selected = set(clean_selection(user.see_provinces))
        selected ^= {value}
        user.see_provinces = sorted(selected) or None
    if value:
        await session.flush()
        await cb.answer(S.SEE_PROVINCES_UPDATED)
    else:
        await cb.answer()
    if isinstance(cb.message, Message):
        text, markup = _see_provinces_view(user)
        await cb.message.edit_text(text, reply_markup=markup)
