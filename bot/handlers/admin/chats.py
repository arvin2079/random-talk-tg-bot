import logging
from html import escape

from aiogram import Bot, F
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, MessageOriginChannel
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import RequiredChat
from bot.handlers.admin.common import admin_router, back_kb
from bot.keyboards.callbacks import AdminCb
from bot.services.membership import MembershipService
from bot.states import AdminStates

log = logging.getLogger(__name__)
router = admin_router("admin_chats")


async def _render(target: Message, session: AsyncSession, *, edit: bool) -> None:
    chats = (await session.execute(select(RequiredChat))).scalars().all()
    b = InlineKeyboardBuilder()
    for c in chats:
        b.button(text=f"🗑 {c.title}", callback_data=AdminCb(action="chatdel", arg=c.chat_id))
    b.button(text=S.ADM_BTN_ADD_CHAT, callback_data=AdminCb(action="chatadd"))
    b.button(text=S.BTN_BACK, callback_data=AdminCb(action="menu"))
    b.adjust(1)
    text = S.ADM_CHATS if chats else S.ADM_CHATS_EMPTY
    if edit:
        await target.edit_text(text, reply_markup=b.as_markup())
    else:
        await target.answer(text, reply_markup=b.as_markup())


@router.callback_query(AdminCb.filter(F.action == "chats"))
async def cb_chats(cb: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await _render(cb.message, session, edit=True)


@router.callback_query(AdminCb.filter(F.action == "chatdel"))
async def cb_chat_del(
    cb: CallbackQuery, callback_data: AdminCb, session: AsyncSession, membership: MembershipService
) -> None:
    chat = await session.get(RequiredChat, callback_data.arg)
    if chat is not None:
        await session.delete(chat)
        await session.commit()
        await membership.invalidate()
    await cb.answer(S.ADM_CHAT_REMOVED)
    if isinstance(cb.message, Message):
        await _render(cb.message, session, edit=True)


@router.callback_query(AdminCb.filter(F.action == "chatadd"))
async def cb_chat_add(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.add_chat)
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.answer(S.ADM_ASK_CHAT, reply_markup=back_kb("chats"))


@router.message(AdminStates.add_chat)
async def on_chat_ref(
    message: Message, state: FSMContext, session: AsyncSession, bot: Bot, membership: MembershipService
) -> None:
    ref: int | str | None = None
    if isinstance(message.forward_origin, MessageOriginChannel):
        ref = message.forward_origin.chat.id
    elif message.text:
        t = message.text.strip()
        if t.lstrip("-").isdigit():
            ref = int(t)
        elif t.startswith("@") and len(t) > 1:
            ref = t
        elif "t.me/" in t:
            ref = "@" + t.rsplit("t.me/", 1)[1].strip("/").split("/")[0]
    if ref is None:
        await message.answer(S.ADM_ASK_CHAT)
        return

    try:
        chat = await bot.get_chat(ref)
        me = await bot.me()
        member = await bot.get_chat_member(chat.id, me.id)
        if member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            raise PermissionError
    except (TelegramAPIError, PermissionError):
        await message.answer(S.ADM_CHAT_NOT_ADMIN)
        return

    link = chat.invite_link or (f"https://t.me/{chat.username}" if chat.username else None)
    if link is None:
        try:
            link = await bot.export_chat_invite_link(chat.id)
        except TelegramAPIError:
            await message.answer(S.ADM_CHAT_NO_LINK)

    title = (chat.title or chat.username or str(chat.id))[:256]
    existing = await session.get(RequiredChat, chat.id)
    if existing is None:
        session.add(RequiredChat(chat_id=chat.id, title=title, invite_link=link))
    else:
        existing.title, existing.invite_link = title, link
    await session.commit()
    await membership.invalidate()
    await state.clear()
    await message.answer(S.ADM_CHAT_ADDED.format(title=escape(title)))
    await _render(message, session, edit=False)
