from html import escape

from aiogram import F
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import Quiz, QuizStatus, Sex, User
from bot.handlers.admin.common import admin_router, back_kb
from bot.keyboards.callbacks import AdminCb
from bot.repo import quizzes as quiz_repo
from bot.repo import reports as report_repo
from bot.repo.users import count_referrals, find_user
from bot.states import AdminStates
from bot.views import fa

router = admin_router("admin_moderation")


async def _card(session: AsyncSession, u: User) -> tuple[str, InlineKeyboardBuilder]:
    if u.deleted_at is not None:
        state = "حذف‌شده"
    elif u.is_banned:
        state = "🚫 بن"
    elif u.is_onboarded:
        state = "✅ فعال"
    else:
        state = "ثبت‌نام ناقص"
    text = S.ADM_USER_CARD.format(
        id=u.id,
        username=f"@{escape(u.username)}" if u.username else "—",
        name=escape(u.first_name or "—"),
        sex=S.SEX_ICON.get(u.sex or "", "—"),
        pref=S.PREF_LABEL.get(u.see_pref, "—"),
        points=fa(u.points),
        refs=fa(await count_referrals(session, u.id)),
        state=state,
        reports=fa(await report_repo.open_count(session, u.id)),
        bio=escape(u.bio or "—"),
    )
    b = InlineKeyboardBuilder()
    if u.is_banned:
        b.button(text=S.ADM_BTN_UNBAN, callback_data=AdminCb(action="unban", arg=u.id))
    else:
        b.button(text=S.ADM_BTN_BAN, callback_data=AdminCb(action="ban", arg=u.id))
    if u.sex != Sex.MALE:
        b.button(text=S.ADM_BTN_SET_MALE, callback_data=AdminCb(action="sex", arg=u.id, extra=Sex.MALE))
    if u.sex != Sex.FEMALE:
        b.button(text=S.ADM_BTN_SET_FEMALE, callback_data=AdminCb(action="sex", arg=u.id, extra=Sex.FEMALE))
    b.button(text=S.ADM_BTN_USER_QUIZZES, callback_data=AdminCb(action="uquiz", arg=u.id))
    b.button(text=S.ADM_BTN_DISMISS, callback_data=AdminCb(action="dismiss", arg=u.id))
    b.button(text=S.BTN_BACK, callback_data=AdminCb(action="menu"))
    b.adjust(1, 2, 1, 1, 1)
    return text, b


async def _show(target: Message, session: AsyncSession, u: User, *, edit: bool) -> None:
    text, b = await _card(session, u)
    if edit:
        await target.edit_text(text, reply_markup=b.as_markup())
    else:
        await target.answer(text, reply_markup=b.as_markup())


@router.callback_query(AdminCb.filter(F.action == "finduser"))
async def cb_find(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.find_user)
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.answer(S.ADM_ASK_USER, reply_markup=back_kb())


@router.message(AdminStates.find_user)
async def on_find(message: Message, state: FSMContext, session: AsyncSession) -> None:
    u = await find_user(session, message.text or "")
    if u is None:
        await message.answer(S.NOT_FOUND)
        return
    await state.clear()
    await _show(message, session, u, edit=False)


@router.callback_query(AdminCb.filter(F.action.in_({"ucard", "ban", "unban", "sex", "dismiss"})))
async def cb_user_action(cb: CallbackQuery, callback_data: AdminCb, session: AsyncSession) -> None:
    u = await session.get(User, callback_data.arg)
    if u is None or not isinstance(cb.message, Message):
        await cb.answer(S.NOT_FOUND)
        return
    a = callback_data.action
    if a == "ban":
        u.is_banned = True
        await quiz_repo.hide_all_of(session, u.id)
        await report_repo.resolve(session, u.id, "actioned")
    elif a == "unban":
        u.is_banned = False
        await quiz_repo.unhide_all_of(session, u.id)
    elif a == "sex" and callback_data.extra in Sex.ALL:
        u.sex = callback_data.extra
    elif a == "dismiss":
        await report_repo.resolve(session, u.id, "dismissed")
        if not u.is_banned:
            await quiz_repo.unhide_all_of(session, u.id)
    await session.flush()
    await cb.answer(S.ADM_DONE if a != "ucard" else None)
    await _show(cb.message, session, u, edit=True)


@router.callback_query(AdminCb.filter(F.action == "uquiz"))
async def cb_user_quizzes(cb: CallbackQuery, callback_data: AdminCb, session: AsyncSession) -> None:
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    quizzes = await quiz_repo.list_owned(session, callback_data.arg)
    lines = [S.ADM_USER_QUIZZES]
    b = InlineKeyboardBuilder()
    for q in quizzes:
        questions = await quiz_repo.get_questions(session, q.id)
        lines.append(f"\n<b>#{q.id}</b> {S.STATUS.get(q.status, q.status)}")
        lines += [f"{fa(x.position)}. {escape(x.text)} → <i>{escape(x.answer)}</i>" for x in questions]
        b.button(text=f"🗑 #{q.id}", callback_data=AdminCb(action="qdel", arg=q.id))
    b.button(text=S.BTN_BACK, callback_data=AdminCb(action="ucard", arg=callback_data.arg))
    b.adjust(3)
    await cb.message.edit_text("\n".join(lines)[:4000], reply_markup=b.as_markup())


@router.callback_query(AdminCb.filter(F.action == "qdel"))
async def cb_quiz_delete(cb: CallbackQuery, callback_data: AdminCb, session: AsyncSession) -> None:
    quiz = await session.get(Quiz, callback_data.arg)
    if quiz is None or quiz.status == QuizStatus.DELETED:
        await cb.answer(S.NOT_FOUND)
        return
    await quiz_repo.soft_delete(session, quiz)
    await cb.answer(S.ADM_DONE)
    u = await session.get(User, quiz.owner_id)
    if u is not None and isinstance(cb.message, Message):
        await _show(cb.message, session, u, edit=True)


@router.callback_query(AdminCb.filter(F.action == "reports"))
async def cb_reports(cb: CallbackQuery, session: AsyncSession) -> None:
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    rows = await report_repo.open_grouped(session)
    if not rows:
        await cb.message.edit_text(S.ADM_REPORTS_EMPTY, reply_markup=back_kb())
        return
    b = InlineKeyboardBuilder()
    lines = [S.ADM_REPORTS]
    for target_id, n in rows:
        reasons = await report_repo.reasons_for(session, target_id)
        detail = "، ".join(f"{S.REPORT_REASONS.get(k, k)} {fa(v)}" for k, v in reasons.items())
        lines.append(f"• <code>{target_id}</code> — {fa(n)} ({detail})")
        b.button(
            text=S.ADM_REPORT_LINE.format(id=target_id, n=fa(n)),
            callback_data=AdminCb(action="ucard", arg=target_id),
        )
    b.button(text=S.BTN_BACK, callback_data=AdminCb(action="menu"))
    b.adjust(1)
    await cb.message.edit_text("\n".join(lines), reply_markup=b.as_markup())
