"""Block / report a person you are connected with (only possible after an unlock in either direction)."""

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import User
from bot.keyboards.callbacks import PeerCb
from bot.keyboards.main import report_reasons_kb
from bot.repo import quizzes as quiz_repo
from bot.repo import reports as report_repo
from bot.repo.attempts import are_connected
from bot.repo.settings import RuntimeSettings
from bot.services.alerts import Alerter
from bot.services.limits import Limits

router = Router(name="peer")


async def _authorized(cb: CallbackQuery, session: AsyncSession, user: User, target_id: int) -> bool:
    if target_id == user.id or not await are_connected(session, user.id, target_id):
        await cb.answer(S.NOT_ALLOWED, show_alert=True)
        return False
    return True


@router.callback_query(PeerCb.filter(F.action == "block"))
async def cb_block(cb: CallbackQuery, callback_data: PeerCb, user: User, session: AsyncSession) -> None:
    if not await _authorized(cb, session, user, callback_data.user_id):
        return
    await report_repo.add_block(session, user.id, callback_data.user_id)
    await cb.answer(S.BLOCKED, show_alert=True)
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)


@router.callback_query(PeerCb.filter(F.action == "report"))
async def cb_report(cb: CallbackQuery, callback_data: PeerCb, user: User, session: AsyncSession) -> None:
    if not await _authorized(cb, session, user, callback_data.user_id):
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.answer(S.ASK_REPORT_REASON, reply_markup=report_reasons_kb(callback_data.user_id))


@router.callback_query(PeerCb.filter(F.action == "reason"))
async def cb_reason(
    cb: CallbackQuery,
    callback_data: PeerCb,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    limits: Limits,
    alerter: Alerter,
) -> None:
    target_id = callback_data.user_id
    if callback_data.reason not in report_repo.REASONS:
        await cb.answer()
        return
    if not await _authorized(cb, session, user, target_id):
        return
    if not await limits.cooldown(f"report:{user.id}", 30):
        await cb.answer(S.SLOW_DOWN)
        return
    added = await report_repo.add_report(session, user.id, target_id, callback_data.reason)
    await cb.answer(S.REPORTED if added else S.ALREADY_REPORTED, show_alert=True)
    if isinstance(cb.message, Message):
        await cb.message.delete()
    if not added:
        return
    count = await report_repo.open_count(session, target_id)
    threshold = await rs.get_int("report_autohide")
    if count >= threshold:
        target = await session.get(User, target_id)
        if target is not None:
            await quiz_repo.hide_all_of(session, target_id)
            await alerter.alert(
                S.ADM_ALERT_AUTOHIDE.format(id=target_id, n=count),
                key=f"autohide:{target_id}",
                every_seconds=86400,
            )
