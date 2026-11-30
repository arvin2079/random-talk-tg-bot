from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, desc, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, User


async def unlocked_by(session: AsyncSession, user_id: int, limit: int = 20) -> list[tuple[User, Attempt]]:
    """People whose quiz this user passed."""
    stmt = (
        select(User, Attempt)
        .join(User, User.id == Attempt.owner_id)
        .where(
            Attempt.user_id == user_id,
            Attempt.passed.is_(True),
            Attempt.revoked_at.is_(None),
            Attempt.user_hidden_at.is_(None),  # the answerer removed it from their list
            User.deleted_at.is_(None),
        )
        .order_by(desc(Attempt.created_at))
        .limit(limit)
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()]


async def unlocked_me(session: AsyncSession, user_id: int, limit: int = 20) -> list[tuple[User, Attempt]]:
    """People who passed this user's quizzes."""
    stmt = (
        select(User, Attempt)
        .join(User, User.id == Attempt.user_id)
        .where(
            Attempt.owner_id == user_id,
            Attempt.passed.is_(True),
            Attempt.revoked_at.is_(None),
            Attempt.owner_hidden_at.is_(None),  # the quiz owner removed it from their list
            User.deleted_at.is_(None),
        )
        .order_by(desc(Attempt.created_at))
        .limit(limit)
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()]


async def are_connected(session: AsyncSession, a: int, b: int) -> bool:
    """True if one of them passed the other's quiz (used to authorize block/report)."""
    stmt = select(
        exists().where(
            Attempt.passed.is_(True),
            Attempt.revoked_at.is_(None),
            or_(
                and_(Attempt.user_id == a, Attempt.owner_id == b),
                and_(Attempt.user_id == b, Attempt.owner_id == a),
            ),
        )
    )
    return bool((await session.execute(stmt)).scalar())


async def weekly_top_unlockers(session: AsyncSession, limit: int = 10) -> list[tuple[int, int]]:
    since = datetime.now(UTC) - timedelta(days=7)
    stmt = (
        select(Attempt.user_id, func.count().label("n"))
        .join(User, User.id == Attempt.user_id)
        .where(
            Attempt.passed.is_(True),
            Attempt.revoked_at.is_(None),
            Attempt.created_at > since,
            User.deleted_at.is_(None),
        )
        .group_by(Attempt.user_id)
        .order_by(desc("n"))
        .limit(limit)
    )
    return [(r[0], int(r[1])) for r in (await session.execute(stmt)).all()]


async def top_points(session: AsyncSession, limit: int = 10) -> list[tuple[int, int]]:
    stmt = (
        select(User.id, User.points)
        .where(User.deleted_at.is_(None), User.is_banned.is_(False), User.points > 0)
        .order_by(desc(User.points))
        .limit(limit)
    )
    return [(r[0], int(r[1])) for r in (await session.execute(stmt)).all()]


async def user_rank(session: AsyncSession, points: int) -> int:
    stmt = select(func.count()).select_from(User).where(User.points > points, User.deleted_at.is_(None))
    return int((await session.execute(stmt)).scalar_one()) + 1


async def for_quiz(session: AsyncSession, quiz_id: int) -> list[tuple[Attempt, User]]:
    """All attempts on a quiz with the answering user (admin view)."""
    stmt = (
        select(Attempt, User)
        .join(User, User.id == Attempt.user_id)
        .where(Attempt.quiz_id == quiz_id)
        .order_by(desc(Attempt.created_at))
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()]


async def by_user(session: AsyncSession, user_id: int, limit: int = 100) -> list[Attempt]:
    """Quizzes this user answered (admin view)."""
    stmt = select(Attempt).where(Attempt.user_id == user_id).order_by(desc(Attempt.created_at)).limit(limit)
    return list((await session.execute(stmt)).scalars().all())


async def hide_connection(session: AsyncSession, attempt_id: int, viewer_id: int) -> bool:
    """Soft-remove a connection from the viewer's own list. Returns False if it isn't theirs."""
    from datetime import UTC, datetime

    attempt = await session.get(Attempt, attempt_id)
    if attempt is None:
        return False
    now = datetime.now(UTC)
    if attempt.user_id == viewer_id:
        attempt.user_hidden_at = attempt.user_hidden_at or now
    elif attempt.owner_id == viewer_id:
        attempt.owner_hidden_at = attempt.owner_hidden_at or now
    else:
        return False
    return True
