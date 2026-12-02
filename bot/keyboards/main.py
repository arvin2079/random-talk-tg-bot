from collections.abc import Callable

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from bot import strings_fa as S
from bot.db.models import RequiredChat, User
from bot.keyboards.callbacks import JOIN_CHECK, FlowCb, HubCb, OnboardCb, PeerCb, ProfileCb
from bot.provinces import PROVINCES


def profile_incomplete(user: User | None) -> bool:
    """Optional signup info (province, name) that is still missing; never required."""
    return user is not None and (user.province is None or user.display_name is None)


def main_menu(user: User | None = None) -> ReplyKeyboardMarkup:
    """The persistent menu: the two main actions + the «👤 من» hub; «complete profile» on top while
    optional info is missing."""
    b = ReplyKeyboardBuilder()
    incomplete = profile_incomplete(user)
    if incomplete:
        b.button(text=S.BTN_COMPLETE_PROFILE)
    b.button(text=S.BTN_PLAY)
    b.button(text=S.BTN_CREATE)
    b.button(text=S.BTN_ME)
    b.button(text=S.BTN_HELP)
    b.adjust(*((1,) if incomplete else ()), 2, 2)
    return b.as_markup(resize_keyboard=True, is_persistent=True)


def hub_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for text, action in (
        (S.BTN_MINE, "mine"),
        (S.BTN_UNLOCKS, "unlocks"),
        (S.BTN_BOOKMARKS, "saved"),
        (S.BTN_HISTORY, "history"),
        (S.BTN_HUB_PROFILE, "profile"),
        (S.BTN_INVITE, "invite"),
    ):
        b.button(text=text, callback_data=HubCb(action=action))
    b.adjust(2)
    return b.as_markup()


def with_home(
    markup: InlineKeyboardMarkup | None, *, extra: list[tuple[str, CallbackData]] | None = None
) -> InlineKeyboardMarkup:
    """Append optional action buttons and a «🔙 بازگشت» row that returns to the hub."""
    rows = [list(r) for r in markup.inline_keyboard] if markup else []
    b = InlineKeyboardBuilder()
    for text, cb in extra or []:
        b.button(text=text, callback_data=cb)
    b.button(text=S.BTN_BACK, callback_data=HubCb(action="home"))
    b.adjust(*([len(extra)] if extra else []), 1)
    return InlineKeyboardMarkup(inline_keyboard=rows + b.as_markup().inline_keyboard)


def leave_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_STAY, callback_data=FlowCb(action="stay"))
    b.button(text=S.BTN_LEAVE, callback_data=FlowCb(action="leave"))
    return b.as_markup()


def cancel_kb(cb: CallbackData) -> InlineKeyboardMarkup:
    """A text prompt's way out: «❌ انصراف» back to where the user came from."""
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_CANCEL, callback_data=cb)
    return b.as_markup()


def join_gate(chats: list[RequiredChat]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for chat in chats:
        if chat.invite_link:
            b.button(text=f"📢 {chat.title}", url=chat.invite_link)
    b.button(text=S.BTN_JOINED, callback_data=JOIN_CHECK)
    b.adjust(1)
    return b.as_markup()


def sex_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_MALE, callback_data=OnboardCb(action="sex", value="male"))
    b.button(text=S.BTN_FEMALE, callback_data=OnboardCb(action="sex", value="female"))
    return b.as_markup()


def pref_kb(cb_factory: type[OnboardCb] | type[ProfileCb] = OnboardCb) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    action = "pref" if cb_factory is OnboardCb else "setpref"
    for value, text in (("male", S.BTN_PREF_MALE), ("female", S.BTN_PREF_FEMALE), ("both", S.BTN_PREF_BOTH)):
        b.button(text=text, callback_data=cb_factory(action=action, value=value))
    b.adjust(2, 1)
    return b.as_markup()


def peer_kb(user_id: int, *, username: str | None = None, chat: bool = False) -> InlineKeyboardMarkup:
    """Block/report, plus (chat=True) «💬 پیام دادن» that opens the person's Telegram chat directly:
    t.me/<username>, or tg://user?id=… when they have no username (may be refused by their privacy)."""
    b = InlineKeyboardBuilder()
    if chat:
        url = f"https://t.me/{username}" if username else f"tg://user?id={int(user_id)}"
        b.button(text=S.BTN_MESSAGE, url=url)
    b.button(text=S.BTN_BLOCK, callback_data=PeerCb(action="block", user_id=user_id))
    b.button(text=S.BTN_REPORT, callback_data=PeerCb(action="report", user_id=user_id))
    b.adjust(*((1,) if chat else ()), 2)
    return b.as_markup()


def name_step_kb(
    skip: OnboardCb | ProfileCb, use_tg: OnboardCb | ProfileCb, tg_name: str | None
) -> InlineKeyboardMarkup:
    """The optional name step: one tap to use the Telegram name (if it's usable), or skip."""
    b = InlineKeyboardBuilder()
    if tg_name:
        b.button(text=S.BTN_USE_TG_NAME.format(name=tg_name), callback_data=use_tg)
    b.button(text=S.BTN_SKIP_STEP, callback_data=skip)
    b.adjust(1)
    return b.as_markup()


def report_reasons_kb(user_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, text in S.REPORT_REASONS.items():
        b.button(text=text, callback_data=PeerCb(action="reason", user_id=user_id, reason=key))
    b.adjust(2)
    return b.as_markup()


def profile_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_EDIT_BIO, callback_data=ProfileCb(action="bio"))
    b.button(text=S.BTN_EDIT_NAME, callback_data=ProfileCb(action="name"))
    b.button(text=S.BTN_EDIT_SEX, callback_data=ProfileCb(action="sex"))
    b.button(text=S.BTN_EDIT_PROVINCE, callback_data=ProfileCb(action="prov"))
    b.button(text=S.BTN_EDIT_PREF, callback_data=ProfileCb(action="pref"))
    b.button(text=S.BTN_EDIT_SEE_PROVINCES, callback_data=ProfileCb(action="seeprov"))
    b.button(text=S.BTN_DELETE_ACCOUNT, callback_data=ProfileCb(action="delete"))
    b.button(text=S.BTN_BACK, callback_data=HubCb(action="home"))
    b.adjust(2, 2, 2, 1, 1)
    return b.as_markup()


def confirm_delete_account_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_DELETE_YES, callback_data=ProfileCb(action="delok"))
    b.button(text=S.BTN_CANCEL, callback_data=ProfileCb(action="back"))
    return b.as_markup()


def single(text: str, callback_data: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=text, callback_data=callback_data)
    return b.as_markup()


def province_kb(
    make: Callable[[str], OnboardCb | ProfileCb],
    *,
    selected: set[str] | None = None,
    extra: list[tuple[str, OnboardCb | ProfileCb]] | None = None,
) -> InlineKeyboardMarkup:
    """31 provinces in 3 columns; ✅ marks selected ones (multi-select filter)."""
    b = InlineKeyboardBuilder()
    for code, title in PROVINCES.items():
        mark = "✅ " if selected and code in selected else ""
        b.button(text=f"{mark}{title}", callback_data=make(code))
    b.adjust(3)
    if extra:
        tail = InlineKeyboardBuilder()
        for text, cb in extra:
            tail.button(text=text, callback_data=cb)
        tail.adjust(len(extra))
        b.attach(tail)
    return b.as_markup()


def profile_sex_kb(current: str | None) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for value, text in (("male", S.BTN_MALE), ("female", S.BTN_FEMALE)):
        b.button(
            text=("✅ " if value == current else "") + text,
            callback_data=ProfileCb(action="setsex", value=value),
        )
    b.button(text=S.BTN_BACK, callback_data=ProfileCb(action="back"))
    b.adjust(2, 1)
    return b.as_markup()
