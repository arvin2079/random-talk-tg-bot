"""«📋 کوییزهای من» and the quiz editor.

One message is edited in place while moving between the quiz, a question and an option. Text inputs
(name, question text, answer, option text) turn that message into a prompt with «❌ انصراف»; after a
valid answer the prompt loses its buttons and the updated screen is sent below with «✅ ذخیره شد».
Ownership of the quiz and of the question is re-checked for every action (callback data is untrusted).
"""

from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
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
    Question,
    Quiz,
    QuizStatus,
    User,
)
from bot.handlers import editor_views as ev
from bot.handlers.quiz_create import ask_question_text, check_option, check_quiz_message, start_options
from bot.keyboards.callbacks import EdCb, HubCb, MyQuizCb
from bot.keyboards.editor import back_kb, capacity_kb, confirm_kb, message_edit_kb, setk_kb
from bot.keyboards.main import with_home
from bot.keyboards.quiz import share_kb
from bot.repo import assets as asset_repo
from bot.repo import quizzes as quiz_repo
from bot.repo.settings import RuntimeSettings
from bot.services import panel
from bot.services.assets import send as send_asset
from bot.services.text import validate_text
from bot.states import EditQuiz
from bot.views import fa, text_error

router = Router(name="quiz_mine")


# ---------------------------------------------------------------- pass limit
def _set_limit(quiz: Quiz, n: int | None) -> str | None:
    """Changes this round's pass limit; a live quiz already at the new limit pauses right away
    (returns the note to show then)."""
    quiz.pass_limit = n
    if quiz.status == QuizStatus.ACTIVE and quiz.is_full:
        quiz.status = QuizStatus.PAUSED
        return S.ED_LIMIT_REACHED_NOW
    return None


def _resume_error(quiz: Quiz) -> str | None:
    if quiz.status == QuizStatus.HIDDEN:
        return S.HIDDEN_CANT_RESUME
    if quiz.status == QuizStatus.PAUSED and quiz.question_count == 0:
        return S.ED_NEED_QUESTION
    return None


def _resume(quiz: Quiz, n: int | None) -> str | None:
    """Starts a new round: passes count from zero again, up to n (None = unlimited)."""
    err = _resume_error(quiz)
    if err:
        return err
    if quiz.status != QuizStatus.PAUSED:
        return S.NOT_FOUND
    quiz.status = QuizStatus.ACTIVE
    quiz.round_passes = 0
    quiz.pass_limit = n
    return None


# ---------------------------------------------------------------- list
def _list_kb(quizzes: list[Quiz]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for q in quizzes:
        b.button(
            text=S.MINE_ITEM.format(
                title=q.title or S.UNTITLED.format(id=fa(q.id)),
                n=fa(q.question_count),
                status=S.STATUS.get(q.status, q.status),
            ),
            callback_data=EdCb(action="show", quiz=q.id),
        )
    b.adjust(1)
    return b.as_markup()


async def show_list(
    message: Message, user: User, session: AsyncSession, *, edit: bool = False
) -> Message | None:
    quizzes = await quiz_repo.list_owned(session, user.id)
    if not quizzes:
        text, markup = S.MINE_EMPTY, with_home(None, extra=[(S.BTN_GO_CREATE, HubCb(action="create"))])
    else:
        text, markup = S.MINE_TITLE, with_home(_list_kb(quizzes))
    if edit:
        await message.edit_text(text, reply_markup=markup)
        return None
    return await message.answer(text, reply_markup=markup)


@router.callback_query(MyQuizCb.filter(F.action.in_({"list", "view"})))
async def cb_list(
    cb: CallbackQuery, callback_data: MyQuizCb, user: User, session: AsyncSession, state: FSMContext
) -> None:
    """«🔙 کوییزهای من» (and buttons of the old quiz screen, which now open the editor)."""
    await _end_text_edit(state)
    await cb.answer()
    if not isinstance(cb.message, Message):
        return
    quiz = (
        await quiz_repo.get_owned(session, callback_data.quiz_id, user.id)
        if callback_data.action == "view"
        else None
    )
    if quiz is not None:
        await ev.show(cb.message, await ev.quiz_view(session, quiz), edit=True)
    else:
        await show_list(cb.message, user, session, edit=True)


@router.callback_query(MyQuizCb.filter())
async def stale_old_buttons(cb: CallbackQuery) -> None:
    await cb.answer(S.NOT_FOUND)


async def _end_text_edit(state: FSMContext) -> None:
    if (await state.get_state() or "").startswith("EditQuiz:"):
        await state.clear()


# ---------------------------------------------------------------- editor actions
@router.callback_query(EdCb.filter())
async def cb_editor(
    cb: CallbackQuery,
    callback_data: EdCb,
    user: User,
    session: AsyncSession,
    state: FSMContext,
    rs: RuntimeSettings,
) -> None:
    msg = cb.message
    if not isinstance(msg, Message):
        await cb.answer()
        return
    quiz = await quiz_repo.get_owned(session, callback_data.quiz, user.id)
    if quiz is None:
        await cb.answer(S.NOT_FOUND, show_alert=True)
        return
    await _end_text_edit(state)  # any editor button ends a pending text edit (= «❌ انصراف»)
    a = callback_data.action

    # ---- quiz level
    if a == "show":
        await cb.answer()
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a == "title":
        await _prompt(
            cb,
            state,
            EditQuiz.title,
            quiz,
            None,
            S.ASK_TITLE_EDIT.format(max=fa(TITLE_MAX_LEN)),
            EdCb(action="show", quiz=quiz.id),
        )
        return
    if a == "k":
        if quiz.question_count == 0:
            await cb.answer(S.ED_NEED_QUESTION, show_alert=True)
            return
        await cb.answer()
        await msg.edit_text(S.CREATE_ASK_K.format(n=fa(quiz.question_count)), reply_markup=setk_kb(quiz))
        return
    if a == "setk":
        if 1 <= callback_data.o <= quiz.question_count:
            quiz.min_correct = callback_data.o
            await session.flush()
        await cb.answer(S.ED_SAVED)
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a == "addq":
        max_q = await rs.user_int(user, "max_questions")
        if quiz.question_count >= max_q:
            await cb.answer(S.ED_MAX_QUESTIONS.format(max=fa(max_q)), show_alert=True)
            return
        await cb.answer()
        await state.clear()
        await state.update_data(quiz_id=quiz.id, from_editor=True)
        await msg.edit_reply_markup(reply_markup=None)
        await ask_question_text(msg, state, rs, n=quiz.question_count + 1, user=user)
        return
    if a == "msg":
        await cb.answer()
        await state.set_state(EditQuiz.message)
        await state.update_data(quiz_id=quiz.id, question_id=0, option=0, prompt_id=msg.message_id)
        current = f"<i>{escape(quiz.message)}</i>" if quiz.message else S.ED_MESSAGE_NONE
        text = S.ED_MESSAGE.format(current=current, max=fa(await rs.get_int("bio_max_len")))
        await msg.edit_text(text, reply_markup=message_edit_kb(quiz))
        return
    if a == "msgdel":
        quiz.message = None
        await session.flush()
        await cb.answer(S.ED_SAVED)
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a == "contact":  # toggle anonymous; an anonymous quiz needs at least one prize
        if quiz.share_contact and await ev.prize_count(session, quiz) == 0:
            await cb.answer(S.NEED_PRIZE_FOR_HIDDEN, show_alert=True)
            return
        quiz.share_contact = not quiz.share_contact
        await session.flush()
        await cb.answer(
            S.ED_CONTACT_TURNED_ON if quiz.share_contact else S.ED_CONTACT_TURNED_OFF, show_alert=True
        )
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a == "vis":
        quiz.is_public = not quiz.is_public
        await session.flush()
        await cb.answer(S.ED_VIS_PUBLIC if quiz.is_public else S.ED_VIS_PRIVATE, show_alert=True)
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a == "cap":
        await cb.answer()
        await state.set_state(EditQuiz.capacity)
        await state.update_data(quiz_id=quiz.id, question_id=0, option=0, prompt_id=msg.message_id)
        await msg.edit_text(
            S.ED_CAPACITY.format(capacity=ev.capacity_text(quiz)), reply_markup=capacity_kb(quiz)
        )
        return
    if a == "setcap":
        note = _set_limit(quiz, callback_data.o or None)  # 0 = unlimited
        await session.flush()
        await cb.answer(note or S.ED_SAVED, show_alert=bool(note))
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a == "rsm":
        await state.clear()
        err = _resume(quiz, callback_data.o or None)
        if err:
            await cb.answer(err, show_alert=True)
            return
        await session.flush()
        await cb.answer(S.ED_RESUMED)
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a in {"ins", "insa"}:
        await cb.answer()
        if a == "ins":
            view = await ev.insights_view(session, quiz, max(callback_data.o, 0))
        else:
            view = await ev.attempt_view(session, quiz, callback_data.q, max(callback_data.o, 0))
        await ev.show(msg, view, edit=True)
        return
    if a == "publish":
        if quiz.status != QuizStatus.DRAFT:
            await cb.answer()
            return
        if quiz.question_count == 0:
            await cb.answer(S.ED_NEED_QUESTION, show_alert=True)
            return
        if not quiz.share_contact and await ev.prize_count(session, quiz) == 0:
            await cb.answer(S.NEED_REWARD, show_alert=True)
            return
        quiz.status = QuizStatus.ACTIVE
        quiz.round_passes = 0
        await session.flush()
        await cb.answer()
        await ev.show(msg, await ev.quiz_view(session, quiz, S.CREATE_DONE), edit=True)
        await _send_share(msg, quiz)
        return
    if a == "pause" and quiz.status == QuizStatus.ACTIVE:
        quiz.status = QuizStatus.PAUSED
    elif a == "resume":
        err = _resume_error(quiz)
        if err:
            await cb.answer(err, show_alert=True)
            return
        if quiz.status == QuizStatus.PAUSED:  # ask the new round's pass limit first
            await cb.answer()
            await state.set_state(EditQuiz.capacity)
            await state.update_data(
                quiz_id=quiz.id, question_id=0, option=0, prompt_id=msg.message_id, resume=True
            )
            await msg.edit_text(S.ED_RESUME_ASK, reply_markup=capacity_kb(quiz, resume=True))
            return
    elif a == "share":
        await cb.answer()
        await _send_share(msg, quiz)
        return
    elif a == "del":
        await cb.answer()
        await msg.edit_text(
            S.CONFIRM_DELETE_QUIZ,
            reply_markup=confirm_kb(
                S.BTN_DELETE_YES, EdCb(action="delok", quiz=quiz.id), EdCb(action="show", quiz=quiz.id)
            ),
        )
        return
    elif a == "delok":
        await quiz_repo.soft_delete(session, quiz)
        await cb.answer(S.QUIZ_DELETED)
        await show_list(msg, user, session, edit=True)
        return
    if a in {"pause", "resume"}:
        await session.flush()
        await cb.answer(S.ED_SAVED)
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
        return
    if a in {"asset", "aset", "aview", "adel"}:
        await _asset_action(cb, state, session, quiz, a, 1 if callback_data.o == 1 else 0, callback_data.q)
        return

    # ---- question level
    q = await quiz_repo.get_question(session, quiz, callback_data.q)
    if q is None:
        await cb.answer(S.NOT_FOUND, show_alert=True)
        return
    back_q = EdCb(action="qshow", quiz=quiz.id, q=q.id)
    if a == "qshow":
        await cb.answer()
        await ev.show(msg, await ev.question_view(session, quiz, q), edit=True)
    elif a == "qtext":
        await _prompt(
            cb,
            state,
            EditQuiz.qtext,
            quiz,
            q,
            S.ASK_QTEXT_EDIT.format(i=fa(q.position), q=escape(q.text)),
            back_q,
        )
    elif a == "qans" and not q.choices:
        await _prompt(
            cb,
            state,
            EditQuiz.answer,
            quiz,
            q,
            S.ASK_ANSWER_EDIT.format(i=fa(q.position), q=escape(q.text)),
            back_q,
        )
    elif a == "tomc" and not q.choices:
        await cb.answer()
        await start_options(
            msg,
            state,
            mode="convert",
            quiz_id=quiz.id,
            question_id=q.id,
            prefill=[q.answer[:CHOICE_MAX_LEN]],
            edit=True,
        )
    elif a == "totext" and q.choices:
        q.choices = None  # the correct option's text stays as the free-text answer
        await session.flush()
        await cb.answer()
        await ev.show(msg, await ev.question_view(session, quiz, q, S.ED_TO_TEXT_DONE), edit=True)
    elif a in {"up", "down"}:
        await quiz_repo.move_question(session, quiz, q, -1 if a == "up" else 1)
        await cb.answer()
        await ev.show(msg, await ev.question_view(session, quiz, q), edit=True)
    elif a == "qdel":
        if quiz.status == QuizStatus.ACTIVE and quiz.question_count <= 1:
            await cb.answer(S.ED_LAST_QUESTION, show_alert=True)
            return
        await cb.answer()
        await msg.edit_text(
            S.CONFIRM_DELETE_QUESTION.format(i=fa(q.position), q=escape(q.text)),
            reply_markup=confirm_kb(S.BTN_DELETE_Q_YES, EdCb(action="qdelok", quiz=quiz.id, q=q.id), back_q),
        )
    elif a == "qdelok":
        if quiz.status == QuizStatus.ACTIVE and quiz.question_count <= 1:
            await cb.answer(S.ED_LAST_QUESTION, show_alert=True)
            return
        await quiz_repo.delete_question(session, quiz, q)
        await cb.answer(S.ED_SAVED)
        await ev.show(msg, await ev.quiz_view(session, quiz), edit=True)
    elif a == "oadd" and q.choices:
        if len(q.choices) >= MAX_CHOICES:
            await cb.answer(S.ED_MAX_OPTIONS.format(max=fa(MAX_CHOICES)), show_alert=True)
            return
        await _prompt(
            cb,
            state,
            EditQuiz.oadd,
            quiz,
            q,
            S.ASK_OPTION_ADD.format(i=fa(q.position), len=fa(CHOICE_MAX_LEN)),
            back_q,
        )
    elif a in {"oshow", "otext", "ocorrect", "odel"} and q.choices and 0 <= callback_data.o < len(q.choices):
        await _option_action(cb, state, session, quiz, q, a, callback_data.o)
    else:
        await cb.answer()


async def _option_action(
    cb: CallbackQuery, state: FSMContext, session: AsyncSession, quiz: Quiz, q: Question, a: str, o: int
) -> None:
    msg = cb.message
    assert isinstance(msg, Message) and q.choices
    choices = list(q.choices)
    if a == "oshow":
        await cb.answer()
        await ev.show(msg, await ev.option_view(session, quiz, q, o), edit=True)
    elif a == "otext":
        back = EdCb(action="oshow", quiz=quiz.id, q=q.id, o=o)
        await _prompt(
            cb,
            state,
            EditQuiz.otext,
            quiz,
            q,
            S.ASK_OPTION_EDIT.format(o=fa(o + 1), text=escape(choices[o])),
            back,
            option=o,
        )
    elif a == "ocorrect":
        q.answer = choices[o]
        await session.flush()
        await cb.answer(S.ED_SAVED)
        await ev.show(msg, await ev.question_view(session, quiz, q), edit=True)
    elif a == "odel":
        if choices[o] == q.answer:
            await cb.answer(S.ED_CANT_DEL_CORRECT, show_alert=True)
            return
        if len(choices) <= MIN_CHOICES:
            await cb.answer(S.ED_MIN_OPTIONS.format(min=fa(MIN_CHOICES)), show_alert=True)
            return
        del choices[o]
        q.choices = choices
        await session.flush()
        await cb.answer(S.ED_SAVED)
        await ev.show(msg, await ev.question_view(session, quiz, q), edit=True)


async def _asset_action(
    cb: CallbackQuery, state: FSMContext, session: AsyncSession, quiz: Quiz, a: str, which: int, item: int
) -> None:
    msg = cb.message
    assert isinstance(msg, Message)
    kind = ev.KINDS[which]
    back = EdCb(action="asset", quiz=quiz.id, o=which)
    if a == "asset":
        await cb.answer()
        await ev.show(msg, await ev.asset_view(session, quiz, which), edit=True)
    elif a == "aset":
        if which == 1 and await ev.prize_count(session, quiz) >= MAX_PRIZES:
            await cb.answer(S.PRIZES_MAX.format(max=fa(MAX_PRIZES)), show_alert=True)
            return
        prompt = S.ASK_BANNER if which == 0 else S.ASK_PRIZE
        await _prompt(cb, state, EditQuiz.banner if which == 0 else EditQuiz.prize, quiz, None, prompt, back)
    elif a == "aview":
        if which == 1:
            asset = next((p for p in await asset_repo.prizes(session, quiz.id) if p.id == item), None)
        else:
            asset = await asset_repo.current(session, quiz.id, kind)
        await cb.answer()
        if asset is not None and msg.bot is not None:
            await send_asset(msg.bot, msg.chat.id, asset)
    elif a == "adel":
        # Soft: the file stays on Telegram and the row stays in the DB, tagged as removed by the owner.
        if which == 1:
            items = await asset_repo.prizes(session, quiz.id)
            if not quiz.share_contact and len(items) <= 1:
                await cb.answer(S.CANT_REMOVE_LAST_REWARD, show_alert=True)
                return
            await asset_repo.remove_item(session, quiz.id, item, by="owner")
        else:
            await asset_repo.remove(session, quiz.id, kind, by="owner")
        await cb.answer(S.ASSET_REMOVED)
        await ev.show(msg, await ev.asset_view(session, quiz, which), edit=True)


async def _send_share(msg: Message, quiz: Quiz) -> None:
    if not quiz.share_code:  # quizzes created before share links existed
        quiz.share_code = quiz_repo.new_share_code()
    me = await msg.bot.me()  # type: ignore[union-attr]
    link = f"https://t.me/{me.username}?start=q_{quiz.share_code}"
    # Plain link (not <code>): in Telegram, tapping <code> text copies it instead of opening it.
    await msg.answer(S.SHARE_TEXT.format(id=fa(quiz.id)))
    await msg.answer(
        S.SHARE_POST.format(link=link),
        reply_markup=share_kb(link, S.SHARE_INVITE),
        disable_web_page_preview=True,
    )


# ---------------------------------------------------------------- text inputs
async def _prompt(
    cb: CallbackQuery,
    state: FSMContext,
    new_state: object,
    quiz: Quiz,
    q: Question | None,
    text: str,
    back: EdCb,
    *,
    option: int = 0,
) -> None:
    await cb.answer()
    msg = cb.message
    assert isinstance(msg, Message)
    await state.set_state(new_state)  # type: ignore[arg-type]
    await state.update_data(
        quiz_id=quiz.id, question_id=q.id if q else 0, option=option, prompt_id=msg.message_id
    )
    await msg.edit_text(text, reply_markup=back_kb(back))


async def _input(
    message: Message, state: FSMContext, user: User, session: AsyncSession
) -> tuple[Quiz, Question | None, int] | None:
    data = await state.get_data()
    quiz = await quiz_repo.get_owned(session, int(data.get("quiz_id") or 0), user.id)
    if quiz is None:
        await state.clear()
        await message.answer(S.NOT_FOUND)
        return None
    q = (
        await quiz_repo.get_question(session, quiz, int(data.get("question_id") or 0))
        if data.get("question_id")
        else None
    )
    return quiz, q, int(data.get("option") or 0)


async def _saved(message: Message, state: FSMContext, view: ev.View) -> None:
    prompt_id = (await state.get_data()).get("prompt_id")
    await state.clear()
    if isinstance(prompt_id, int) and message.bot is not None:
        await panel.strip_buttons(message.bot, message.chat.id, prompt_id)
    await ev.show(message, view, edit=False)


@router.message(EditQuiz.title)
async def on_title(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    got = await _input(message, state, user, session)
    if got is None:
        return
    title, err = validate_text(
        (message.text or "").replace("\n", " "), max_len=TITLE_MAX_LEN, forbid_links=True
    )
    if err:
        await message.answer(text_error(err, max_len=TITLE_MAX_LEN))
        return
    got[0].title = title
    await session.flush()
    await _saved(message, state, await ev.quiz_view(session, got[0], S.ED_SAVED))


@router.message(EditQuiz.qtext)
async def on_qtext(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    got = await _input(message, state, user, session)
    if got is None or got[1] is None:
        await state.clear()
        return
    hi = await rs.get_int("question_max_len")
    text, err = validate_text(message.text, min_len=3, max_len=hi, forbid_links=True)
    if err:
        await message.answer(text_error(err, min_len=3, max_len=hi))
        return
    got[1].text = text
    await session.flush()
    await _saved(message, state, await ev.question_view(session, got[0], got[1], S.ED_SAVED))


@router.message(EditQuiz.answer)
async def on_answer(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    got = await _input(message, state, user, session)
    if got is None or got[1] is None:
        await state.clear()
        return
    hi = await rs.get_int("answer_max_len")
    answer, err = validate_text(message.text, min_len=1, max_len=hi, forbid_links=False)
    if err:
        await message.answer(text_error(err, min_len=1, max_len=hi))
        return
    got[1].answer = answer
    await session.flush()
    await _saved(message, state, await ev.question_view(session, got[0], got[1], S.ANSWER_UPDATED))


@router.message(EditQuiz.otext)
@router.message(EditQuiz.oadd)
async def on_option_text(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    got = await _input(message, state, user, session)
    if got is None or got[1] is None or not got[1].choices:
        await state.clear()
        return
    quiz, maybe_q, o = got
    q: Question = maybe_q  # type: ignore[assignment]
    choices = list(q.choices or [])
    adding = await state.get_state() == EditQuiz.oadd.state
    others = choices if adding else [c for i, c in enumerate(choices) if i != o]
    text, err = check_option(message.text or "", others)
    if err:
        await message.answer(err)
        return
    if adding:
        if len(choices) >= MAX_CHOICES:
            await state.clear()
            await message.answer(S.ED_MAX_OPTIONS.format(max=fa(MAX_CHOICES)))
            return
        choices.append(text)
    elif 0 <= o < len(choices):
        if choices[o] == q.answer:
            q.answer = text  # renaming the correct option keeps it correct
        choices[o] = text
    q.choices = choices
    await session.flush()
    await _saved(message, state, await ev.question_view(session, quiz, q, S.ED_SAVED))


@router.message(EditQuiz.message)
async def on_quiz_message(
    message: Message, state: FSMContext, user: User, session: AsyncSession, rs: RuntimeSettings
) -> None:
    got = await _input(message, state, user, session)
    if got is None:
        return
    text, err = await check_quiz_message(message, rs)
    if err:
        await message.answer(err)
        return
    quiz = got[0]
    quiz.message = text
    await session.flush()
    await _saved(message, state, await ev.quiz_view(session, quiz, S.ED_SAVED))


@router.message(EditQuiz.capacity)
async def on_capacity(message: Message, state: FSMContext, user: User, session: AsyncSession) -> None:
    got = await _input(message, state, user, session)
    if got is None:
        return
    n = ev.parse_capacity(message.text or "")
    if n is None:
        await message.answer(S.BUDGET_BAD.format(max=fa(MAX_TAKERS_LIMIT)))
        return
    quiz = got[0]
    if (await state.get_data()).get("resume"):
        err = _resume(quiz, n)
        if err:
            await state.clear()
            await message.answer(err)
            return
        note = S.ED_RESUMED
    else:
        note = _set_limit(quiz, n) or S.ED_SAVED
    await session.flush()
    await _saved(message, state, await ev.quiz_view(session, quiz, note))


@router.message(EditQuiz.banner)
@router.message(EditQuiz.prize)
async def on_asset(
    message: Message, state: FSMContext, user: User, session: AsyncSession, config: Config | None = None
) -> None:
    got = await _input(message, state, user, session)
    if got is None:
        return
    quiz = got[0]
    banner = await state.get_state() == EditQuiz.banner.state
    kind = AssetKind.BANNER if banner else AssetKind.PRIZE
    err = await ev.store_asset(message, session, quiz, user, kind, config.archive_chat_id if config else None)
    if err:
        await message.answer(err)
        return
    await _saved(message, state, await ev.asset_view(session, quiz, 0 if banner else 1, S.ASSET_SAVED))
