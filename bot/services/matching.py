"""Which quizzes a user may be dealt or open, and picking one at random.

Attempt rules:
- A user may answer the same quiz up to `max_attempts` times (admin setting, default 2).
- Passing a quiz ends it (and the owner's other quizzes stop being dealt: already unlocked).
- An admin-revoked attempt ends the user's chances on that quiz.
- The random feed only deals quizzes the user has never tried; retries happen from the
  history list, saved list or a share link.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, case, desc, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, Block, Bookmark, Quiz, QuizStatus, SeePref, Skip, User
from bot.provinces import clean_selection


def _fresh(column: Any, since: datetime | None) -> list[Any]:
    """After an account deletion the user starts fresh: their older rows don't count any more."""
    return [column > since] if since is not None else []


def _attempts_on_quiz(uid: int, since: datetime | None) -> Any:
    return (
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == uid, Attempt.quiz_id == Quiz.id, *_fresh(Attempt.created_at, since))
        .scalar_subquery()
    )


def connected_with(uid: int, owner_id: Any) -> Any:
    """EXISTS: `uid` passed a quiz of `owner_id` and still has that connection in their list."""
    return exists().where(
        Attempt.user_id == uid,
        Attempt.owner_id == owner_id,
        Attempt.passed.is_(True),
        Attempt.contact_shared.is_(True),
        Attempt.revoked_at.is_(None),
        Attempt.user_hidden_at.is_(None),
    )


def eligibility_conditions(
    user: User,
    *,
    now: datetime,
    max_attempts: int,
    random_feed: bool,
    skip_cooldown_days: int | None = None,
) -> list[Any]:
    """SQL conditions over (Quiz JOIN User as owner).

    random_feed=True: only never-tried quizzes, the user's sex filter, skips and bookmarks applied.
    random_feed=False (start, retry, history, saved, share link): attempts left, no sex filter.
    """
    uid = user.id
    since = user.data_since  # set when the account was deleted: older attempts/skips don't count
    mine = and_(Attempt.user_id == uid, Attempt.quiz_id == Quiz.id, *_fresh(Attempt.created_at, since))
    conds: list[Any] = [
        Quiz.status == QuizStatus.ACTIVE,
        Quiz.owner_id != uid,
        User.is_banned.is_(False),
        User.deleted_at.is_(None),
        User.onboarded_at.is_not(None),
        # An admin revoked this user's result on this quiz → no more chances on it.
        ~exists().where(Attempt.user_id == uid, Attempt.quiz_id == Quiz.id, Attempt.revoked_at.is_not(None)),
        # Pass limit reached (the quiz pauses itself then; this also covers the moment in between).
        or_(Quiz.pass_limit.is_(None), Quiz.round_passes < Quiz.pass_limit),
        # Blocked in either direction.
        ~exists().where(
            or_(
                and_(Block.user_id == uid, Block.blocked_id == Quiz.owner_id),
                and_(Block.user_id == Quiz.owner_id, Block.blocked_id == uid),
            )
        ),
    ]
    if random_feed:
        conds.append(Quiz.is_public.is_(True))  # private quizzes are only opened through their link
        # People the user is already connected with are not offered again (through any of their
        # quizzes), unless the user removed that connection. Opened directly (link, history, saved),
        # their quizzes can still be taken: the card says they're already connected.
        conds.append(~connected_with(uid, Quiz.owner_id))
        conds.append(~exists().where(mine))
        conds.append(
            ~exists().where(
                Bookmark.user_id == uid, Bookmark.quiz_id == Quiz.id, Bookmark.removed_at.is_(None)
            )
        )
        if user.see_pref in (SeePref.MALE, SeePref.FEMALE):
            conds.append(User.sex == user.see_pref)
        if provinces := clean_selection(user.see_provinces):  # empty = all provinces
            conds.append(User.province.in_(provinces))
        if skip_cooldown_days:
            skipped_after = now - timedelta(days=skip_cooldown_days)
            if since is not None:  # stored times may come back without a timezone (SQLite)
                skipped_after = max(skipped_after, since if since.tzinfo else since.replace(tzinfo=UTC))
            conds.append(
                ~exists().where(Skip.user_id == uid, Skip.quiz_id == Quiz.id, Skip.skipped_at > skipped_after)
            )
    else:
        conds.append(_attempts_on_quiz(uid, since) < max_attempts)
    return conds


async def pick_random_quiz(
    session: AsyncSession, user: User, *, skip_cooldown_days: int, exclude_ids: Sequence[int] = ()
) -> tuple[Quiz, User] | None:
    """A random quiz matching the user's filters; `exclude_ids` = quizzes already in the current line."""
    conds = eligibility_conditions(
        user, now=datetime.now(UTC), max_attempts=1, random_feed=True, skip_cooldown_days=skip_cooldown_days
    )
    if exclude_ids:
        conds.append(Quiz.id.not_in(list(exclude_ids)))
    stmt = (
        select(Quiz, User).join(User, User.id == Quiz.owner_id).where(*conds).order_by(func.random()).limit(1)
    )
    row = (await session.execute(stmt)).first()
    return (row[0], row[1]) if row else None


async def get_eligible_quiz(
    session: AsyncSession, user: User, quiz_id: int, *, max_attempts: int
) -> tuple[Quiz, User] | None:
    """Server-side check before showing/starting/finishing/saving (callback data is untrusted)."""
    conds = eligibility_conditions(user, now=datetime.now(UTC), max_attempts=max_attempts, random_feed=False)
    stmt = select(Quiz, User).join(User, User.id == Quiz.owner_id).where(Quiz.id == quiz_id, *conds)
    row = (await session.execute(stmt)).first()
    return (row[0], row[1]) if row else None


async def attempts_used(session: AsyncSession, user: User, quiz_id: int) -> int:
    """The user's tries on this quiz since they (last) signed up."""
    stmt = (
        select(func.count())
        .select_from(Attempt)
        .where(
            Attempt.user_id == user.id,
            Attempt.quiz_id == quiz_id,
            *_fresh(Attempt.created_at, user.data_since),
        )
    )
    return int((await session.execute(stmt)).scalar_one())


async def attempts_ever(session: AsyncSession, user_id: int, quiz_id: int) -> int:
    """All tries, including those before an account deletion (attempt numbers stay unique)."""
    stmt = (
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == user_id, Attempt.quiz_id == quiz_id)
    )
    return int((await session.execute(stmt)).scalar_one())


async def bookmarked_quizzes(
    session: AsyncSession, user: User, *, max_attempts: int, limit: int = 50
) -> list[tuple[Quiz, User]]:
    """Saved quizzes that are still answerable (paused/deleted/blocked/used-up ones are filtered out)."""
    conds = eligibility_conditions(user, now=datetime.now(UTC), max_attempts=max_attempts, random_feed=False)
    stmt = (
        select(Quiz, User)
        .join(User, User.id == Quiz.owner_id)
        .join(
            Bookmark,
            and_(Bookmark.quiz_id == Quiz.id, Bookmark.user_id == user.id, Bookmark.removed_at.is_(None)),
        )
        .where(*conds)
        .order_by(desc(Bookmark.created_at))
        .limit(limit)
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()]


@dataclass(frozen=True)
class HistoryRow:
    quiz: Quiz
    owner: User
    tries: int
    passed: bool
    revoked: bool
    best: int
    last_at: datetime
    can_retry: bool


async def history(
    session: AsyncSession, user: User, *, max_attempts: int, limit: int = 20
) -> list[HistoryRow]:
    """Quizzes the user answered, newest first, with whether they can answer again."""
    agg = (
        select(
            Attempt.quiz_id.label("quiz_id"),
            func.count().label("tries"),
            func.max(
                case(
                    (
                        and_(
                            Attempt.passed.is_(True),
                            Attempt.revoked_at.is_(None),
                            Attempt.user_hidden_at.is_(None),
                        ),
                        1,
                    ),
                    else_=0,
                )
            ).label("passed"),
            func.max(case((Attempt.revoked_at.is_not(None), 1), else_=0)).label("revoked"),
            func.max(Attempt.correct_count).label("best"),
            func.max(Attempt.created_at).label("last_at"),
        )
        .where(
            Attempt.user_id == user.id,
            *([Attempt.created_at > user.data_since] if user.data_since else []),
        )
        .group_by(Attempt.quiz_id)
        .subquery()
    )
    stmt = (
        select(Quiz, User, agg.c.tries, agg.c.passed, agg.c.revoked, agg.c.best, agg.c.last_at)
        .join(agg, agg.c.quiz_id == Quiz.id)
        .join(User, User.id == Quiz.owner_id)
        .order_by(desc(agg.c.last_at))
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    out: list[HistoryRow] = []
    for quiz, owner, tries, passed, revoked, best, last_at in rows:
        can_retry = (
            not passed
            and not revoked
            and int(tries) < max_attempts
            and await get_eligible_quiz(session, user, quiz.id, max_attempts=max_attempts) is not None
        )
        out.append(
            HistoryRow(
                quiz, owner, int(tries), bool(passed), bool(revoked), int(best or 0), last_at, can_retry
            )
        )
    return out
