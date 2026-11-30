from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import NAME_MAX_LEN, SeePref, User
from bot.handlers.menu import profile_text, provinces_label
from bot.keyboards.callbacks import ProfileCb
from bot.keyboards.main import (
    confirm_delete_account_kb,
    main_menu,
    pref_kb,
    profile_incomplete,
    profile_kb,
    province_kb,
    skip_kb,
)
from bot.provinces import PROVINCES, clean_selection
from bot.repo.settings import RuntimeSettings
from bot.repo.users import delete_account
from bot.services.limits import Limits
from bot.services.text import validate_name, validate_text
from bot.states import ProfileEdit
from bot.views import fa, text_error

router = Router(name="profile")


@router.callback_query(ProfileCb.filter(F.action == "bio"))
async def cb_bio(cb: CallbackQuery, state: FSMContext, rs: RuntimeSettings) -> None:
    await state.set_state(ProfileEdit.bio)
    await cb.answer()
    if isinstance(cb.message, Message):
        lo, hi = await rs.get_int("bio_min_len"), await rs.get_int("bio_max_len")
        await cb.message.answer(S.ASK_BIO_EDIT.format(min=fa(lo), max=fa(hi)))


@router.message(ProfileEdit.bio)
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
    await state.clear()
    await message.answer(S.BIO_UPDATED)


# ---------------------------------------------------------------- optional display name
async def ask_name(target: Message, state: FSMContext, *, complete: bool) -> None:
    """`complete` = asked from the «complete profile» button (offers a skip, ends with the new menu)."""
    await state.set_state(ProfileEdit.name)
    await state.update_data(complete=complete)
    if complete:
        await target.answer(
            S.COMPLETE_PROFILE_NAME.format(max=fa(NAME_MAX_LEN)),
            reply_markup=skip_kb(ProfileCb(action="nameskip")),
        )
    else:
        await target.answer(S.ASK_NAME_EDIT.format(max=fa(NAME_MAX_LEN)))


@router.callback_query(ProfileCb.filter(F.action == "name"))
async def cb_name(cb: CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await ask_name(cb.message, state, complete=False)


@router.message(ProfileEdit.name)
async def on_name(message: Message, state: FSMContext, user: User) -> None:
    name, err = validate_name(message.text, max_len=NAME_MAX_LEN)
    if err:
        await message.answer(text_error(err, max_len=NAME_MAX_LEN))
        return
    was_incomplete = profile_incomplete(user)
    user.display_name = name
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
    cb: CallbackQuery, user: User, session: AsyncSession, rs: RuntimeSettings, limits: Limits
) -> None:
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
            await ask_name(cb.message, state, complete=True)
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
