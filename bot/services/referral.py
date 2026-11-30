import logging

from aiogram import Bot
from sqlalchemy import case, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import User

log = logging.getLogger(__name__)


async def credit_referral(session: AsyncSession, bot: Bot, user: User, bonus_cap: int) -> None:
    """Called once, when a referred user completes onboarding (and therefore passed the join gate)."""
    if user.referred_by is None or user.referral_credited or user.referred_by == user.id:
        return
    user.referral_credited = True
    referrer = await session.get(User, user.referred_by)
    if referrer is None or referrer.deleted_at is not None or referrer.is_banned:
        return
    await session.execute(
        update(User)
        .where(User.id == referrer.id)
        .values(
            referral_bonus=case(
                (User.referral_bonus < bonus_cap, User.referral_bonus + 1), else_=User.referral_bonus
            ),
        )
    )
    try:
        await bot.send_message(referrer.id, S.REFERRAL_CREDITED)
    except Exception:
        log.info("could not notify referrer %s", referrer.id)
