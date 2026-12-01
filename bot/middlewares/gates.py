from typing import Any

from aiogram import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, TelegramObject

from bot import strings_fa as S
from bot.db.models import User
from bot.keyboards.callbacks import JOIN_CHECK
from bot.keyboards.main import join_gate
from bot.middlewares.core import Handler
from bot.services.links import find_payload, source_for
from bot.services.membership import MembershipService


class ForceJoinMiddleware(BaseMiddleware):
    def __init__(self, membership: MembershipService) -> None:
        self.membership = membership

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        if isinstance(event, CallbackQuery) and event.data == JOIN_CHECK:
            return await handler(event, data)  # the handler performs a fresh check

        user: User = data["user"]
        missing = await self.membership.missing_chats(user.id)
        if not missing:
            return await handler(event, data)

        # Remember the /start payload or a pasted quiz link even when blocked by the gate.
        if isinstance(event, Message) and event.text:
            await remember_pasted_or_start(data, event.text)
        markup = join_gate(missing)
        if isinstance(event, CallbackQuery):
            await event.answer()
            if event.message is not None:
                await event.bot.send_message(event.from_user.id, S.JOIN_REQUIRED, reply_markup=markup)  # type: ignore[union-attr]
        elif isinstance(event, Message):
            await event.answer(S.JOIN_REQUIRED, reply_markup=markup)
        return None


async def remember_pasted_or_start(data: dict[str, Any], text: str) -> None:
    if text.startswith("/start"):
        await capture_start_payload(data, text)
        return
    payload = find_payload(text)
    if payload and payload.startswith("q_"):
        from bot.handlers.play import remember_shared_quiz  # local import avoids a cycle

        await remember_shared_quiz(data["redis"], data["user"].id, payload[2:])


def start_payload(text: str) -> str:
    parts = text.split(maxsplit=1)
    return parts[1].strip()[:64] if len(parts) == 2 else ""


async def capture_start_payload(data: dict[str, Any], text: str) -> None:
    """Handle `/start ref_<id>` and `/start q_<share_code>`.

    - A shared quiz is remembered and opened after the join gate / signup.
    - For brand-new users, the referrer (or the shared quiz's owner) is stored; credit happens
      only after onboarding.
    """
    from bot.handlers.play import remember_shared_quiz  # local import avoids a cycle
    from bot.repo.quizzes import get_by_share_code

    user: User = data["user"]
    session = data["session"]
    payload = start_payload(text)
    if data.get("is_new_user") and user.source is None:
        user.source = source_for(payload)
    if payload.startswith("qi_"):  # a quiz card sent with inline mode: same as a quiz link
        payload = "q_" + payload[3:]
    referrer_id: int | None = None
    if payload.startswith("q_"):
        code = payload[2:]
        await remember_shared_quiz(data["redis"], user.id, code)
        quiz = await get_by_share_code(session, code)
        referrer_id = quiz.owner_id if quiz else None
    elif payload.startswith("ref_") and payload[4:].isdigit():
        referrer_id = int(payload[4:])

    if referrer_id is None or referrer_id == user.id:
        return
    if not data.get("is_new_user") or user.referred_by is not None:
        return
    referrer = await session.get(User, referrer_id)
    if referrer is not None and referrer.deleted_at is None and not referrer.is_banned:
        user.referred_by = referrer_id


class OnboardingGateMiddleware(BaseMiddleware):
    """Until onboarding is done, only /start, /help and the onboarding steps work."""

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

        from bot.handlers.onboarding import start_onboarding  # local import avoids a cycle

        if text:
            await remember_pasted_or_start(data, text)

        if isinstance(event, CallbackQuery):
            await event.answer(S.ONBOARD_FIRST, show_alert=True)
        elif isinstance(event, Message) and state is not None:
            await event.answer(S.ONBOARD_FIRST)
            await start_onboarding(event, state, user, data["rs"])
        return None
