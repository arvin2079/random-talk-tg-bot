from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, Bookmark, Quiz, QuizStatus, SeePref, User


async def get_user(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def find_user(session: AsyncSession, query: str) -> User | None:
    """Admin lookup by numeric id or @username."""
    q = query.strip()
    if q.lstrip("-").isdigit():
        return await session.get(User, int(q))
    q = q.lstrip("@")
    if not q:
        return None
    stmt = select(User).where(func.lower(User.username) == q.lower()).limit(1)
    return (await session.execute(stmt)).scalar_one_or_none()


async def count_referrals(session: AsyncSession, user_id: int) -> int:
    stmt = (
        select(func.count())
        .select_from(User)
        .where(User.referred_by == user_id, User.referral_credited.is_(True))
    )
    return int((await session.execute(stmt)).scalar_one())


async def delete_account(session: AsyncSession, user: User) -> None:
    """Soft account deletion: nothing is removed from the DB, but for the user (and everyone else)
    the account, its quizzes, connections and saved items are gone. Signing up again starts fresh.
    Blocks, reports, attempt counts and the sex lock stay in force (anti-abuse)."""
    now = datetime.now(UTC)
    uid = user.id
    await session.execute(
        update(Quiz)
        .where(Quiz.owner_id == uid, Quiz.status != QuizStatus.DELETED)
        .values(status=QuizStatus.DELETED, deleted_at=now)
    )
    # Connections disappear for both sides.
    involved = or_(Attempt.user_id == uid, Attempt.owner_id == uid)
    await session.execute(
        update(Attempt).where(involved, Attempt.user_hidden_at.is_(None)).values(user_hidden_at=now)
    )
    await session.execute(
        update(Attempt).where(involved, Attempt.owner_hidden_at.is_(None)).values(owner_hidden_at=now)
    )
    await session.execute(
        update(Bookmark).where(Bookmark.user_id == uid, Bookmark.removed_at.is_(None)).values(removed_at=now)
    )
    user.onboarded_at = None
    user.deleted_at = now
    user.data_since = now
    user.points = 0
    user.see_pref = SeePref.BOTH
    user.see_provinces = None
