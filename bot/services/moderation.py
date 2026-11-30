"""Admin actions on users and quizzes (used by the web dashboard)."""

from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Quiz, QuizStatus, Sex, User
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
