from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot import strings_fa as S
from bot.db.models import Question, Quiz, QuizStatus
from bot.keyboards.callbacks import CreateCb, MyQuizCb, PlayCb
from bot.services.normalize import to_persian_digits


def create_cancel_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    return b.as_markup()


def create_next_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_FINISH, callback_data=CreateCb(action="finish"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    return b.as_markup()


def k_kb(n: int, factory: str = "create", quiz_id: int = 0) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for k in range(1, n + 1):
        if factory == "create":
            b.button(text=to_persian_digits(k), callback_data=CreateCb(action="k", value=k))
        else:
            b.button(
                text=to_persian_digits(k), callback_data=MyQuizCb(action="setk", quiz_id=quiz_id, extra=k)
            )
    b.adjust(5)
    tail = InlineKeyboardBuilder()
    if factory == "create":
        tail.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    else:
        tail.button(text=S.BTN_BACK, callback_data=MyQuizCb(action="view", quiz_id=quiz_id))
    b.attach(tail)
    return b.as_markup()


def preview_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_PUBLISH, callback_data=CreateCb(action="publish"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    return b.as_markup()


def my_quizzes_kb(quizzes: list[Quiz]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for q in quizzes:
        b.button(
            text=S.MINE_ITEM.format(
                id=to_persian_digits(q.id),
                n=to_persian_digits(q.question_count),
                status=S.STATUS.get(q.status, q.status),
            ),
            callback_data=MyQuizCb(action="view", quiz_id=q.id),
        )
    b.adjust(1)
    return b.as_markup()


def quiz_detail_kb(quiz: Quiz) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if quiz.status == QuizStatus.ACTIVE:
        b.button(text=S.BTN_PAUSE, callback_data=MyQuizCb(action="pause", quiz_id=quiz.id))
    elif quiz.status == QuizStatus.PAUSED:
        b.button(text=S.BTN_RESUME, callback_data=MyQuizCb(action="resume", quiz_id=quiz.id))
    b.button(text=S.BTN_CHANGE_K, callback_data=MyQuizCb(action="k", quiz_id=quiz.id))
    b.button(text=S.BTN_EDIT_ANSWER, callback_data=MyQuizCb(action="edit", quiz_id=quiz.id))
    b.button(text=S.BTN_SHARE, callback_data=MyQuizCb(action="share", quiz_id=quiz.id))
    b.button(text=S.BTN_DELETE, callback_data=MyQuizCb(action="del", quiz_id=quiz.id))
    b.button(text=S.BTN_BACK, callback_data=MyQuizCb(action="list"))
    b.adjust(2, 2, 2, 1)
    return b.as_markup()


def confirm_delete_kb(quiz_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_DELETE_YES, callback_data=MyQuizCb(action="delok", quiz_id=quiz_id))
    b.button(text=S.BTN_CANCEL, callback_data=MyQuizCb(action="view", quiz_id=quiz_id))
    return b.as_markup()


def choose_question_kb(quiz_id: int, questions: list[Question]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for q in questions:
        label = q.text if len(q.text) <= 40 else q.text[:39] + "…"
        b.button(
            text=f"{to_persian_digits(q.position)}. {label}",
            callback_data=MyQuizCb(action="ans", quiz_id=quiz_id, extra=q.id),
        )
    b.button(text=S.BTN_BACK, callback_data=MyQuizCb(action="view", quiz_id=quiz_id))
    b.adjust(1)
    return b.as_markup()


def play_card_kb(
    quiz_id: int, *, saved: bool = False, source: str = "r", has_prev: bool = False
) -> InlineKeyboardMarkup:
    """source: r=random feed, s=saved list, v=history/share link."""
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_START, callback_data=PlayCb(action="start", quiz_id=quiz_id))
    if source == "r":
        if has_prev:
            b.button(text=S.BTN_PREV, callback_data=PlayCb(action="prev", quiz_id=quiz_id))
        b.button(text=S.BTN_SKIP, callback_data=PlayCb(action="skip", quiz_id=quiz_id))
        b.button(text=S.BTN_SAVE, callback_data=PlayCb(action="save", quiz_id=quiz_id, src="r"))
        b.adjust(1, 2 if has_prev else 1, 1)
    elif source == "s":
        b.button(text=S.BTN_UNSAVE, callback_data=PlayCb(action="unsave", quiz_id=quiz_id))
        b.button(text=S.BTN_BACK, callback_data=PlayCb(action="saved"))
        b.adjust(1, 2)
    else:
        if not saved:
            b.button(text=S.BTN_SAVE, callback_data=PlayCb(action="save", quiz_id=quiz_id, src="v"))
        b.button(text=S.BTN_HISTORY, callback_data=PlayCb(action="history"))
        b.adjust(1, 2 if not saved else 1)
    return b.as_markup()


def play_fail_kb(quiz_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_RETRY_QUIZ, callback_data=PlayCb(action="view", quiz_id=quiz_id))
    b.button(text=S.BTN_NEXT_QUIZ, callback_data=PlayCb(action="next"))
    return b.as_markup()


def history_kb(retry_ids: list[int]) -> InlineKeyboardMarkup | None:
    if not retry_ids:
        return None
    b = InlineKeyboardBuilder()
    for qid in retry_ids:
        b.button(
            text=S.HISTORY_BTN.format(id=to_persian_digits(qid)),
            callback_data=PlayCb(action="view", quiz_id=qid),
        )
    b.adjust(3)
    return b.as_markup()


def share_kb(link: str, invite: str) -> InlineKeyboardMarkup:
    from urllib.parse import quote

    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_SHARE_SEND, url=f"https://t.me/share/url?url={quote(link)}&text={quote(invite)}")
    # Opens the chat picker with «@bot » typed in: the user's quiz cards appear (inline mode).
    b.button(text=S.BTN_SEND_IN_CHATS, switch_inline_query="")
    b.adjust(1)
    return b.as_markup()


def bookmarks_kb(rows: list[tuple[int, str]]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for quiz_id, label in rows:
        b.button(text=label, callback_data=PlayCb(action="open", quiz_id=quiz_id))
    b.adjust(1)
    return b.as_markup()


def play_cancel_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_CANCEL, callback_data=PlayCb(action="cancel"))
    return b.as_markup()


def play_next_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_NEXT_QUIZ, callback_data=PlayCb(action="next"))
    return b.as_markup()


def play_retry_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_RETRY, callback_data=PlayCb(action="retry"))
    b.button(text=S.BTN_CANCEL, callback_data=PlayCb(action="cancel"))
    return b.as_markup()


def create_answer_kb() -> InlineKeyboardMarkup:
    """Prompt for a question's answer: type it, or switch the question to multiple choice."""
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_MAKE_MC, callback_data=CreateCb(action="mc"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    return b.as_markup()


BUTTON_LABEL_MAX = 28  # Telegram cuts long button labels; the full option text is in the message


def choice_button(n: int, text: str) -> str:
    """«۱. option» for a button: short options in full, long ones shortened (they're listed in the message)."""
    label = text if len(text) <= BUTTON_LABEL_MAX else text[: BUTTON_LABEL_MAX - 1].rstrip() + "…"
    return f"{to_persian_digits(n)}. {label}"


def choices_block(options: list[str], *, correct: str | None = None) -> str:
    """The options as a numbered list for the message body (escaped); ✅ marks `correct` if given."""
    from html import escape

    lines = []
    for n, c in enumerate(options, start=1):
        line = S.CHOICE_LINE.format(n=to_persian_digits(n), c=escape(c))
        lines.append(("✅ " if correct is not None and c == correct else "") + line)
    return "\n".join(lines)


def correct_choice_kb(choices: list[str]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for i, choice in enumerate(choices):
        b.button(text=choice_button(i + 1, choice), callback_data=CreateCb(action="correct", value=i))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(*([1] * len(choices)), 1)
    return b.as_markup()


def play_choices_kb(question_index: int, choices: list[str], order: list[int]) -> InlineKeyboardMarkup:
    """Options in `order` (shuffled); the callback carries the option's original index."""
    b = InlineKeyboardBuilder()
    for n, idx in enumerate(order, start=1):
        b.button(
            text=choice_button(n, choices[idx]),
            callback_data=PlayCb(action="pick", quiz_id=question_index, src=str(idx)),
        )
    b.button(text=S.BTN_CANCEL, callback_data=PlayCb(action="cancel"))
    b.adjust(*([1] * len(order)), 1)
    return b.as_markup()


def set_correct_kb(quiz_id: int, question: Question) -> InlineKeyboardMarkup:
    """Owner changes the correct option of a multiple-choice question (extra = question id * 10 + index)."""
    b = InlineKeyboardBuilder()
    for i, choice in enumerate(question.choices or []):
        mark = "✅ " if choice == question.answer else ""
        b.button(
            text=mark + choice_button(i + 1, choice),
            callback_data=MyQuizCb(action="setc", quiz_id=quiz_id, extra=question.id * 10 + i),
        )
    b.button(text=S.BTN_CANCEL, callback_data=MyQuizCb(action="view", quiz_id=quiz_id))
    b.adjust(1)
    return b.as_markup()
