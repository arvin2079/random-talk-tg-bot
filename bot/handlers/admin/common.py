from typing import Any

from aiogram import Router
from aiogram.filters import BaseFilter
from aiogram.types import InlineKeyboardMarkup, TelegramObject
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot import strings_fa as S
from bot.keyboards.callbacks import AdminCb


class IsAdmin(BaseFilter):
    """Admin = Telegram id listed in ADMIN_IDS env (set by UserMiddleware). Never from DB or user input."""

    async def __call__(self, event: TelegramObject, is_admin: bool = False, **_: Any) -> bool:
        return is_admin


def admin_router(name: str) -> Router:
    r = Router(name=name)
    r.message.filter(IsAdmin())
    r.callback_query.filter(IsAdmin())
    return r


def admin_menu_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.ADM_BTN_CHATS, callback_data=AdminCb(action="chats"))
    b.button(text=S.ADM_BTN_SETTINGS, callback_data=AdminCb(action="settings"))
    b.button(text=S.ADM_BTN_STATS, callback_data=AdminCb(action="stats"))
    b.button(text=S.ADM_BTN_BROADCAST, callback_data=AdminCb(action="bc"))
    b.button(text=S.ADM_BTN_USERS, callback_data=AdminCb(action="finduser"))
    b.button(text=S.ADM_BTN_REPORTS, callback_data=AdminCb(action="reports"))
    b.adjust(1, 2, 2, 1)
    return b.as_markup()


def back_kb(action: str = "menu") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_BACK, callback_data=AdminCb(action=action))
    return b.as_markup()
