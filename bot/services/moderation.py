"""Admin actions on users and quizzes (used by the web dashboard)."""

from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Attempt, Quiz, QuizStatus, Sex, User
from bot.repo import quizzes as quiz_repo
from bot.repo import reports as report_repo


async def ban(session: AsyncSession, user: User) -> None:
    user.is_banned = True
    await quiz_repo.hide_all_of(session, user.id)
    await report_repo.resolve(session, user.id, "actioned")


async def unban(session: AsyncSession, user: User) -> None:
    user.is_banned = False
    await quiz_repo.unhide_all_of(session, user.id)


async def set_sex(session: AsyncSession, user: User, sex: str) -> None:
    if sex not in Sex.ALL:
        raise ValueError("invalid sex")
    user.sex = sex


async def dismiss_reports(session: AsyncSession, user: User) -> None:
    await report_repo.resolve(session, user.id, "dismissed")
    if not user.is_banned:
        await quiz_repo.unhide_all_of(session, user.id)


async def delete_quiz(session: AsyncSession, quiz: Quiz) -> None:
    if quiz.status != QuizStatus.DELETED:
        await quiz_repo.soft_delete(session, quiz)


async def revoke_attempt(session: AsyncSession, attempt: Attempt) -> bool:
    """Admin revokes a user's result on a quiz.

    The unlock disappears from both people's lists, and the user
    still can't answer that quiz again (one attempt per quiz). Returns False if already revoked.
    Note: the contact message Telegram already delivered can't be un-sent.
    """
    if attempt.revoked_at is not None:
        return False
    attempt.revoked_at = datetime.now(UTC)
    if attempt.passed:
        await session.execute(
            update(Quiz).where(Quiz.id == attempt.quiz_id).values(passes_count=Quiz.passes_count - 1)
        )
    return True


async def set_quiz_hidden(session: AsyncSession, quiz: Quiz, hidden: bool) -> None:
    if quiz.status == QuizStatus.DELETED:
        return
    if hidden:
        quiz.status = QuizStatus.HIDDEN
    elif quiz.status == QuizStatus.HIDDEN:
        quiz.status = QuizStatus.ACTIVE
