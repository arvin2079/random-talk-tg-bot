from datetime import UTC, datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, Block, Bookmark, Question, Quiz, SeePref, Skip, User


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
    """Remove personal data. The row is kept as a tombstone (ban state, sex lock, referral integrity)."""
    uid = user.id
    quiz_ids = select(Quiz.id).where(Quiz.owner_id == uid).scalar_subquery()
    await session.execute(delete(Attempt).where(or_(Attempt.user_id == uid, Attempt.owner_id == uid)))
    await session.execute(delete(Skip).where(or_(Skip.user_id == uid, Skip.quiz_id.in_(quiz_ids))))
    await session.execute(
        delete(Bookmark).where(or_(Bookmark.user_id == uid, Bookmark.quiz_id.in_(quiz_ids)))
    )
    await session.execute(delete(Question).where(Question.quiz_id.in_(quiz_ids)))
    await session.execute(delete(Quiz).where(Quiz.owner_id == uid))
    await session.execute(delete(Block).where(Block.user_id == uid))
    await session.execute(
        update(User)
        .where(User.id == uid)
        .values(
            username=None,
            first_name=None,
            bio=None,
            onboarded_at=None,
            points=0,
            see_pref=SeePref.BOTH,
            deleted_at=datetime.now(UTC),
        )
    )
