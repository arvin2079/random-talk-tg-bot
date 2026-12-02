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


async def count_referrals(session: AsyncSession, user_id: int, since: datetime | None = None) -> int:
    """Friends who joined with this user's link (only since `since`: the user's last signup)."""
    stmt = (
        select(func.count())
        .select_from(User)
        .where(
            User.referred_by == user_id,
            User.referral_credited.is_(True),
            *([User.created_at > since] if since is not None else []),
        )
    )
    return int((await session.execute(stmt)).scalar_one())


async def delete_account(session: AsyncSession, user: User) -> None:
    """Soft account deletion: nothing is removed from the DB, but for the user (and everyone else)
    the account, its quizzes, connections and saved items are gone. Signing up again starts fully
    fresh: the profile is asked again from scratch (the old one is kept in users.past_profiles), and
    older attempts, skips and invites no longer count (users.data_since).
    Kept on purpose: bans, blocks, reports, admin-revoked results and today's quota (anti-abuse)."""
    now = datetime.now(UTC)
    uid = user.id
    # Admin-hidden quizzes keep that status for the record; deleted_at hides them from the owner.
    await session.execute(
        update(Quiz)
        .where(Quiz.owner_id == uid, Quiz.deleted_at.is_(None), Quiz.status != QuizStatus.HIDDEN)
        .values(status=QuizStatus.DELETED, deleted_at=now)
    )
    await session.execute(
        update(Quiz).where(Quiz.owner_id == uid, Quiz.deleted_at.is_(None)).values(deleted_at=now)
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
    snapshot = {
        "deleted_at": now.isoformat(),
        "sex": user.sex,
        "province": user.province,
        "display_name": user.display_name,
        "bio": user.bio,
        "see_pref": user.see_pref,
        "see_provinces": user.see_provinces,
        "referral_bonus": user.referral_bonus,
        "onboarded_at": user.onboarded_at.isoformat() if user.onboarded_at else None,
    }
    user.past_profiles = [*(user.past_profiles or []), snapshot]  # new list: JSON change is tracked
    user.onboarded_at = None
    user.deleted_at = now
    user.data_since = now
    user.sex = None
    user.province = None
    user.display_name = None
    user.bio = None
    user.see_pref = SeePref.BOTH
    user.see_provinces = None
    user.referral_bonus = 0  # referral_credited/referred_by stay: a friend can't be credited twice
