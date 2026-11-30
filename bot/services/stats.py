from datetime import UTC, datetime, timedelta
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, Bookmark, Quiz, QuizStatus, Report, Sex, User


async def collect(session: AsyncSession, redis: Redis, day_key: str) -> dict[str, int]:
    since = datetime.now(UTC) - timedelta(hours=24)

    async def count(model: Any, *conds: Any) -> int:
        stmt = select(func.count()).select_from(model).where(*conds)
        return int((await session.execute(stmt)).scalar_one())

    alive = User.deleted_at.is_(None)
    onboarded = User.onboarded_at.is_not(None)
    ai_calls = await redis.get(f"ai:calls:{day_key}")
    return {
        "users": await count(User),
        "users_today": await count(User, User.created_at > since),
        "onboarded": await count(User, alive, onboarded),
        "male": await count(User, alive, onboarded, User.sex == Sex.MALE),
        "female": await count(User, alive, onboarded, User.sex == Sex.FEMALE),
        "banned": await count(User, User.is_banned.is_(True)),
        "bot_blocked": await count(User, User.bot_blocked.is_(True)),
        "active_quizzes": await count(Quiz, Quiz.status == QuizStatus.ACTIVE),
        "hidden_quizzes": await count(Quiz, Quiz.status == QuizStatus.HIDDEN),
        "attempts": await count(Attempt),
        "attempts_today": await count(Attempt, Attempt.created_at > since),
        "passes": await count(Attempt, Attempt.passed.is_(True), Attempt.revoked_at.is_(None)),
        "passes_today": await count(
            Attempt, Attempt.passed.is_(True), Attempt.revoked_at.is_(None), Attempt.created_at > since
        ),
        "bookmarks": await count(Bookmark, Bookmark.removed_at.is_(None)),
        "open_reports": await count(Report, Report.status == "open"),
        "ai_calls_today": int(ai_calls or 0),
    }
