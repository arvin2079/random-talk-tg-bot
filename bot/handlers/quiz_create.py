"""Creating a quiz: name → reward (show my Telegram ID, or anonymous) → prize items → capacity →
questions one by one (free text or multiple choice) → pass mark → publish.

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
from bot.config import Config
from bot.db.models import (
    CHOICE_MAX_LEN,
    MAX_CHOICES,
    MAX_PRIZES,
    MAX_TAKERS_LIMIT,
    MIN_CHOICES,
    TITLE_MAX_LEN,
    AssetKind,
    Quiz,
    QuizStatus,
    User,
)
from bot.handlers import editor_views as ev
from bot.keyboards.callbacks import CreateCb
from bot.keyboards.editor import (
    correct_kb,
    create_answer_kb,
    create_capacity_kb,
    create_contact_kb,
    create_fix_q_kb,
    create_message_kb,
    create_prize_kb,
    create_question_kb,
    create_visibility_kb,
    options_progress_kb,
    setk_kb,
    title_kb,
)
from bot.keyboards.quiz import choices_block
from bot.repo import assets as asset_repo
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.services import panel
from bot.services.normalize import normalize_answer
from bot.services.text import TextError, validate_text
from bot.states import CreateQuiz
from bot.views import fa, text_error

router = Router(name="quiz_create")


async def begin_create(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    limit = await rs.user_int(user, "max_active_quizzes")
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
    await _ask_message(message, state, rs, edit=False)


# ---------------------------------------------------------------- the card's message (optional)
async def _ask_message(message: Message, state: FSMContext, rs: RuntimeSettings, *, edit: bool) -> None:
    await state.set_state(CreateQuiz.message)
    text = S.CREATE_ASK_MESSAGE.format(max=fa(await rs.get_int("bio_max_len")))
    if edit:
        await message.edit_text(text, reply_markup=create_message_kb())
    else:
        await message.answer(text, reply_markup=create_message_kb())


@router.message(CreateQuiz.message)
async def on_quiz_message(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    quiz = await _owned_quiz(session, state, user)
    if quiz is None:
        await state.clear()
        await message.answer(S.NOT_FOUND)
        return
    text, err = await check_quiz_message(message, rs)
    if err:
        await message.answer(err)
        return
    quiz.message = text
    await session.flush()
    await _ask_contact(message, state, edit=False)


@router.callback_query(CreateQuiz.message, CreateCb.filter(F.action == "nomsg"))
async def on_no_quiz_message(cb: CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await _ask_contact(cb.message, state, edit=True)


async def check_quiz_message(message: Message, rs: RuntimeSettings) -> tuple[str, str | None]:
    """The card message typed by the owner → (clean text, error or None). Shared with the editor."""
    if not message.text:
        return "", S.SEND_TEXT_ONLY
    hi = await rs.get_int("bio_max_len")
    text, err = validate_text(message.text, min_len=2, max_len=hi, forbid_links=True)
    return text, (text_error(err, min_len=2, max_len=hi) if err else None)


# ---------------------------------------------------------------- reward: Telegram ID or anonymous
async def _ask_contact(message: Message, state: FSMContext, *, edit: bool) -> None:
    await state.set_state(CreateQuiz.contact)
    if edit:
        await message.edit_text(S.CREATE_ASK_CONTACT, reply_markup=create_contact_kb())
    else:
        await message.answer(S.CREATE_ASK_CONTACT, reply_markup=create_contact_kb())


@router.callback_query(CreateQuiz.contact, CreateCb.filter(F.action == "contact"))
async def on_contact(
    cb: CallbackQuery, callback_data: CreateCb, state: FSMContext, user: User, session: AsyncSession
) -> None:
    quiz = await _owned_quiz(session, state, user)
    await cb.answer()
    if quiz is None or not isinstance(cb.message, Message):
        return
    quiz.share_contact = bool(callback_data.value)
    await session.flush()
    await _show_prizes(cb.message, state, session, quiz, edit=True)


# ---------------------------------------------------------------- prize items (optional unless anonymous)
async def _show_prizes(
    message: Message, state: FSMContext, session: AsyncSession, quiz: Quiz, *, edit: bool
) -> None:
    await state.set_state(CreateQuiz.prize)
    items = await asset_repo.prizes(session, quiz.id)
    required = not quiz.share_contact
    mx = fa(MAX_PRIZES)
    if not items:
        text = (S.CREATE_ASK_PRIZE_REQUIRED if required else S.CREATE_ASK_PRIZE).format(max=mx)
    else:
        fmt = S.CREATE_PRIZES_FULL if len(items) >= MAX_PRIZES else S.CREATE_PRIZES_SO_FAR
        text = fmt.format(k=fa(len(items)), max=mx, items=ev.prize_items(items))
    kb = create_prize_kb(len(items), required=required)
    if edit:
        await message.edit_text(text, reply_markup=kb)
        await state.update_data(prompt_id=message.message_id)
        return
    old = (await state.get_data()).get("prompt_id")
    sent = await message.answer(text, reply_markup=kb)
    if isinstance(old, int) and message.bot is not None:
        await panel.strip_buttons(message.bot, message.chat.id, old)
    await state.update_data(prompt_id=sent.message_id)


@router.message(CreateQuiz.prize)
async def on_prize(
    message: Message, state: FSMContext, user: User, session: AsyncSession, config: Config | None = None
) -> None:
    quiz = await _owned_quiz(session, state, user)
    if quiz is None:
        await state.clear()
        await message.answer(S.NOT_FOUND)
        return
    if await ev.prize_count(session, quiz) >= MAX_PRIZES:
        await message.answer(S.PRIZES_MAX.format(max=fa(MAX_PRIZES)))
        return
    archive = config.archive_chat_id if config else None
    err = await ev.store_asset(message, session, quiz, user, AssetKind.PRIZE, archive)
    if err:
        await message.answer(err)
        return
    await _show_prizes(message, state, session, quiz, edit=False)


@router.callback_query(CreateQuiz.prize, CreateCb.filter(F.action == "prizeundo"))
async def on_prize_undo(cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession) -> None:
    quiz = await _owned_quiz(session, state, user)
    await cb.answer()
    if quiz is None or not isinstance(cb.message, Message):
        return
    items = await asset_repo.prizes(session, quiz.id)
    if items:
        await asset_repo.remove_item(session, quiz.id, items[-1].id, by="owner")
    await _show_prizes(cb.message, state, session, quiz, edit=True)


@router.callback_query(CreateQuiz.prize, CreateCb.filter(F.action == "prizedone"))
async def on_prize_done(cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession) -> None:
    quiz = await _owned_quiz(session, state, user)
    if quiz is None or not isinstance(cb.message, Message):
        await cb.answer()
        return
    if not quiz.share_contact and await ev.prize_count(session, quiz) == 0:
        await cb.answer(S.NEED_REWARD, show_alert=True)
        return
    await cb.answer()
    await _ask_budget(cb.message, state, edit=True)


# ---------------------------------------------------------------- capacity
async def _ask_budget(message: Message, state: FSMContext, *, edit: bool) -> None:
    await state.set_state(CreateQuiz.budget)
    if edit:
        await message.edit_text(S.CREATE_ASK_BUDGET, reply_markup=create_capacity_kb())
        await state.update_data(prompt_id=message.message_id)
    else:
        sent = await message.answer(S.CREATE_ASK_BUDGET, reply_markup=create_capacity_kb())
        await state.update_data(prompt_id=sent.message_id)


@router.callback_query(CreateQuiz.budget, CreateCb.filter(F.action == "cap"))
async def on_budget_button(
    cb: CallbackQuery,
    callback_data: CreateCb,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
) -> None:
    quiz = await _owned_quiz(session, state, user)
    await cb.answer()
    if (
        quiz is None
        or not isinstance(cb.message, Message)
        or not 0 <= callback_data.value <= MAX_TAKERS_LIMIT
    ):
        return
    await _set_budget(cb.message, state, session, rs, quiz, callback_data.value or None)


@router.message(CreateQuiz.budget)
async def on_budget_text(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    quiz = await _owned_quiz(session, state, user)
    if quiz is None:
        await state.clear()
        await message.answer(S.NOT_FOUND)
        return
    n = ev.parse_capacity(message.text or "")
    if n is None:
        await message.answer(S.BUDGET_BAD.format(max=fa(MAX_TAKERS_LIMIT)))
        return
    await _set_budget(message, state, session, rs, quiz, n)


async def _set_budget(
    message: Message, state: FSMContext, session: AsyncSession, rs: RuntimeSettings, quiz: Quiz, n: int | None
) -> None:
    quiz.pass_limit = n
    await session.flush()
    prompt_id = (await state.get_data()).get("prompt_id")
    if isinstance(prompt_id, int) and message.bot is not None:
        await panel.strip_buttons(message.bot, message.chat.id, prompt_id)
    await _ask_visibility(message, state, edit=False)


# ---------------------------------------------------------------- public (random feed) or private (link only)
async def _ask_visibility(message: Message, state: FSMContext, *, edit: bool) -> None:
    await state.set_state(CreateQuiz.visibility)
    if edit:
        await message.edit_text(S.CREATE_ASK_VISIBILITY, reply_markup=create_visibility_kb())
        await state.update_data(prompt_id=message.message_id)
    else:
        sent = await message.answer(S.CREATE_ASK_VISIBILITY, reply_markup=create_visibility_kb())
        await state.update_data(prompt_id=sent.message_id)


@router.callback_query(CreateQuiz.visibility, CreateCb.filter(F.action == "vis"))
async def on_visibility(
    cb: CallbackQuery,
    callback_data: CreateCb,
    state: FSMContext,
    user: User,
    session: AsyncSession,
    rs: RuntimeSettings,
) -> None:
    quiz = await _owned_quiz(session, state, user)
    await cb.answer()
    if quiz is None or not isinstance(cb.message, Message):
        return
    quiz.is_public = bool(callback_data.value)
    await session.flush()
    await cb.message.edit_reply_markup(reply_markup=None)
    await ask_question_text(cb.message, state, rs, n=1, user=user)


@router.callback_query(CreateQuiz.prize, CreateCb.filter(F.action == "back"))
@router.callback_query(CreateQuiz.budget, CreateCb.filter(F.action == "back"))
@router.callback_query(CreateQuiz.visibility, CreateCb.filter(F.action == "back"))
async def on_step_back(
    cb: CallbackQuery, callback_data: CreateCb, state: FSMContext, user: User, session: AsyncSession
) -> None:
    quiz = await _owned_quiz(session, state, user)
    await cb.answer()
    if quiz is None or not isinstance(cb.message, Message):
        return
    if callback_data.value == 3:  # visibility → pass limit
        await _ask_budget(cb.message, state, edit=True)
    elif callback_data.value == 2:  # capacity → prizes
        await _show_prizes(cb.message, state, session, quiz, edit=True)
    else:  # prizes → Telegram ID / anonymous
        await _ask_contact(cb.message, state, edit=True)


# Per-question scratch data, reset whenever a new question starts.
_FRESH: dict[str, Any] = {
    "pending_q": None,
    "pending_choices": None,
    "fixing_q": None,  # step to return to after fixing the question text
    "fix_qid": None,  # the saved question being corrected (updated in place)
    "prev_answer": None,
    "mode": "new",
}


async def ask_question_text(
    message: Message, state: FSMContext, rs: RuntimeSettings, *, n: int, user: User | None = None
) -> None:
    await state.set_state(CreateQuiz.question)
    await state.update_data(n=n, **_FRESH)
    max_q = await rs.user_int(user, "max_questions")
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
    data = await state.get_data()
    await state.update_data(pending_q=text, fixing_q=None)
    if data.get("fixing_q"):
        await _return_to_step(message, state, data["fixing_q"], edit=False)
        return
    await _ask_answer(message, state, edit=False)


async def _ask_answer(message: Message, state: FSMContext, *, edit: bool) -> None:
    await state.set_state(CreateQuiz.answer)
    data = await state.get_data()
    n = int(data.get("n") or 1)
    text = S.CREATE_ASK_ANSWER.format(n=fa(n))
    prev = data.get("prev_answer")
    if data.get("fix_qid"):
        text = S.CREATE_FIX_LAST.format(n=fa(n), q=escape(data.get("pending_q") or "")) + "\n\n" + text
        if prev:
            text += "\n\n" + S.CREATE_PREV_ANSWER.format(a=escape(prev))
    kb = create_answer_kb(keep_answer=bool(prev))
    if edit:
        await message.edit_text(text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)


async def _return_to_step(message: Message, state: FSMContext, step: str, *, edit: bool) -> None:
    options: list[str] = (await state.get_data()).get("pending_choices") or []
    if step == "choices":
        await state.set_state(CreateQuiz.choices)
        await _show_options(message, options, edit=edit, fix_q=True)
    elif step == "correct":
        await _ask_correct(message, state, options, edit=edit, fix_q=True)
    else:
        await _ask_answer(message, state, edit=edit)


_STEP_OF = {
    CreateQuiz.answer.state: "answer",
    CreateQuiz.choices.state: "choices",
    CreateQuiz.correct.state: "correct",
}


@router.callback_query(CreateQuiz.answer, CreateCb.filter(F.action == "fixq"))
@router.callback_query(CreateQuiz.choices, CreateCb.filter(F.action == "fixq"))
@router.callback_query(CreateQuiz.correct, CreateCb.filter(F.action == "fixq"))
async def on_fix_question(cb: CallbackQuery, state: FSMContext) -> None:
    """Typo in the question just sent: send it again, then carry on from the same step."""
    data = await state.get_data()
    await cb.answer()
    if not isinstance(cb.message, Message) or not data.get("pending_q") or data.get("mode") == "convert":
        return
    await state.update_data(fixing_q=_STEP_OF.get(await state.get_state() or "", "answer"))
    await state.set_state(CreateQuiz.question)
    await cb.message.edit_text(_fix_q_text(data), reply_markup=create_fix_q_kb())


def _fix_q_text(data: dict[str, Any]) -> str:
    n = int(data.get("n") or 1)
    return S.CREATE_FIX_Q.format(n=fa(n), q=escape(data.get("pending_q") or ""))


@router.callback_query(CreateQuiz.question, CreateCb.filter(F.action == "keepq"))
async def on_keep_question(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    await cb.answer()
    if isinstance(cb.message, Message) and data.get("fixing_q"):
        await state.update_data(fixing_q=None)
        await _return_to_step(cb.message, state, data["fixing_q"], edit=True)


@router.callback_query(CreateQuiz.question, CreateCb.filter(F.action == "fixlast"))
async def on_fix_last(cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession) -> None:
    """Reopen the question just saved; saving it again updates it in place (nothing is lost on leaving)."""
    quiz = await _owned_quiz(session, state, user)
    questions = await quiz_repo.get_questions(session, quiz.id) if quiz else []
    await cb.answer()
    if not isinstance(cb.message, Message) or not questions:
        return
    q = questions[-1]
    await state.update_data(
        n=len(questions),
        pending_q=q.text,
        pending_choices=list(q.choices) if q.choices else None,
        fixing_q=None,
        fix_qid=q.id,
        prev_answer=None if q.choices else q.answer,
        mode="new",
    )
    if q.choices:
        await _ask_correct(cb.message, state, list(q.choices), edit=True, fix_q=True)
    else:
        await _ask_answer(cb.message, state, edit=True)


@router.callback_query(CreateQuiz.answer, CreateCb.filter(F.action == "keepans"))
async def on_keep_answer(
    cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    data = await state.get_data()
    quiz = await _owned_quiz(session, state, user)
    await cb.answer()
    if not isinstance(cb.message, Message) or quiz is None or not data.get("prev_answer"):
        return
    await cb.message.edit_reply_markup(reply_markup=None)
    await _save_pending(session, state, quiz, data["prev_answer"], None)
    await _after_question(cb.message, state, session, rs, quiz)


async def _save_pending(
    session: AsyncSession, state: FSMContext, quiz: Quiz, answer: str, choices: list[str] | None
) -> None:
    """Add the pending question, or update the saved one being corrected."""
    data = await state.get_data()
    text = data.get("pending_q") or ""
    question = await quiz_repo.get_question(session, quiz, int(data.get("fix_qid") or 0))
    if question is None:
        await quiz_repo.add_question(session, quiz, text, answer, choices)
        return
    question.text, question.answer, question.choices = text, answer, choices
    await session.flush()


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
    await _save_pending(session, state, quiz, answer, None)
    await _after_question(message, state, session, rs, quiz)


async def _after_question(
    message: Message, state: FSMContext, session: AsyncSession, rs: RuntimeSettings, quiz: Quiz
) -> None:
    n = quiz.question_count
    max_q = await rs.user_int(await session.get(User, quiz.owner_id), "max_questions")
    if n >= max_q:
        await message.answer(S.CREATE_MAX_REACHED.format(n=fa(n), max=fa(max_q)))
        await _finish(message, state, session, quiz, edit=False)
        return
    await state.set_state(CreateQuiz.question)
    await state.update_data(n=n + 1, **_FRESH)
    await message.answer(
        S.CREATE_Q_SAVED.format(n=fa(n), next=fa(n + 1)), reply_markup=create_question_kb(True, last=n)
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
    await _show_options(message, prefill or [], edit=edit, fix_q=mode == "new")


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


async def _show_options(
    message: Message, options: list[str], *, edit: bool, fix_q: bool = False, note: str = ""
) -> None:
    text = (f"{note}\n\n" if note else "") + _options_text(options)
    kb = options_progress_kb(len(options), fix_q=fix_q)
    if edit:
        await message.edit_text(text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)


async def _ask_correct(
    message: Message, state: FSMContext, options: list[str], *, edit: bool, fix_q: bool = False
) -> None:
    await state.set_state(CreateQuiz.correct)
    data = await state.get_data()
    text = S.CREATE_ASK_CORRECT + "\n\n" + choices_block(options)
    if data.get("fix_qid"):
        n = int(data.get("n") or 1)
        text = S.CREATE_FIX_LAST.format(n=fa(n), q=escape(data.get("pending_q") or "")) + "\n\n" + text
    kb = correct_kb(options, fix_q=fix_q)
    if edit:
        await message.edit_text(text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)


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
    data = await state.get_data()
    fix_q = data.get("mode") != "convert"
    options: list[str] = list(data.get("pending_choices") or [])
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
        await _ask_correct(message, state, options, edit=False, fix_q=fix_q)
        return
    await _show_options(message, options, edit=False, fix_q=fix_q)


@router.callback_query(CreateQuiz.choices, CreateCb.filter(F.action == "optdone"))
async def on_options_done(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    options: list[str] = data.get("pending_choices") or []
    if len(options) < MIN_CHOICES:
        await cb.answer(S.ED_MIN_OPTIONS.format(min=fa(MIN_CHOICES)), show_alert=True)
        return
    await cb.answer()
    if isinstance(cb.message, Message):
        await _ask_correct(cb.message, state, options, edit=True, fix_q=data.get("mode") != "convert")


@router.callback_query(CreateQuiz.choices, CreateCb.filter(F.action == "optundo"))
@router.callback_query(CreateQuiz.correct, CreateCb.filter(F.action == "optundo"))
async def on_option_undo(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    options: list[str] = list(data.get("pending_choices") or [])
    removed = options.pop() if options else ""
    await state.update_data(pending_choices=options)
    await state.set_state(CreateQuiz.choices)
    await cb.answer()
    if isinstance(cb.message, Message):
        note = S.CREATE_OPTION_REMOVED.format(o=escape(removed)) if removed else ""
        await _show_options(cb.message, options, edit=True, fix_q=data.get("mode") != "convert", note=note)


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
    await _save_pending(session, state, quiz, correct, options)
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


async def resume_create(
    message: Message,
    state: FSMContext,
    rs: RuntimeSettings,
    session: AsyncSession | None = None,
    user: User | None = None,
) -> None:
    """«▶️ ادامه» after a menu tap mid-creation: repeat the prompt of the current step."""
    current = await state.get_state()
    data = await state.get_data()
    n = int(data.get("n") or 1)
    if current == CreateQuiz.title.state:
        await message.answer(S.CREATE_ASK_TITLE.format(max=fa(TITLE_MAX_LEN)), reply_markup=title_kb())
    elif current == CreateQuiz.message.state:
        await _ask_message(message, state, rs, edit=False)
    elif current == CreateQuiz.contact.state:
        await _ask_contact(message, state, edit=False)
    elif current == CreateQuiz.prize.state and session is not None and user is not None:
        quiz = await _owned_quiz(session, state, user)
        if quiz is not None:
            await _show_prizes(message, state, session, quiz, edit=False)
    elif current == CreateQuiz.budget.state:
        await _ask_budget(message, state, edit=False)
    elif current == CreateQuiz.visibility.state:
        await _ask_visibility(message, state, edit=False)
    elif current == CreateQuiz.question.state and data.get("fixing_q"):
        await message.answer(_fix_q_text(data), reply_markup=create_fix_q_kb())
    elif current == CreateQuiz.question.state:
        await ask_question_text(message, state, rs, n=n, user=user)
    elif current in _STEP_OF:
        await _return_to_step(message, state, _STEP_OF[current], edit=False)


@router.callback_query(CreateCb.filter())
async def stale(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)
