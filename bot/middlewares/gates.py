from typing import Any

from aiogram import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, TelegramObject

from bot import strings_fa as S
from bot.db.models import User
from bot.keyboards.callbacks import JOIN_CHECK
from bot.keyboards.main import join_gate
from bot.middlewares.core import Handler
from bot.services.membership import MembershipService


class ForceJoinMiddleware(BaseMiddleware):
    def __init__(self, membership: MembershipService) -> None:
        self.membership = membership

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        if data.get("is_admin"):
            return await handler(event, data)
        if isinstance(event, CallbackQuery) and event.data == JOIN_CHECK:
            return await handler(event, data)  # the handler performs a fresh check

        user: User = data["user"]
        missing = await self.membership.missing_chats(user.id)
        if not missing:
            return await handler(event, data)

        # Remember a referral code from /start even when blocked by the gate.
        if isinstance(event, Message) and event.text and event.text.startswith("/start"):
            await maybe_store_referral(data, event.text)
        markup = join_gate(missing)
        if isinstance(event, CallbackQuery):
            await event.answer()
            if event.message is not None:
                await event.bot.send_message(event.from_user.id, S.JOIN_REQUIRED, reply_markup=markup)  # type: ignore[union-attr]
        elif isinstance(event, Message):
            await event.answer(S.JOIN_REQUIRED, reply_markup=markup)
        return None


async def maybe_store_referral(data: dict[str, Any], text: str) -> None:
    """Store referred_by for brand-new users from `/start ref_<id>`. Credit happens after onboarding."""
    user: User = data["user"]
    if not data.get("is_new_user") or user.referred_by is not None:
        return
    parts = text.split(maxsplit=1)
    if len(parts) != 2 or not parts[1].startswith("ref_"):
        return
    raw = parts[1][4:]
    if not raw.isdigit():
        return
    referrer_id = int(raw)
    if referrer_id == user.id:
        return
    session = data["session"]
    referrer = await session.get(User, referrer_id)
    if referrer is not None and referrer.deleted_at is None and not referrer.is_banned:
        user.referred_by = referrer_id


class OnboardingGateMiddleware(BaseMiddleware):
    """Until onboarding is done, only /start, onboarding steps and (for admins) the admin panel work."""

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        user: User = data["user"]
        if user.is_onboarded:
            return await handler(event, data)

        state: FSMContext | None = data.get("state")
        raw_state = (await state.get_state()) if state else None
        text = event.text if isinstance(event, Message) else None
        cb = event.data if isinstance(event, CallbackQuery) else None

        if raw_state and raw_state.startswith("Onboarding:"):
            return await handler(event, data)
        if text and (text.startswith("/start") or text.startswith("/help")):
            return await handler(event, data)
        if cb and (cb.startswith("ob:") or cb == JOIN_CHECK):
            return await handler(event, data)
        if data.get("is_admin") and (
            (text and text.startswith("/admin"))
            or (cb and cb.startswith("ad:"))
            or (raw_state and raw_state.startswith("Admin"))
        ):
            return await handler(event, data)

        from bot.handlers.onboarding import start_onboarding  # local import avoids a cycle

        if isinstance(event, CallbackQuery):
            await event.answer(S.ONBOARD_FIRST, show_alert=True)
        elif isinstance(event, Message) and state is not None:
            await event.answer(S.ONBOARD_FIRST)
            await start_onboarding(event, state, user, data["rs"])
        return None
