from typing import Any

from sqlalchemy import and_, desc, exists, or_, select, update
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
            Attempt.contact_shared.is_(True),
            Attempt.revoked_at.is_(None),
            Attempt.user_hidden_at.is_(None),  # the answerer removed it from their list
            User.deleted_at.is_(None),
        )
        .order_by(desc(Attempt.created_at))
    )
    return _one_per_person(await session.execute(stmt.limit(limit * 5)), limit)


async def unlocked_me(session: AsyncSession, user_id: int, limit: int = 20) -> list[tuple[User, Attempt]]:
    """People who passed this user's quizzes."""
    stmt = (
        select(User, Attempt)
        .join(User, User.id == Attempt.user_id)
        .where(
            Attempt.owner_id == user_id,
            Attempt.passed.is_(True),
            Attempt.contact_shared.is_(True),
            Attempt.revoked_at.is_(None),
            Attempt.owner_hidden_at.is_(None),  # the quiz owner removed it from their list
            User.deleted_at.is_(None),
        )
        .order_by(desc(Attempt.created_at))
    )
    return _one_per_person(await session.execute(stmt.limit(limit * 5)), limit)


def _one_per_person(result: Any, limit: int) -> list[tuple[User, Attempt]]:
    """Newest connection per person: passing someone's quiz again doesn't list them twice."""
    out: list[tuple[User, Attempt]] = []
    seen: set[int] = set()
    for u, a in result.all():
        if u.id not in seen:
            seen.add(u.id)
            out.append((u, a))
    return out[:limit]


async def are_connected(session: AsyncSession, a: int, b: int) -> bool:
    """True if one of them passed the other's quiz (used to authorize block/report)."""
    stmt = select(
        exists().where(
            Attempt.passed.is_(True),
            Attempt.contact_shared.is_(True),
            Attempt.revoked_at.is_(None),
            or_(
                and_(Attempt.user_id == a, Attempt.owner_id == b),
                and_(Attempt.user_id == b, Attempt.owner_id == a),
            ),
        )
    )
    return bool((await session.execute(stmt)).scalar())


async def for_quiz(session: AsyncSession, quiz_id: int) -> list[tuple[Attempt, User]]:
    """All attempts on a quiz with the answering user (admin view)."""
    stmt = (
        select(Attempt, User)
        .join(User, User.id == Attempt.user_id)
        .where(Attempt.quiz_id == quiz_id)
        .order_by(desc(Attempt.created_at))
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()]


async def of_quiz(session: AsyncSession, quiz_id: int, limit: int = 5000) -> list[tuple[Attempt, User]]:
    """Attempts on a quiz with the answering user, newest first (the creator's insights)."""
    stmt = (
        select(Attempt, User)
        .join(User, User.id == Attempt.user_id)
        .where(Attempt.quiz_id == quiz_id)
        .order_by(desc(Attempt.created_at), desc(Attempt.id))
        .limit(limit)
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()]


async def get_on_quiz(session: AsyncSession, quiz_id: int, attempt_id: int) -> tuple[Attempt, User] | None:
    row = (
        await session.execute(
            select(Attempt, User)
            .join(User, User.id == Attempt.user_id)
            .where(Attempt.id == attempt_id, Attempt.quiz_id == quiz_id)
        )
    ).first()
    return (row[0], row[1]) if row else None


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
    # Every passed attempt between the two (one listed row may stand for several) is hidden together.
    if attempt.user_id == viewer_id:
        await session.execute(
            update(Attempt)
            .where(
                Attempt.user_id == viewer_id,
                Attempt.owner_id == attempt.owner_id,
                Attempt.passed.is_(True),
                Attempt.user_hidden_at.is_(None),
            )
            .values(user_hidden_at=now)
        )
    elif attempt.owner_id == viewer_id:
        await session.execute(
            update(Attempt)
            .where(
                Attempt.owner_id == viewer_id,
                Attempt.user_id == attempt.user_id,
                Attempt.passed.is_(True),
                Attempt.owner_hidden_at.is_(None),
            )
            .values(owner_hidden_at=now)
        )
    else:
        return False
    return True
