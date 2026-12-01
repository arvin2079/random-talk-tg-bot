"""Screens of the quiz editor (text + keyboard), shared by quiz creation and «کوییزهای من»."""

from html import escape

from aiogram.types import InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import AssetKind, Question, Quiz, QuizStatus
from bot.keyboards.editor import asset_kb, option_kb, question_kb, quiz_kb
from bot.keyboards.quiz import choices_block
from bot.repo import assets as asset_repo
from bot.repo import quizzes as quiz_repo
from bot.views import fa, quiz_title, short

View = tuple[str, InlineKeyboardMarkup]


async def quiz_view(session: AsyncSession, quiz: Quiz, note: str = "") -> View:
    questions = await quiz_repo.get_questions(session, quiz.id)
    lines = [
        S.ED_QUIZ_LINE.format(i=fa(n), icon="🔘" if q.choices else "✍️", q=short(q.text, 70))
        for n, q in enumerate(questions, start=1)
    ]
    text = S.ED_QUIZ.format(
        title=quiz_title(quiz),
        status=S.STATUS.get(quiz.status, quiz.status),
        k=fa(quiz.min_correct),
        n=fa(len(questions)),
        attempts=fa(quiz.attempts_count),
        passes=fa(quiz.passes_count),
        questions="\n".join(lines) if lines else S.ED_NO_QUESTIONS,
    )
    if quiz.status == QuizStatus.DRAFT:
        text += S.ED_DRAFT_HINT
    elif lines:
        text += S.ED_EDIT_HINT
    return (f"{note}\n\n" if note else "") + text, quiz_kb(quiz, questions)


async def question_view(session: AsyncSession, quiz: Quiz, q: Question, note: str = "") -> View:
    questions = await quiz_repo.get_questions(session, quiz.id)
    index = next((n for n, x in enumerate(questions) if x.id == q.id), 0)
    if q.choices:
        kind, answer = S.ED_KIND_MC, choices_block(q.choices, correct=q.answer)
    else:
        kind, answer = S.ED_KIND_TEXT, S.ED_TEXT_ANSWER.format(a=escape(q.answer))
    text = S.ED_QUESTION.format(
        i=fa(index + 1), n=fa(len(questions)), kind=kind, q=escape(q.text), answer=answer
    )
    return (f"{note}\n\n" if note else "") + text, question_kb(quiz, q, index, len(questions))


async def option_view(session: AsyncSession, quiz: Quiz, q: Question, o: int) -> View:
    questions = await quiz_repo.get_questions(session, quiz.id)
    index = next((n for n, x in enumerate(questions) if x.id == q.id), 0)
    choice = (q.choices or [""])[o]
    state = S.ED_OPTION_IS_CORRECT if choice == q.answer else S.ED_OPTION_NOT_CORRECT
    text = S.ED_OPTION.format(o=fa(o + 1), i=fa(index + 1), text=escape(choice), state=state)
    return text, option_kb(quiz, q, o)


KINDS = (AssetKind.BANNER, AssetKind.PRIZE)  # EdCb.o: 0 = banner, 1 = prize


async def asset_view(session: AsyncSession, quiz: Quiz, which: int, note: str = "") -> View:
    asset = await asset_repo.current(session, quiz.id, KINDS[which])
    if asset is None:
        state = S.ASSET_NONE
    else:
        state = S.ASSET_STATE.get(asset.media, asset.media)
        detail = asset.file_name or (asset.text if asset.media == "text" else None)
        if detail:
            state += f" — <i>{escape(detail[:80])}</i>"
    text = (S.ED_BANNER if which == 0 else S.ED_PRIZE).format(state=state)
    return (f"{note}\n\n" if note else "") + text, asset_kb(quiz, which, asset is not None)


async def show(target: Message, view: View, *, edit: bool) -> Message | None:
    text, markup = view
    if edit:
        await target.edit_text(text, reply_markup=markup)
        return None
    return await target.answer(text, reply_markup=markup)
