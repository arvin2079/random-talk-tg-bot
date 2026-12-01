"""Creating a quiz: name → questions one by one (free text or multiple choice) → pass mark → publish.

Everything is saved as a draft quiz as it goes, so the user can open the editor at any point to change
earlier questions, and nothing is lost when they leave. The option-by-option step is shared with the
editor (adding options / converting a question to multiple choice).
"""

from html import escape
from typing import Any

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import CHOICE_MAX_LEN, MAX_CHOICES, MIN_CHOICES, TITLE_MAX_LEN, Quiz, QuizStatus, User
from bot.handlers import editor_views as ev
from bot.keyboards.callbacks import CreateCb
from bot.keyboards.editor import (
    correct_kb,
    create_answer_kb,
    create_question_kb,
    options_progress_kb,
    setk_kb,
    title_kb,
)
from bot.keyboards.quiz import choices_block
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.services.normalize import normalize_answer
from bot.services.text import TextError, validate_text
from bot.states import CreateQuiz
from bot.views import fa, text_error

router = Router(name="quiz_create")


async def begin_create(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    limit = await rs.get_int("max_active_quizzes")
    if await quiz_repo.count_live(session, user.id) >= limit:
        await message.answer(S.CREATE_LIMIT.format(n=fa(limit)))
        return
    await state.clear()
    await state.set_state(CreateQuiz.title)
    await message.answer(S.CREATE_GUIDE)
    await message.answer(S.CREATE_ASK_TITLE.format(max=fa(TITLE_MAX_LEN)), reply_markup=title_kb())


async def _owned_quiz(session: AsyncSession, state: FSMContext, user: User) -> Quiz | None:
    quiz_id = int((await state.get_data()).get("quiz_id") or 0)
    return await quiz_repo.get_owned(session, quiz_id, user.id) if quiz_id else None


# ---------------------------------------------------------------- name
@router.message(CreateQuiz.title)
async def on_title(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    title, err = validate_text(message.text.replace("\n", " "), max_len=TITLE_MAX_LEN, forbid_links=True)
    if err:
        await message.answer(text_error(err, max_len=TITLE_MAX_LEN))
        return
    await _start_questions(message, state, user, session, rs, title)


@router.callback_query(CreateQuiz.title, CreateCb.filter(F.action == "notitle"))
async def on_no_title(
    cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
        await _start_questions(cb.message, state, user, session, rs, None)


async def _start_questions(
    message: Message,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
    title: str | None,
) -> None:
    quiz = await quiz_repo.create_draft(session, user.id, title)
    await state.update_data(quiz_id=quiz.id, from_editor=False)
    await ask_question_text(message, state, rs, n=1)


async def ask_question_text(message: Message, state: FSMContext, rs: RuntimeSettings, *, n: int) -> None:
    await state.set_state(CreateQuiz.question)
    await state.update_data(n=n, pending_q=None, pending_choices=None)
    max_q = await rs.get_int("max_questions")
    await message.answer(
        S.CREATE_ASK_Q.format(n=fa(n), max=fa(max_q)), reply_markup=create_question_kb(n > 1)
    )


# ---------------------------------------------------------------- question and free-text answer
@router.message(CreateQuiz.question)
async def on_question(message: Message, state: FSMContext, rs: RuntimeSettings) -> None:
    hi = await rs.get_int("question_max_len")
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    text, err = validate_text(message.text, min_len=3, max_len=hi, forbid_links=True)
    if err:
        await message.answer(text_error(err, min_len=3, max_len=hi))
        return
    n = int((await state.get_data()).get("n") or 1)
    await state.update_data(pending_q=text)
    await state.set_state(CreateQuiz.answer)
    await message.answer(S.CREATE_ASK_ANSWER.format(n=fa(n)), reply_markup=create_answer_kb())


@router.message(CreateQuiz.answer)
async def on_answer(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    hi = await rs.get_int("answer_max_len")
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    answer, err = validate_text(message.text, min_len=1, max_len=hi, forbid_links=False)
    if err:
        await message.answer(text_error(err, min_len=1, max_len=hi))
        return
    pending = (await state.get_data()).get("pending_q")
    quiz = await _owned_quiz(session, state, user)
    if not pending or quiz is None:
        await state.clear()
        await message.answer(S.NOT_FOUND)
        return
    await quiz_repo.add_question(session, quiz, pending, answer)
    await _after_question(message, state, session, rs, quiz)


async def _after_question(
    message: Message, state: FSMContext, session: AsyncSession, rs: RuntimeSettings, quiz: Quiz
) -> None:
    n = quiz.question_count
    max_q = await rs.get_int("max_questions")
    if n >= max_q:
        await message.answer(S.CREATE_MAX_REACHED.format(n=fa(n), max=fa(max_q)))
        await _finish(message, state, session, quiz, edit=False)
        return
    await state.set_state(CreateQuiz.question)
    await state.update_data(n=n + 1, pending_q=None, pending_choices=None)
    await message.answer(
        S.CREATE_Q_SAVED.format(n=fa(n), next=fa(n + 1)), reply_markup=create_question_kb(True)
    )


# ---------------------------------------------------------------- options, one by one
async def start_options(
    message: Message,
    state: FSMContext,
    *,
    mode: str,
    quiz_id: int,
    question_id: int = 0,
    prefill: list[str] | None = None,
    edit: bool = False,
) -> None:
    """mode "new": options for the question being created; "convert": turn an existing free-text
    question into multiple choice (its answer is prefilled as the first option)."""
    await state.set_state(CreateQuiz.choices)
    await state.update_data(
        mode=mode, quiz_id=quiz_id, question_id=question_id, pending_choices=prefill or []
    )
    await _show_options(message, prefill or [], edit=edit)


def _options_text(options: list[str]) -> str:
    if not options:
        return S.CREATE_ASK_OPTION_FIRST.format(len=fa(CHOICE_MAX_LEN), min=fa(MIN_CHOICES))
    k = len(options)
    if k >= MAX_CHOICES:
        nxt = S.CREATE_OPTIONS_FULL.format(max=fa(MAX_CHOICES))
    elif k < MIN_CHOICES:
        nxt = S.CREATE_OPTION_NEXT_MIN.format(n=fa(k + 1), min=fa(MIN_CHOICES))
    else:
        nxt = S.CREATE_OPTION_NEXT.format(n=fa(k + 1), left=fa(MAX_CHOICES - k))
    return S.CREATE_OPTIONS_PROGRESS.format(
        k=fa(k), max=fa(MAX_CHOICES), options=choices_block(options), next=nxt
    )


async def _show_options(message: Message, options: list[str], *, edit: bool) -> None:
    text, kb = _options_text(options), options_progress_kb(len(options))
    if edit:
        await message.edit_text(text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)


async def _ask_correct(message: Message, state: FSMContext, options: list[str], *, edit: bool) -> None:
    await state.set_state(CreateQuiz.correct)
    text = S.CREATE_ASK_CORRECT + "\n\n" + choices_block(options)
    if edit:
        await message.edit_text(text, reply_markup=correct_kb(options))
    else:
        await message.answer(text, reply_markup=correct_kb(options))


@router.callback_query(CreateQuiz.answer, CreateCb.filter(F.action == "mc"))
async def on_make_mc(cb: CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        quiz_id = int((await state.get_data()).get("quiz_id") or 0)
        await start_options(cb.message, state, mode="new", quiz_id=quiz_id, edit=True)


def check_option(raw: str, existing: list[str]) -> tuple[str, str | None]:
    """One option → (text, error message or None)."""
    text, err = validate_text(raw.replace("\n", " "), min_len=1, max_len=CHOICE_MAX_LEN, forbid_links=True)
    if err is TextError.TOO_LONG:
        return text, S.CREATE_CHOICES_LONG.format(len=fa(CHOICE_MAX_LEN))
    if err:
        return text, text_error(err, max_len=CHOICE_MAX_LEN)
    if normalize_answer(text) in {normalize_answer(o) for o in existing}:
        return text, S.CREATE_CHOICES_DUP
    return text, None


@router.message(CreateQuiz.choices)
async def on_option(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    options: list[str] = list((await state.get_data()).get("pending_choices") or [])
    # One option per message; several lines at once are accepted as several options.
    for line in [x for x in message.text.split("\n") if x.strip()] or [message.text]:
        if len(options) >= MAX_CHOICES:
            break
        text, err = check_option(line, options)
        if err:
            await message.answer(err)
            break
        options.append(text)
    await state.update_data(pending_choices=options)
    if len(options) >= MAX_CHOICES:
        await _ask_correct(message, state, options, edit=False)
        return
    await _show_options(message, options, edit=False)


@router.callback_query(CreateQuiz.choices, CreateCb.filter(F.action == "optdone"))
async def on_options_done(cb: CallbackQuery, state: FSMContext) -> None:
    options: list[str] = (await state.get_data()).get("pending_choices") or []
    if len(options) < MIN_CHOICES:
        await cb.answer(S.ED_MIN_OPTIONS.format(min=fa(MIN_CHOICES)), show_alert=True)
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await _ask_correct(cb.message, state, options, edit=True)


@router.callback_query(CreateQuiz.choices, CreateCb.filter(F.action == "optundo"))
@router.callback_query(CreateQuiz.correct, CreateCb.filter(F.action == "optundo"))
async def on_option_undo(cb: CallbackQuery, state: FSMContext) -> None:
    options: list[str] = list((await state.get_data()).get("pending_choices") or [])
    if options:
        options.pop()
    await state.update_data(pending_choices=options)
    await state.set_state(CreateQuiz.choices)
    await cb.answer()
    if isinstance(cb.message, Message):
        await _show_options(cb.message, options, edit=True)


@router.callback_query(CreateQuiz.correct, CreateCb.filter(F.action == "correct"))
async def on_correct(
    cb: CallbackQuery,
    callback_data: CreateCb,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
) -> None:
    data = await state.get_data()
    options: list[str] = data.get("pending_choices") or []
    await cb.answer()
    quiz = await _owned_quiz(session, state, user)
    if not isinstance(cb.message, Message) or quiz is None or not 0 <= callback_data.value < len(options):
        return
    correct = options[callback_data.value]
    if data.get("mode") == "convert":
        question = await quiz_repo.get_question(session, quiz, int(data.get("question_id") or 0))
        await state.clear()
        if question is None:
            return
        question.choices, question.answer = options, correct
        await session.flush()
        await ev.show(cb.message, await ev.question_view(session, quiz, question, S.ED_SAVED), edit=True)
        return
    pending = data.get("pending_q")
    if not pending:
        return
    await cb.message.edit_text(f"{S.CREATE_ASK_CORRECT}\n\n" + S.PREVIEW_CHOICE.format(c=escape(correct)))
    await quiz_repo.add_question(session, quiz, pending, correct, options)
    await _after_question(cb.message, state, session, rs, quiz)


# ---------------------------------------------------------------- finish / review / cancel
async def _finish(
    message: Message, state: FSMContext, session: AsyncSession, quiz: Quiz, *, edit: bool
) -> None:
    """Questions done: drafts choose the pass mark next; published quizzes go back to the editor."""
    await state.clear()
    if quiz.status == QuizStatus.DRAFT and quiz.question_count > 1:
        text = S.CREATE_ASK_K.format(n=fa(quiz.question_count))
        if edit:
            await message.edit_text(text, reply_markup=setk_kb(quiz))
        else:
            await message.answer(text, reply_markup=setk_kb(quiz))
        return
    await ev.show(message, await ev.quiz_view(session, quiz), edit=edit)


@router.callback_query(CreateQuiz.question, CreateCb.filter(F.action == "finish"))
async def on_finish(cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession) -> None:
    quiz = await _owned_quiz(session, state, user)
    if quiz is None or not isinstance(cb.message, Message):
        await cb.answer()
        return
    if quiz.question_count == 0:
        await cb.answer(S.ED_NEED_QUESTION, show_alert=True)
        return
    await cb.answer()
    await _finish(cb.message, state, session, quiz, edit=True)


@router.callback_query(CreateCb.filter(F.action == "review"))
async def on_review(cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession) -> None:
    quiz = await _owned_quiz(session, state, user)
    await state.clear()
    await cb.answer()
    if quiz is not None and isinstance(cb.message, Message):
        await ev.show(cb.message, await ev.quiz_view(session, quiz), edit=True)


@router.callback_query(CreateCb.filter(F.action == "cancel"))
async def on_cancel(cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession) -> None:
    data: dict[str, Any] = await state.get_data()
    in_flow = (await state.get_state() or "").startswith("CreateQuiz:")
    quiz = await _owned_quiz(session, state, user) if in_flow else None
    if in_flow:
        await state.clear()
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    if quiz is None:
        await cb.message.edit_text(S.CREATE_CANCELLED)
        return
    if data.get("mode") == "convert":  # back to the question being converted, unchanged
        question = await quiz_repo.get_question(session, quiz, int(data.get("question_id") or 0))
        if question is not None:
            await ev.show(cb.message, await ev.question_view(session, quiz, question), edit=True)
            return
    if data.get("from_editor") or quiz.status != QuizStatus.DRAFT:
        await ev.show(cb.message, await ev.quiz_view(session, quiz), edit=True)
        return
    if quiz.question_count == 0:
        await quiz_repo.soft_delete(session, quiz)  # an empty draft isn't worth keeping
        await cb.message.edit_text(S.CREATE_CANCELLED)
        return
    await cb.message.edit_text(S.CREATE_DRAFT_KEPT)


async def resume_create(message: Message, state: FSMContext, rs: RuntimeSettings) -> None:
    """«▶️ ادامه» after a menu tap mid-creation: repeat the prompt of the current step."""
    current = await state.get_state()
    data = await state.get_data()
    n = int(data.get("n") or 1)
    if current == CreateQuiz.title.state:
        await message.answer(S.CREATE_ASK_TITLE.format(max=fa(TITLE_MAX_LEN)), reply_markup=title_kb())
    elif current == CreateQuiz.question.state:
        await ask_question_text(message, state, rs, n=n)
    elif current == CreateQuiz.answer.state:
        await message.answer(S.CREATE_ASK_ANSWER.format(n=fa(n)), reply_markup=create_answer_kb())
    elif current == CreateQuiz.choices.state:
        await _show_options(message, data.get("pending_choices") or [], edit=False)
    elif current == CreateQuiz.correct.state:
        await _ask_correct(message, state, data.get("pending_choices") or [], edit=False)


@router.callback_query(CreateCb.filter())
async def stale(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)
