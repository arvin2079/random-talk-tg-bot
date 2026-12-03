"""Main menu (reply keyboard) and the «👤 من» hub.

The reply keyboard has only the main actions; everything else lives in the hub, one message that is
edited in place as the user moves between sections. Registered before the state routers so menu taps
always win over in-progress flows; leaving a flow that would lose work asks for confirmation first.
"""

import contextlib
import logging
from collections.abc import Sequence
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from bot import provinces
from bot import strings_fa as S
from bot.db.models import Attempt, User
from bot.handlers.play import daily_limit, deal, resume_play, show_bookmarks, show_history
from bot.handlers.quiz_create import begin_create, resume_create
from bot.handlers.quiz_mine import show_list
from bot.keyboards.callbacks import FlowCb, HubCb, PlayCb, ProfileCb, UnlockCb
from bot.keyboards.main import (
    hub_kb,
    leave_kb,
    main_menu,
    profile_incomplete,
    profile_kb,
    province_kb,
    with_home,
)
from bot.keyboards.quiz import share_kb
from bot.repo import attempts as attempt_repo
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.repo.users import count_referrals
from bot.services import panel
from bot.services.limits import Limits
from bot.views import contact, fa

router = Router(name="menu")
log = logging.getLogger(__name__)

ACTIONS = {
    S.BTN_PLAY: "play",
    S.BTN_CREATE: "create",
    S.BTN_ME: "hub",
    S.BTN_HELP: "help",
    S.BTN_COMPLETE_PROFILE: "complete",
    # Old 8-button menu (still on some users' screens): open the same section.
    S.BTN_MINE: "mine",
    S.BTN_UNLOCKS: "unlocks",
    S.BTN_PROFILE: "profile",
    S.BTN_INVITE: "invite",
    S.BTN_BOOKMARKS: "saved",
    S.BTN_HISTORY: "history",
}
MENU_BUTTONS = set(ACTIONS)
SECTIONS = ("mine", "unlocks", "saved", "history", "profile", "invite")


# ---------------------------------------------------------------- leaving a flow
async def _leave_warning(state: FSMContext) -> str | None:
    """A warning if leaving the current flow would throw away the user's work, else None."""
    current = await state.get_state()
    if not current:
        return None
    if current.startswith("Play:"):
        return S.LEAVE_PLAY
    if current.startswith("CreateQuiz:"):
        data = await state.get_data()
        if data.get("pending_q") or data.get("pending_choices"):  # saved questions are already in the draft
            return S.LEAVE_CREATE
    return None


async def _leave_flow(state: FSMContext) -> None:
    current = await state.get_state()
    if current and not current.startswith("Onboarding:"):
        await state.clear()


async def _guard(message: Message, state: FSMContext, action: str) -> bool:
    """True = go ahead. Otherwise asks «continue or leave?» and remembers where the user wanted to go."""
    warning = await _leave_warning(state)
    if warning is None:
        await _leave_flow(state)
        return True
    await state.update_data(leave_to=action)
    await message.answer(warning, reply_markup=leave_kb())
    return False


@router.message(F.text.in_(ACTIONS))
async def on_menu(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
    bot: Bot,
) -> None:
    action = ACTIONS[message.text or ""]
    if not await _guard(message, state, action):
        return
    await go(action, message, state, user, session, rs, limits, redis, bot)


@router.callback_query(FlowCb.filter(F.action == "stay"))
async def cb_stay(
    cb: CallbackQuery, state: FSMContext, rs: RuntimeSettings, user: User, session: AsyncSession
) -> None:
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    await _delete(cb.message)
    current = await state.get_state() or ""
    if current.startswith("Play:"):
        await resume_play(cb.message, state)
    elif current.startswith("CreateQuiz:"):
        await resume_create(cb.message, state, rs, session, user)


@router.callback_query(FlowCb.filter(F.action == "leave"))
async def cb_leave(
    cb: CallbackQuery,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
    bot: Bot,
) -> None:
    action = str((await state.get_data()).get("leave_to") or "hub")
    await _leave_flow(state)
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    await _delete(cb.message)
    if action in ACTIONS.values():
        await go(action, cb.message, state, user, session, rs, limits, redis, bot)


async def _delete(message: Message) -> None:
    with contextlib.suppress(TelegramBadRequest):
        await message.delete()


# ---------------------------------------------------------------- actions
async def go(
    action: str,
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
    bot: Bot,
) -> None:
    """Open a main-menu destination as a new message (it becomes the live screen)."""
    sent: Message | None = None
    if action == "play":
        sent = await deal(message, user, session, rs, limits, redis=redis, fresh=True)  # new random line
    elif action == "create":
        await begin_create(message, state, user, session, rs)
    elif action == "help":
        await message.answer(S.HELP)
    elif action == "complete":
        await _complete_profile(message, state, user)
    elif action == "hub":
        sent = await message.answer(await hub_text(user, session, rs, limits), reply_markup=hub_kb())
    elif action in SECTIONS:
        sent = await show_section(action, message, user, session, rs, limits, bot, edit=False)
    await panel.replace(redis, user.id, sent)


async def hub_text(user: User, session: AsyncSession, rs: RuntimeSettings, limits: Limits) -> str:
    limit = await daily_limit(user, rs)
    used = await limits.used("attempt", user.id)
    conns = len(await attempt_repo.unlocked_by(session, user.id)) + len(
        await attempt_repo.unlocked_me(session, user.id)
    )
    return S.HUB.format(
        name=escape(user.display_name or user.first_name or S.HUB_DEFAULT_NAME),
        left=fa(max(limit - used, 0)),
        limit=fa(limit),
        quizzes=fa(len(await quiz_repo.list_owned(session, user.id))),
        conns=fa(conns),
    )


async def show_section(
    action: str,
    target: Message,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    bot: Bot,
    *,
    edit: bool,
) -> Message | None:
    if action == "mine":
        return await show_list(target, user, session, edit=edit)
    if action == "unlocks":
        return await show_unlocks(target, user, session, edit=edit)
    if action == "saved":
        return await show_bookmarks(target, user, session, rs, edit=edit)
    if action == "history":
        return await show_history(target, user, session, rs, edit=edit)
    if action == "profile":
        text, markup = await profile_text(user, session, rs, limits), profile_kb()
    else:  # invite
        text = S.INVITE.format(
            cap=fa(await rs.get_int("referral_bonus_cap")),
            refs=fa(await count_referrals(session, user.id, user.data_since)),
        )
        markup = with_home(None, extra=[(S.BTN_INVITE_SEND, HubCb(action="invsend"))])
    if edit:
        await target.edit_text(text, reply_markup=markup)
        return None
    return await target.answer(text, reply_markup=markup)


@router.callback_query(HubCb.filter())
async def cb_hub(
    cb: CallbackQuery,
    callback_data: HubCb,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    redis: Redis,
    bot: Bot,
) -> None:
    """Hub navigation edits the same message; only real actions send new ones."""
    await cb.answer()
    msg = cb.message
    if not isinstance(msg, Message):
        return
    action = callback_data.action
    try:
        if action == "home":
            await msg.edit_text(await hub_text(user, session, rs, limits), reply_markup=hub_kb())
        elif action in SECTIONS:
            await show_section(action, msg, user, session, rs, limits, bot, edit=True)
        elif action == "invsend":
            me = await bot.me()
            link = f"https://t.me/{me.username}?start=ref_{user.id}"
            # A separate, forwardable message with a plain (tappable) link.
            await msg.answer(
                S.INVITE_POST.format(link=link),
                reply_markup=share_kb(link, S.INVITE_POST.format(link="").strip()),
                disable_web_page_preview=True,
            )
        elif action == "create" and await _guard(msg, state, "create"):
            await begin_create(msg, state, user, session, rs)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return  # a double tap
        # The hub message can't be edited (deleted, too old, …): show the screen as a new message.
        log.warning("hub edit failed (%s): sending %s as a new message", e, action)
        sent: Message | None
        if action == "home":
            sent = await msg.answer(await hub_text(user, session, rs, limits), reply_markup=hub_kb())
        elif action in SECTIONS:
            sent = await show_section(action, msg, user, session, rs, limits, bot, edit=False)
        else:
            return
        await panel.replace(redis, user.id, sent)


# ---------------------------------------------------------------- connections
async def show_unlocks(
    target: Message, user: User, session: AsyncSession, *, edit: bool = False
) -> Message | None:
    by_me = await attempt_repo.unlocked_by(session, user.id)
    of_me = await attempt_repo.unlocked_me(session, user.id)
    if not by_me and not of_me:
        text, markup = S.UNLOCKS_EMPTY, with_home(None, extra=[(S.BTN_GO_PLAY, PlayCb(action="next"))])
        if edit:
            await target.edit_text(text, reply_markup=markup)
            return None
        return await target.answer(text, reply_markup=markup)

    numbered: list[int] = []  # attempt ids, in display order

    def lines(rows: Sequence[tuple[User, Attempt]]) -> str:
        out = []
        for u, a in rows:
            numbered.append(a.id)
            out.append(
                S.UNLOCK_LINE.format(
                    n=fa(len(numbered)),
                    sex=S.SEX_ICON.get(u.sex or "", ""),
                    contact=contact(u),
                )
            )
        return "\n".join(out)

    parts = []
    if by_me:
        parts.append(S.UNLOCKS_BY_ME + "\n" + lines(by_me))
    if of_me:
        parts.append(S.UNLOCKS_ME + "\n" + lines(of_me))
    parts.append(S.UNLOCKS_HINT)
    kb = InlineKeyboardBuilder()
    for i, attempt_id in enumerate(numbered, start=1):
        kb.button(
            text=S.BTN_UNLOCK_REMOVE.format(n=fa(i)),
            callback_data=UnlockCb(action="hide", attempt_id=attempt_id),
        )
    kb.adjust(4)
    text = "\n\n".join(parts)
    markup = with_home(kb.as_markup())
    if edit:
        await target.edit_text(text, reply_markup=markup, disable_web_page_preview=True)
        return None
    return await target.answer(text, reply_markup=markup, disable_web_page_preview=True)


@router.callback_query(UnlockCb.filter(F.action == "hide"))
async def cb_hide_unlock(
    cb: CallbackQuery, callback_data: UnlockCb, user: User, session: AsyncSession
) -> None:
    # Soft: only hidden from this user's own list; nothing is deleted and the other side is unaffected.
    if not await attempt_repo.hide_connection(session, callback_data.attempt_id, user.id):
        await cb.answer(S.NOT_ALLOWED, show_alert=True)
        return
    await session.flush()
    await cb.answer(S.UNLOCK_REMOVED)
    if isinstance(cb.message, Message):
        await show_unlocks(cb.message, user, session, edit=True)


# ---------------------------------------------------------------- profile
async def _complete_profile(message: Message, state: FSMContext, user: User) -> None:
    """Optional info for users who signed up before it existed; never forced."""
    if not profile_incomplete(user):
        await message.answer(S.COMPLETE_PROFILE_DONE, reply_markup=main_menu(user))
        return
    if user.province is None:
        await message.answer(
            S.COMPLETE_PROFILE_ASK,
            reply_markup=province_kb(
                lambda code: ProfileCb(action="cprov", value=code),
                extra=[(S.BTN_SKIP_STEP, ProfileCb(action="cprov", value="skip"))],
            ),
        )
        return
    from bot.handlers.profile import ask_name  # local import: profile imports from this module

    await ask_name(message, state, user, complete=True)


def provinces_label(codes: object) -> str:
    selected = provinces.clean_selection(codes)
    if not selected:
        return S.ALL_PROVINCES
    return "، ".join(provinces.PROVINCES[c] for c in selected)


async def profile_text(user: User, session: AsyncSession, rs: RuntimeSettings, limits: Limits) -> str:
    limit = await daily_limit(user, rs)
    used = await limits.used("attempt", user.id)
    return S.PROFILE.format(
        sex=S.SEX_ICON.get(user.sex or "", "❔"),
        province=provinces.name(user.province) or S.NO_PROVINCE,
        pref=S.PREF_LABEL.get(user.see_pref, ""),
        see_provinces=provinces_label(user.see_provinces),
        name=escape(user.display_name) if user.display_name else S.NO_NAME,
        left=fa(max(limit - used, 0)),
        limit=fa(limit),
        refs=fa(await count_referrals(session, user.id, user.data_since)),
    )


# ---------------------------------------------------------------- fallback
fallback_router = Router(name="fallback")  # must be included LAST


@fallback_router.message()
async def fallback_text(message: Message, user: User) -> None:
    """Any message with no active flow."""
    await message.answer(S.UNKNOWN_INPUT, reply_markup=main_menu(user) if user.is_onboarded else None)


@fallback_router.callback_query()
async def fallback_callback(cb: CallbackQuery) -> None:
    """Stale/unknown buttons (e.g. a flow that already ended): stop the spinner."""
    await cb.answer(S.NOT_FOUND)
