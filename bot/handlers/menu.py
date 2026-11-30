"""Main-menu buttons. Registered before state routers so menu taps always win over in-progress flows."""

from collections.abc import Sequence

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from bot import provinces
from bot import strings_fa as S
from bot.db.models import Attempt, User
from bot.handlers.play import daily_limit, deal, show_bookmarks, show_history
from bot.handlers.quiz_create import begin_create
from bot.handlers.quiz_mine import show_list
from bot.keyboards.callbacks import ProfileCb, UnlockCb
from bot.keyboards.main import main_menu, profile_incomplete, profile_kb, province_kb
from bot.keyboards.quiz import share_kb
from bot.repo import attempts as attempt_repo
from bot.repo.settings import RuntimeSettings
from bot.repo.users import count_referrals
from bot.services.gamification import POINTS_REFERRAL, level_for, points_for_level
from bot.services.limits import Limits
from bot.views import contact, fa, short

router = Router(name="menu")

MENU_BUTTONS = {
    S.BTN_PLAY,
    S.BTN_CREATE,
    S.BTN_MINE,
    S.BTN_UNLOCKS,
    S.BTN_PROFILE,
    S.BTN_INVITE,
    S.BTN_BOOKMARKS,
    S.BTN_HISTORY,
    S.BTN_TOP,
    S.BTN_COMPLETE_PROFILE,
}


async def _leave_flow(state: FSMContext) -> None:
    current = await state.get_state()
    if current and not current.startswith("Onboarding:"):
        await state.clear()


@router.message(F.text == S.BTN_PLAY)
async def menu_play(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    await _leave_flow(state)
    await deal(message, user, session, rs, limits)


@router.message(F.text == S.BTN_CREATE)
async def menu_create(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    await _leave_flow(state)
    await begin_create(message, state, user, session, rs)


@router.message(F.text == S.BTN_MINE)
async def menu_mine(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    await _leave_flow(state)
    await show_list(message, user, session)


@router.message(F.text == S.BTN_UNLOCKS)
async def menu_unlocks(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    await _leave_flow(state)
    await show_unlocks(message, user, session)


async def show_unlocks(target: Message, user: User, session: AsyncSession, *, edit: bool = False) -> None:
    by_me = await attempt_repo.unlocked_by(session, user.id)
    of_me = await attempt_repo.unlocked_me(session, user.id)
    if not by_me and not of_me:
        if edit:
            await target.edit_text(S.UNLOCKS_EMPTY)
        else:
            await target.answer(S.UNLOCKS_EMPTY)
        return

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
                    bio=short(u.bio),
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
    if edit:
        await target.edit_text(text, reply_markup=kb.as_markup(), disable_web_page_preview=True)
    else:
        await target.answer(text, reply_markup=kb.as_markup(), disable_web_page_preview=True)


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


@router.message(F.text == S.BTN_COMPLETE_PROFILE)
async def menu_complete_profile(message: Message, state: FSMContext, user: User) -> None:
    """Optional info for users who signed up before it existed; never forced."""
    await _leave_flow(state)
    if not profile_incomplete(user):
        await message.answer(S.COMPLETE_PROFILE_DONE, reply_markup=main_menu(user))
        return
    await message.answer(
        S.COMPLETE_PROFILE_ASK,
        reply_markup=province_kb(lambda code: ProfileCb(action="cprov", value=code)),
    )


@router.message(F.text == S.BTN_PROFILE)
async def menu_profile(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
) -> None:
    await _leave_flow(state)
    await message.answer(await profile_text(user, session, rs, limits), reply_markup=profile_kb())


def provinces_label(codes: object) -> str:
    selected = provinces.clean_selection(codes)
    if not selected:
        return S.ALL_PROVINCES
    return "، ".join(provinces.PROVINCES[c] for c in selected)


async def profile_text(user: User, session: AsyncSession, rs: RuntimeSettings, limits: Limits) -> str:
    from html import escape

    level = level_for(user.points)
    limit = await daily_limit(user, rs)
    used = await limits.used("attempt", user.id)
    return S.PROFILE.format(
        sex=S.SEX_ICON.get(user.sex or "", "❔"),
        province=provinces.name(user.province) or S.NO_PROVINCE,
        pref=S.PREF_LABEL.get(user.see_pref, ""),
        see_provinces=provinces_label(user.see_provinces),
        points=fa(user.points),
        level=fa(level),
        to_next=fa(points_for_level(level + 1) - user.points),
        rank=fa(await attempt_repo.user_rank(session, user.points)),
        left=fa(max(limit - used, 0)),
        limit=fa(limit),
        refs=fa(await count_referrals(session, user.id)),
        bio=escape(user.bio or "—"),
    )


@router.message(F.text == S.BTN_INVITE)
async def menu_invite(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings, bot: Bot
) -> None:
    await _leave_flow(state)
    me = await bot.me()
    link = f"https://t.me/{me.username}?start=ref_{user.id}"
    await message.answer(
        S.INVITE.format(
            cap=fa(await rs.get_int("referral_bonus_cap")),
            points=fa(POINTS_REFERRAL),
            refs=fa(await count_referrals(session, user.id)),
        )
    )
    # A separate, forwardable message with a plain (tappable) link.
    await message.answer(
        S.INVITE_POST.format(link=link),
        reply_markup=share_kb(link, S.INVITE_POST.format(link="").strip()),
        disable_web_page_preview=True,
    )


@router.message(F.text == S.BTN_BOOKMARKS)
async def menu_bookmarks(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    await _leave_flow(state)
    await show_bookmarks(message, user, session, rs)


@router.message(F.text == S.BTN_HISTORY)
async def menu_history(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    await _leave_flow(state)
    await show_history(message, user, session, rs)


@router.message(F.text == S.BTN_TOP)
async def menu_top(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await _leave_flow(state)

    async def render(rows: list[tuple[int, int]]) -> str:
        if not rows:
            return S.TOP_EMPTY
        out = []
        for i, (uid, value) in enumerate(rows):
            u = await session.get(User, uid)
            medal = S.MEDALS[i] if i < len(S.MEDALS) else f"{fa(i + 1)}."
            # Leaderboard stays anonymous: no names/usernames.
            out.append(
                S.TOP_LINE.format(
                    medal=medal, sex=S.SEX_ICON.get((u.sex if u else "") or "", ""), value=fa(value)
                )
            )
        return "\n".join(out)

    week = await render(await attempt_repo.weekly_top_unlockers(session))
    points = await render(await attempt_repo.top_points(session))
    await message.answer(S.TOP.format(week=week, points=points))


fallback_router = Router(name="fallback")  # must be included LAST


@fallback_router.message()
async def fallback_text(message: Message, user: User) -> None:
    """Any message with no active flow."""
    await message.answer(S.UNKNOWN_INPUT, reply_markup=main_menu(user) if user.is_onboarded else None)


@fallback_router.callback_query()
async def fallback_callback(cb: CallbackQuery) -> None:
    """Stale/unknown buttons (e.g. a flow that already ended): stop the spinner."""
    await cb.answer(S.NOT_FOUND)
