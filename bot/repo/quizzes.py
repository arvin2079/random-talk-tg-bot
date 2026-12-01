import secrets
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Question, Quiz, QuizStatus, User


def new_share_code() -> str:
    """~48 random bits, URL/start-param safe ([A-Za-z0-9_-])."""
    return secrets.token_urlsafe(6)


async def get_by_share_code(session: AsyncSession, code: str) -> Quiz | None:
    if not code or len(code) > 16:
        return None
    stmt = select(Quiz).where(Quiz.share_code == code, Quiz.status != QuizStatus.DELETED)
    return (await session.execute(stmt)).scalar_one_or_none()


async def count_live(session: AsyncSession, owner_id: int) -> int:
    stmt = (
        select(func.count())
        .select_from(Quiz)
        .where(Quiz.owner_id == owner_id, Quiz.status != QuizStatus.DELETED)
    )
    return int((await session.execute(stmt)).scalar_one())


async def create_quiz(
    session: AsyncSession,
    owner_id: int,
    items: Sequence[tuple[str, str] | tuple[str, str, list[str] | None]],
    min_correct: int,
) -> Quiz:
    """items: (question, answer) or (question, correct choice, choices) for multiple choice."""
    if not items or not 1 <= min_correct <= len(items):
        raise ValueError("invalid quiz")
    quiz = Quiz(
        owner_id=owner_id,
        min_correct=min_correct,
        question_count=len(items),
        status=QuizStatus.ACTIVE,
        share_code=new_share_code(),
    )
    session.add(quiz)
    await session.flush()
    for pos, item in enumerate(items, start=1):
        text, answer = item[0], item[1]
        choices = list(item[2]) if len(item) > 2 and item[2] else None
        if choices is not None and answer not in choices:
            raise ValueError("correct choice must be one of the choices")
        session.add(Question(quiz_id=quiz.id, position=pos, text=text, answer=answer, choices=choices))
    await session.flush()
    return quiz


async def list_owned(session: AsyncSession, owner_id: int) -> list[Quiz]:
    stmt = (
        select(Quiz)
        .where(Quiz.owner_id == owner_id, Quiz.status != QuizStatus.DELETED)
        .order_by(Quiz.id.desc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_owned(session: AsyncSession, quiz_id: int, owner_id: int) -> Quiz | None:
    """Ownership check: returns None unless the quiz belongs to owner_id and isn't deleted."""
    stmt = select(Quiz).where(
        Quiz.id == quiz_id, Quiz.owner_id == owner_id, Quiz.status != QuizStatus.DELETED
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_questions(session: AsyncSession, quiz_id: int) -> list[Question]:
    stmt = select(Question).where(Question.quiz_id == quiz_id).order_by(Question.position)
    return list((await session.execute(stmt)).scalars().all())


async def soft_delete(session: AsyncSession, quiz: Quiz) -> None:
    """Hidden from users everywhere; the quiz, its questions and answers stay in the DB."""
    quiz.status = QuizStatus.DELETED
    quiz.deleted_at = datetime.now(UTC)


async def hide_all_of(session: AsyncSession, owner_id: int) -> None:
    await session.execute(
        update(Quiz)
        .where(Quiz.owner_id == owner_id, Quiz.status.in_([QuizStatus.ACTIVE, QuizStatus.PAUSED]))
        .values(status=QuizStatus.HIDDEN)
    )


async def unhide_all_of(session: AsyncSession, owner_id: int) -> None:
    await session.execute(
        update(Quiz)
        .where(Quiz.owner_id == owner_id, Quiz.status == QuizStatus.HIDDEN)
        .values(status=QuizStatus.ACTIVE)
    )


async def admin_list(
    session: AsyncSession, *, status: str | None, offset: int, limit: int
) -> tuple[list[tuple[Quiz, User]], int]:
    """All quizzes with their owners, newest first (admin view). Returns (page, total)."""
    conds = [Quiz.status == status] if status else [Quiz.status != QuizStatus.DELETED]
    total = int((await session.execute(select(func.count()).select_from(Quiz).where(*conds))).scalar_one())
    stmt = (
        select(Quiz, User)
        .join(User, User.id == Quiz.owner_id)
        .where(*conds)
        .order_by(Quiz.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [(r[0], r[1]) for r in (await session.execute(stmt)).all()], total
