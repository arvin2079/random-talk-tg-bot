from datetime import UTC, datetime, timedelta
from html import escape

from aiogram import F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import Attempt, Quiz, QuizStatus, Sex, User
from bot.handlers.admin.common import admin_menu_kb, admin_router, back_kb
from bot.keyboards.callbacks import AdminCb
from bot.repo.settings import SPECS, RuntimeSettings, SettingError
from bot.services.limits import Clock
from bot.states import AdminStates
from bot.views import fa

router = admin_router("admin_panel")


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(S.ADMIN_MENU, reply_markup=admin_menu_kb())


@router.callback_query(AdminCb.filter(F.action == "menu"))
async def cb_menu(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ADMIN_MENU, reply_markup=admin_menu_kb())


# ---------------- settings ----------------
def _settings_kb(values: dict[str, int | str]) -> InlineKeyboardBuilder:
    b = InlineKeyboardBuilder()
    for i, spec in enumerate(SPECS):
        b.button(text=f"{spec.label}: {values.get(spec.key)}", callback_data=AdminCb(action="set", arg=i))
    b.button(text=S.BTN_BACK, callback_data=AdminCb(action="menu"))
    b.adjust(1)
    return b


@router.callback_query(AdminCb.filter(F.action == "settings"))
async def cb_settings(cb: CallbackQuery, state: FSMContext, rs: RuntimeSettings) -> None:
    await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.ADM_SETTINGS, reply_markup=_settings_kb(await rs.all()).as_markup())


@router.callback_query(AdminCb.filter(F.action == "set"))
async def cb_set(cb: CallbackQuery, callback_data: AdminCb, state: FSMContext, rs: RuntimeSettings) -> None:
    await cb.answer()
    if not 0 <= callback_data.arg < len(SPECS) or not isinstance(cb.message, Message):
        return
    spec = SPECS[callback_data.arg]
    values = await rs.all()
    await state.set_state(AdminStates.setting_value)
    await state.update_data(key=spec.key)
    text = S.ADM_ASK_SETTING.format(label=spec.label, value=escape(str(values.get(spec.key))))
    if spec.is_int:
        text += S.ADM_SETTING_RANGE.format(min=spec.min, max=spec.max)
    await cb.message.answer(text, reply_markup=back_kb("settings"))


@router.message(AdminStates.setting_value)
async def on_setting_value(message: Message, state: FSMContext, rs: RuntimeSettings) -> None:
    key = (await state.get_data()).get("key", "")
    spec = next((s for s in SPECS if s.key == key), None)
    if spec is None or not message.text:
        await state.clear()
        return
    try:
        value = await rs.set(key, message.text)
    except SettingError:
        await message.answer(S.ADM_SETTING_INVALID)
        return
    await state.clear()
    await message.answer(
        S.ADM_SETTING_SAVED.format(label=spec.label, value=escape(str(value))),
        reply_markup=_settings_kb(await rs.all()).as_markup(),
    )


# ---------------- stats ----------------
@router.callback_query(AdminCb.filter(F.action == "stats"))
async def cb_stats(cb: CallbackQuery, session: AsyncSession, redis: Redis, clock: Clock) -> None:
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    day_start = datetime.now(UTC) - timedelta(hours=24)

    async def count(model: type, *conds: object) -> int:
        stmt = select(func.count()).select_from(model).where(*conds)  # type: ignore[arg-type]
        return int((await session.execute(stmt)).scalar_one())

    alive = User.deleted_at.is_(None)
    onboarded = User.onboarded_at.is_not(None)
    ai_calls = await redis.get(f"ai:calls:{clock.day_key()}")
    text = S.ADM_STATS.format(
        users=fa(await count(User)),
        users_today=fa(await count(User, User.created_at > day_start)),
        onboarded=fa(await count(User, alive, onboarded)),
        male=fa(await count(User, alive, onboarded, User.sex == Sex.MALE)),
        female=fa(await count(User, alive, onboarded, User.sex == Sex.FEMALE)),
        banned=fa(await count(User, User.is_banned.is_(True))),
        bot_blocked=fa(await count(User, User.bot_blocked.is_(True))),
        quizzes=fa(await count(Quiz, Quiz.status == QuizStatus.ACTIVE)),
        attempts=fa(await count(Attempt)),
        attempts_today=fa(await count(Attempt, Attempt.created_at > day_start)),
        passes=fa(await count(Attempt, Attempt.passed.is_(True))),
        passes_today=fa(await count(Attempt, Attempt.passed.is_(True), Attempt.created_at > day_start)),
        ai_calls=fa(int(ai_calls or 0)),
    )
    await cb.message.edit_text(text, reply_markup=back_kb())
