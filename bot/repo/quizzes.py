import secrets
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import QUIZ_ID_FILL, QUIZ_ID_MAX, QUIZ_ID_MIN, Question, Quiz, QuizStatus, User


def quiz_id_ceiling(count: int) -> int:
    """The top of the random-id range for `count` existing quizzes: 999_999, then one more digit
    each time the range would be more than 1/QUIZ_ID_FILL full."""
    top = QUIZ_ID_MAX
    while (count + 1) * QUIZ_ID_FILL > top - QUIZ_ID_MIN:
        top = top * 10 + 9
    return top


async def new_quiz_id(session: AsyncSession) -> int:
    """A random, unused quiz id: ids are shown to users and mustn't give away the count or the order.
    The range is kept at most ~10% full, so each try finds a free id with ≥90% chance; after a few
    unlucky tries it widens anyway, so this never loops for long."""
    count = int((await session.execute(select(func.count()).select_from(Quiz))).scalar_one())
    top = quiz_id_ceiling(count)
    for attempt in range(64):
        if attempt and attempt % 8 == 0:
            top = top * 10 + 9
        candidate = QUIZ_ID_MIN + secrets.randbelow(top - QUIZ_ID_MIN + 1)
        if await session.get(Quiz, candidate) is None:
            return candidate
    raise RuntimeError("could not find a free quiz id")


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
        .where(Quiz.owner_id == owner_id, Quiz.status != QuizStatus.DELETED, Quiz.deleted_at.is_(None))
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
        id=await new_quiz_id(session),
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
        .where(Quiz.owner_id == owner_id, Quiz.status != QuizStatus.DELETED, Quiz.deleted_at.is_(None))
        .order_by(Quiz.id.desc())
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_owned(session: AsyncSession, quiz_id: int, owner_id: int) -> Quiz | None:
    """Ownership check: returns None unless the quiz belongs to owner_id and isn't deleted."""
    stmt = select(Quiz).where(
        Quiz.id == quiz_id,
        Quiz.owner_id == owner_id,
        Quiz.status != QuizStatus.DELETED,
        Quiz.deleted_at.is_(None),
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_questions(session: AsyncSession, quiz_id: int) -> list[Question]:
    """The quiz's live questions in order (questions removed in the editor are kept but skipped)."""
    stmt = (
        select(Question)
        .where(Question.quiz_id == quiz_id, Question.deleted_at.is_(None))
        .order_by(Question.position, Question.id)
    )
    return list((await session.execute(stmt)).scalars().all())


# ---------------------------------------------------------------- editing (drafts and published quizzes)
async def create_draft(session: AsyncSession, owner_id: int, title: str | None) -> Quiz:
    quiz = Quiz(
        id=await new_quiz_id(session),
        owner_id=owner_id,
        title=title,
        min_correct=1,
        question_count=0,
        status=QuizStatus.DRAFT,
        share_code=new_share_code(),
    )
    session.add(quiz)
    await session.flush()
    return quiz


async def get_question(session: AsyncSession, quiz: Quiz, question_id: int) -> Question | None:
    """A live question of this quiz (ownership of the quiz is checked by the caller)."""
    q = await session.get(Question, question_id)
    if q is None or q.quiz_id != quiz.id or q.deleted_at is not None:
        return None
    return q


async def _renumber(session: AsyncSession, quiz: Quiz) -> list[Question]:
    questions = await get_questions(session, quiz.id)
    for pos, q in enumerate(questions, start=1):
        q.position = pos
    quiz.question_count = len(questions)
    quiz.min_correct = max(1, min(quiz.min_correct, len(questions) or 1))
    await session.flush()
    return questions


async def add_question(
    session: AsyncSession, quiz: Quiz, text: str, answer: str, choices: list[str] | None = None
) -> Question:
    if choices is not None and answer not in choices:
        raise ValueError("correct choice must be one of the choices")
    questions = await get_questions(session, quiz.id)
    q = Question(quiz_id=quiz.id, position=len(questions) + 1, text=text, answer=answer, choices=choices)
    session.add(q)
    await session.flush()
    await _renumber(session, quiz)
    return q


async def delete_question(session: AsyncSession, quiz: Quiz, question: Question) -> None:
    """Soft: hidden from the quiz, kept in the DB (old attempts still refer to it)."""
    question.deleted_at = datetime.now(UTC)
    await session.flush()
    await _renumber(session, quiz)


async def move_question(session: AsyncSession, quiz: Quiz, question: Question, delta: int) -> bool:
    questions = await get_questions(session, quiz.id)
    i = next((n for n, q in enumerate(questions) if q.id == question.id), -1)
    j = i + delta
    if i < 0 or not 0 <= j < len(questions):
        return False
    questions[i], questions[j] = questions[j], questions[i]
    for pos, q in enumerate(questions, start=1):
        q.position = pos
    await session.flush()
    return True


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
