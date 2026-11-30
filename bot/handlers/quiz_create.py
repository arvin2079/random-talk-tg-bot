from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import User
from bot.keyboards.callbacks import CreateCb
from bot.keyboards.main import main_menu
from bot.keyboards.quiz import create_cancel_kb, create_next_kb, k_kb, preview_kb
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.services.text import validate_text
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
    await state.set_state(CreateQuiz.question)
    await state.update_data(items=[])
    max_q = await rs.get_int("max_questions")
    await message.answer(S.CREATE_GUIDE)
    await message.answer(S.CREATE_INTRO.format(max=fa(max_q)), reply_markup=create_cancel_kb())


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
    items = (await state.get_data()).get("items", [])
    await state.update_data(pending_q=text)
    await state.set_state(CreateQuiz.answer)
    await message.answer(S.CREATE_ASK_ANSWER.format(n=fa(len(items) + 1)), reply_markup=create_cancel_kb())


@router.message(CreateQuiz.answer)
async def on_answer(message: Message, state: FSMContext, rs: RuntimeSettings) -> None:
    hi = await rs.get_int("answer_max_len")
    if not message.text:
        await message.answer(S.SEND_TEXT_ONLY)
        return
    answer, err = validate_text(message.text, min_len=1, max_len=hi, forbid_links=False)
    if err:
        await message.answer(text_error(err, min_len=1, max_len=hi))
        return
    data = await state.get_data()
    pending = data.get("pending_q")
    if not pending:
        await state.set_state(CreateQuiz.question)
        return
    items: list[list[str]] = data.get("items", [])
    items.append([pending, answer])
    await state.update_data(items=items, pending_q=None)

    max_q = await rs.get_int("max_questions")
    if len(items) >= max_q:
        await message.answer(S.CREATE_MAX_REACHED.format(max=fa(max_q)))
        await _ask_k(message, state, len(items))
        return
    await state.set_state(CreateQuiz.question)
    await message.answer(S.CREATE_ASK_NEXT.format(n=fa(len(items))), reply_markup=create_next_kb())


def _preview_text(items: list[list[str]], k: int) -> str:
    rows = "\n".join(
        S.PREVIEW_ITEM.format(i=fa(i), q=escape(q), a=escape(a)) for i, (q, a) in enumerate(items, start=1)
    )
    return S.CREATE_PREVIEW.format(items=rows, k=fa(k), n=fa(len(items)))


async def resume_create(message: Message, state: FSMContext, rs: RuntimeSettings) -> None:
    """«▶️ ادامه» after a menu tap mid-creation: repeat the prompt of the current step."""
    current = await state.get_state()
    data = await state.get_data()
    items: list[list[str]] = data.get("items", [])
    if current == CreateQuiz.question.state:
        if items:
            await message.answer(S.CREATE_RESUME.format(n=fa(len(items) + 1)), reply_markup=create_next_kb())
        else:
            max_q = await rs.get_int("max_questions")
            await message.answer(S.CREATE_INTRO.format(max=fa(max_q)), reply_markup=create_cancel_kb())
    elif current == CreateQuiz.answer.state:
        await message.answer(
            S.CREATE_ASK_ANSWER.format(n=fa(len(items) + 1)), reply_markup=create_cancel_kb()
        )
    elif current == CreateQuiz.min_correct.state:
        await _ask_k(message, state, len(items))
    elif current == CreateQuiz.preview.state:
        await message.answer(_preview_text(items, int(data.get("k", 1))), reply_markup=preview_kb())


async def _ask_k(message: Message, state: FSMContext, n: int) -> None:
    await state.set_state(CreateQuiz.min_correct)
    await message.answer(S.CREATE_ASK_K.format(n=fa(n)), reply_markup=k_kb(n))


@router.callback_query(CreateQuiz.question, CreateCb.filter(F.action == "finish"))
async def on_finish(cb: CallbackQuery, state: FSMContext) -> None:
    items = (await state.get_data()).get("items", [])
    await cb.answer()
    if not items or not isinstance(cb.message, Message):
        return
    await cb.message.edit_reply_markup(reply_markup=None)
    await _ask_k(cb.message, state, len(items))


@router.callback_query(CreateQuiz.min_correct, CreateCb.filter(F.action == "k"))
async def on_k(cb: CallbackQuery, callback_data: CreateCb, state: FSMContext) -> None:
    items = (await state.get_data()).get("items", [])
    k = callback_data.value
    await cb.answer()
    if not 1 <= k <= len(items) or not isinstance(cb.message, Message):
        return
    await state.update_data(k=k)
    await state.set_state(CreateQuiz.preview)
    await cb.message.edit_text(_preview_text(items, k), reply_markup=preview_kb())


@router.callback_query(CreateQuiz.preview, CreateCb.filter(F.action == "publish"))
async def on_publish(
    cb: CallbackQuery, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    data = await state.get_data()
    items = [(str(q), str(a)) for q, a in data.get("items", [])]
    k = int(data.get("k", 0))
    max_q = await rs.get_int("max_questions")
    limit = await rs.get_int("max_active_quizzes")
    await cb.answer()
    if not items or len(items) > max_q or not 1 <= k <= len(items):
        await state.clear()
        return
    if await quiz_repo.count_live(session, user.id) >= limit:
        await state.clear()
        if isinstance(cb.message, Message):
            await cb.message.edit_text(S.CREATE_LIMIT.format(n=fa(limit)))
        return
    await quiz_repo.create_quiz(session, user.id, items, k)
    await state.clear()
    if isinstance(cb.message, Message):
        await cb.message.edit_reply_markup(reply_markup=None)
        await cb.message.answer(S.CREATE_DONE, reply_markup=main_menu(user))


@router.callback_query(CreateCb.filter(F.action == "cancel"))
async def on_cancel(cb: CallbackQuery, state: FSMContext) -> None:
    current = await state.get_state()
    if current and current.startswith("CreateQuiz:"):
        await state.clear()
    await cb.answer()
    if isinstance(cb.message, Message):
        await cb.message.edit_text(S.CREATE_CANCELLED)


@router.callback_query(CreateCb.filter())
async def stale(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)
