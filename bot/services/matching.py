"""Which quizzes a user may be dealt, and picking one at random.

Rule: each user can answer a given quiz only ONCE, ever (also enforced by a DB unique constraint).
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, desc, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, Block, Bookmark, Quiz, QuizStatus, SeePref, Skip, User


def eligibility_conditions(
    user: User,
    *,
    now: datetime,
    skip_cooldown_days: int | None,
    exclude_bookmarked: bool,
) -> list[Any]:
    """SQL conditions over (Quiz JOIN User as owner).

    skip_cooldown_days=None ignores skips. exclude_bookmarked hides saved quizzes from the random feed
    (they live in the user's bookmark list instead).
    """
    uid = user.id
    conds: list[Any] = [
        Quiz.status == QuizStatus.ACTIVE,
        Quiz.owner_id != uid,
        User.is_banned.is_(False),
        User.deleted_at.is_(None),
        User.onboarded_at.is_not(None),
        # One attempt per quiz per user, forever.
        ~exists().where(Attempt.user_id == uid, Attempt.quiz_id == Quiz.id),
        # Already unlocked this owner (through any of their quizzes) → don't deal them again.
        ~exists().where(
            Attempt.user_id == uid,
            Attempt.owner_id == Quiz.owner_id,
            Attempt.passed.is_(True),
            Attempt.revoked_at.is_(None),
        ),
        # Blocked in either direction.
        ~exists().where(
            or_(
                and_(Block.user_id == uid, Block.blocked_id == Quiz.owner_id),
                and_(Block.user_id == Quiz.owner_id, Block.blocked_id == uid),
            )
        ),
    ]
    if user.see_pref in (SeePref.MALE, SeePref.FEMALE):
        conds.append(User.sex == user.see_pref)
    if skip_cooldown_days is not None and skip_cooldown_days > 0:
        since = now - timedelta(days=skip_cooldown_days)
        conds.append(~exists().where(Skip.user_id == uid, Skip.quiz_id == Quiz.id, Skip.skipped_at > since))
    if exclude_bookmarked:
        conds.append(~exists().where(Bookmark.user_id == uid, Bookmark.quiz_id == Quiz.id))
    return conds


async def pick_random_quiz(
    session: AsyncSession, user: User, *, skip_cooldown_days: int
) -> tuple[Quiz, User] | None:
    conds = eligibility_conditions(
        user, now=datetime.now(UTC), skip_cooldown_days=skip_cooldown_days, exclude_bookmarked=True
    )
    stmt = (
        select(Quiz, User).join(User, User.id == Quiz.owner_id).where(*conds).order_by(func.random()).limit(1)
    )
    row = (await session.execute(stmt)).first()
    return (row[0], row[1]) if row else None


async def get_eligible_quiz(session: AsyncSession, user: User, quiz_id: int) -> tuple[Quiz, User] | None:
    """Server-side re-check before starting/finishing/saving (callback data is untrusted)."""
    conds = eligibility_conditions(
        user, now=datetime.now(UTC), skip_cooldown_days=None, exclude_bookmarked=False
    )
    stmt = select(Quiz, User).join(User, User.id == Quiz.owner_id).where(Quiz.id == quiz_id, *conds)
    row = (await session.execute(stmt)).first()
    return (row[0], row[1]) if row else None


async def bookmarked_quizzes(session: AsyncSession, user: User, limit: int = 50) -> list[tuple[Quiz, User]]:
    """User's saved quizzes that are still answerable (paused/deleted/blocked ones are filtered out)."""
    conds = eligibility_conditions(
        user, now=datetime.now(UTC), skip_cooldown_days=None, exclude_bookmarked=False
    )
    stmt = (
        select(Quiz, User)
        .join(User, User.id == Quiz.owner_id)
        .join(Bookmark, and_(Bookmark.quiz_id == Quiz.id, Bookmark.user_id == user.id))
        .where(*conds)
        .order_by(desc(Bookmark.created_at))
        .limit(limit)
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()]
