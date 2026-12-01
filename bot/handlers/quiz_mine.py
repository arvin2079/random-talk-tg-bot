from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import strings_fa as S
from bot.db.models import Question, Quiz, QuizStatus, User
from bot.handlers.quiz_create import preview_item
from bot.keyboards.callbacks import HubCb, MyQuizCb
from bot.keyboards.main import cancel_kb, with_home
from bot.keyboards.quiz import (
    choices_block,
    choose_question_kb,
    confirm_delete_kb,
    k_kb,
    my_quizzes_kb,
    quiz_detail_kb,
    set_correct_kb,
    share_kb,
)
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.services import panel
from bot.services.text import validate_text
from bot.states import EditQuiz
from bot.views import fa, text_error

router = Router(name="quiz_mine")


async def show_list(
    message: Message, user: User, session: AsyncSession, *, edit: bool = False
) -> Message | None:
    quizzes = await quiz_repo.list_owned(session, user.id)
    if not quizzes:
        text, markup = S.MINE_EMPTY, with_home(None, extra=[(S.BTN_GO_CREATE, HubCb(action="create"))])
    else:
        text, markup = S.MINE_TITLE, with_home(my_quizzes_kb(quizzes))
    if edit:
        await message.edit_text(text, reply_markup=markup)
        return None
    return await message.answer(text, reply_markup=markup)


async def _detail_text(session: AsyncSession, quiz: Quiz) -> str:
    questions = await quiz_repo.get_questions(session, quiz.id)
    rows = "\n".join(preview_item(q.position, q.text, q.answer, q.choices) for q in questions)
    return S.QUIZ_DETAIL.format(
        id=fa(quiz.id),
        status=S.STATUS.get(quiz.status, quiz.status),
        items=rows,
        k=fa(quiz.min_correct),
        n=fa(quiz.question_count),
        attempts=fa(quiz.attempts_count),
        passes=fa(quiz.passes_count),
    )


@router.callback_query(MyQuizCb.filter(F.action == "list"))
async def cb_list(cb: CallbackQuery, user: User, session: AsyncSession) -> None:
    await cb.answer()
    if isinstance(cb.message, Message):
        await show_list(cb.message, user, session, edit=True)


@router.callback_query(MyQuizCb.filter())
async def cb_quiz_action(
    cb: CallbackQuery, callback_data: MyQuizCb, user: User, session: AsyncSession, state: FSMContext
) -> None:
    if not isinstance(cb.message, Message):
        await cb.answer()
        return
    # Ownership is verified server-side for every action: callback data can be forged.
    quiz = await quiz_repo.get_owned(session, callback_data.quiz_id, user.id)
    if quiz is None:
        await cb.answer(S.NOT_FOUND, show_alert=True)
        return
    action = callback_data.action
    msg = cb.message
    if (await state.get_state() or "").startswith("EditQuiz:"):
        await state.clear()  # any other action (incl. «❌ انصراف» = view) ends a pending answer edit

    if action == "pause" and quiz.status == QuizStatus.ACTIVE:
        quiz.status = QuizStatus.PAUSED
    elif action == "resume":
        if quiz.status == QuizStatus.HIDDEN:
            await cb.answer(S.HIDDEN_CANT_RESUME, show_alert=True)
            return
        if quiz.status == QuizStatus.PAUSED:
            quiz.status = QuizStatus.ACTIVE
    elif action == "del":
        await cb.answer()
        await msg.edit_text(S.CONFIRM_DELETE_QUIZ, reply_markup=confirm_delete_kb(quiz.id))
        return
    elif action == "delok":
        await quiz_repo.soft_delete(session, quiz)
        await cb.answer(S.QUIZ_DELETED)
        await show_list(msg, user, session, edit=True)
        return
    elif action == "k":
        await cb.answer()
        await msg.edit_text(
            S.CREATE_ASK_K.format(n=fa(quiz.question_count)),
            reply_markup=k_kb(quiz.question_count, "mine", quiz.id),
        )
        return
    elif action == "setk":
        if 1 <= callback_data.extra <= quiz.question_count:
            quiz.min_correct = callback_data.extra
    elif action == "edit":
        questions = await quiz_repo.get_questions(session, quiz.id)
        await cb.answer()
        await msg.edit_text(S.CHOOSE_QUESTION, reply_markup=choose_question_kb(quiz.id, questions))
        return
    elif action == "share":
        if not quiz.share_code:  # quizzes created before share links existed
            quiz.share_code = quiz_repo.new_share_code()
            await session.flush()
        me = await cb.bot.me()  # type: ignore[union-attr]
        link = f"https://t.me/{me.username}?start=q_{quiz.share_code}"
        await cb.answer()
        # Plain link (not <code>): in Telegram, tapping <code> text copies it instead of opening it.
        await msg.answer(S.SHARE_TEXT.format(id=fa(quiz.id)))
        await msg.answer(
            S.SHARE_POST.format(link=link),
            reply_markup=share_kb(link, S.SHARE_INVITE),
            disable_web_page_preview=True,
        )
        return
    elif action == "ans":
        question = await session.get(Question, callback_data.extra)
        if question is None or question.quiz_id != quiz.id:
            await cb.answer(S.NOT_FOUND, show_alert=True)
            return
        if question.choices:  # multiple choice: tap the new correct option
            await cb.answer()
            await msg.edit_text(
                S.ASK_NEW_ANSWER.format(i=fa(question.position), q=escape(question.text))
                + "\n\n"
                + choices_block(question.choices, correct=question.answer),
                reply_markup=set_correct_kb(quiz.id, question),
            )
            return
        await state.set_state(EditQuiz.answer)
        await state.update_data(quiz_id=quiz.id, question_id=question.id, prompt_id=msg.message_id)
        await cb.answer()
        await msg.edit_text(
            S.ASK_NEW_ANSWER.format(i=fa(question.position), q=escape(question.text)),
            reply_markup=cancel_kb(MyQuizCb(action="view", quiz_id=quiz.id)),
        )
        return

    elif action == "setc":
        question = await session.get(Question, callback_data.extra // 10)
        idx = callback_data.extra % 10
        if question is None or question.quiz_id != quiz.id or not question.choices:
            await cb.answer(S.NOT_FOUND, show_alert=True)
            return
        if idx >= len(question.choices):
            await cb.answer(S.NOT_FOUND, show_alert=True)
            return
        question.answer = question.choices[idx]
        await cb.answer(S.ANSWER_UPDATED)
        await session.flush()
        await msg.edit_text(await _detail_text(session, quiz), reply_markup=quiz_detail_kb(quiz))
        return

    await cb.answer()
    await session.flush()
    await msg.edit_text(await _detail_text(session, quiz), reply_markup=quiz_detail_kb(quiz))


@router.message(EditQuiz.answer)
async def on_new_answer(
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
    data = await state.get_data()
    await state.clear()
    quiz = await quiz_repo.get_owned(session, int(data.get("quiz_id", 0)), user.id)
    question = await session.get(Question, int(data.get("question_id", 0)))
    if quiz is None or question is None or question.quiz_id != quiz.id:
        await message.answer(S.NOT_FOUND)
        return
    question.answer = answer
    await session.flush()
    prompt_id = data.get("prompt_id")
    if isinstance(prompt_id, int) and message.bot is not None:
        await panel.strip_buttons(message.bot, message.chat.id, prompt_id)
    await message.answer(
        f"{S.ANSWER_UPDATED}\n\n" + await _detail_text(session, quiz), reply_markup=quiz_detail_kb(quiz)
    )
