from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import SeePref, User
from bot.handlers.menu import profile_text
from bot.keyboards.callbacks import ProfileCb
from bot.keyboards.main import confirm_delete_account_kb, pref_kb, profile_kb
from bot.repo.settings import RuntimeSettings
from bot.repo.users import delete_account
from bot.services.limits import Limits
from bot.services.text import validate_text
from bot.states import ProfileEdit
from bot.views import fa, text_error

router = Router(name="profile")


@router.callback_query(ProfileCb.filter(F.action == "bio"))
async def cb_bio(cb: CallbackQuery, state: FSMContext, rs: RuntimeSettings) -> None:
    await state.set_state(ProfileEdit.bio)
    await cb.answer()
    if isinstance(cb.message, Message):
        lo, hi = await rs.get_int("bio_min_len"), await rs.get_int("bio_max_len")
        await cb.message.answer(S.ASK_BIO.format(min=fa(lo), max=fa(hi)).split("\n", 1)[1])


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


@router.callback_query(ProfileCb.filter(F.action == "pref"))
async def cb_pref(cb: CallbackQuery) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=pref_kb(ProfileCb))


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
