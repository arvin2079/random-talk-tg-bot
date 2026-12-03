"""Keyboards of the quiz editor and of the option-adding step (shared by creation and editing)."""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot import strings_fa as S
from bot.db.models import MAX_CHOICES, MAX_PRIZES, MIN_CHOICES, Question, Quiz, QuizAsset, QuizStatus
from bot.keyboards.callbacks import CreateCb, EdCb, MyQuizCb
from bot.keyboards.quiz import choice_button
from bot.services.normalize import to_persian_digits as fa


def quiz_kb(quiz: Quiz, questions: list[Question]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for n, q in enumerate(questions, start=1):
        b.button(text=S.BTN_ED_Q.format(i=fa(n)), callback_data=EdCb(action="qshow", quiz=quiz.id, q=q.id))
    rows = [5] * (len(questions) // 5) + ([len(questions) % 5] if len(questions) % 5 else [])
    b.button(text=S.BTN_ED_ADD_Q, callback_data=EdCb(action="addq", quiz=quiz.id))
    b.button(text=S.BTN_ED_TITLE, callback_data=EdCb(action="title", quiz=quiz.id))
    b.button(text=S.BTN_ED_MESSAGE, callback_data=EdCb(action="msg", quiz=quiz.id))
    b.button(text=S.BTN_ED_K, callback_data=EdCb(action="k", quiz=quiz.id))
    b.button(text=S.BTN_ED_BANNER, callback_data=EdCb(action="asset", quiz=quiz.id, o=0))
    b.button(text=S.BTN_ED_PRIZE, callback_data=EdCb(action="asset", quiz=quiz.id, o=1))
    b.button(
        text=S.BTN_ED_CONTACT_ON if quiz.share_contact else S.BTN_ED_CONTACT_OFF,
        callback_data=EdCb(action="contact", quiz=quiz.id),
    )
    b.button(text=S.BTN_ED_CAPACITY, callback_data=EdCb(action="cap", quiz=quiz.id))
    b.button(
        text=S.BTN_ED_MAKE_PRIVATE if quiz.is_public else S.BTN_ED_MAKE_PUBLIC,
        callback_data=EdCb(action="vis", quiz=quiz.id),
    )
    tail = [2, 2, 2, 2, 1]
    if quiz.status != QuizStatus.DRAFT:
        b.button(text=S.BTN_ED_INSIGHTS, callback_data=EdCb(action="ins", quiz=quiz.id))
        tail.append(1)
    if quiz.status == QuizStatus.DRAFT:
        b.button(text=S.BTN_PUBLISH, callback_data=EdCb(action="publish", quiz=quiz.id))
        tail.append(1)
    elif quiz.status == QuizStatus.ACTIVE:
        b.button(text=S.BTN_SHARE, callback_data=EdCb(action="share", quiz=quiz.id))
        b.button(text=S.BTN_PAUSE, callback_data=EdCb(action="pause", quiz=quiz.id))
        tail.append(2)
    elif quiz.status == QuizStatus.PAUSED:
        b.button(text=S.BTN_RESUME, callback_data=EdCb(action="resume", quiz=quiz.id))
        tail.append(1)
    b.button(text=S.BTN_DELETE, callback_data=EdCb(action="del", quiz=quiz.id))
    b.button(text=S.BTN_BACK_MINE, callback_data=MyQuizCb(action="list"))
    b.adjust(*rows, *tail, 2)
    return b.as_markup()


def question_kb(quiz: Quiz, q: Question, index: int, total: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    rows: list[int] = []
    b.button(text=S.BTN_ED_QTEXT, callback_data=EdCb(action="qtext", quiz=quiz.id, q=q.id))
    if q.choices:
        rows.append(1)
        for o, _ in enumerate(q.choices):
            b.button(
                text=S.BTN_ED_OPTION.format(o=fa(o + 1)),
                callback_data=EdCb(action="oshow", quiz=quiz.id, q=q.id, o=o),
            )
        n = len(q.choices)
        rows += [3] * (n // 3) + ([n % 3] if n % 3 else [])
        extra = 0
        if n < MAX_CHOICES:
            b.button(text=S.BTN_ED_ADD_OPTION, callback_data=EdCb(action="oadd", quiz=quiz.id, q=q.id))
            extra += 1
        b.button(text=S.BTN_ED_TO_TEXT, callback_data=EdCb(action="totext", quiz=quiz.id, q=q.id))
        rows.append(extra + 1)
    else:
        b.button(text=S.BTN_ED_ANSWER, callback_data=EdCb(action="qans", quiz=quiz.id, q=q.id))
        b.button(text=S.BTN_ED_TO_MC, callback_data=EdCb(action="tomc", quiz=quiz.id, q=q.id))
        rows += [1, 2]
    move = 0
    if index > 0:
        b.button(text=S.BTN_ED_UP, callback_data=EdCb(action="up", quiz=quiz.id, q=q.id))
        move += 1
    if index < total - 1:
        b.button(text=S.BTN_ED_DOWN, callback_data=EdCb(action="down", quiz=quiz.id, q=q.id))
        move += 1
    if move:
        rows.append(move)
    b.button(text=S.BTN_ED_DEL_Q, callback_data=EdCb(action="qdel", quiz=quiz.id, q=q.id))
    b.button(text=S.BTN_BACK_QUIZ, callback_data=EdCb(action="show", quiz=quiz.id))
    rows.append(2)
    b.adjust(*rows)
    return b.as_markup()


def option_kb(quiz: Quiz, q: Question, o: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_ED_OTEXT, callback_data=EdCb(action="otext", quiz=quiz.id, q=q.id, o=o))
    is_correct = bool(q.choices) and q.choices[o] == q.answer  # type: ignore[index]
    if not is_correct:
        b.button(text=S.BTN_ED_OCORRECT, callback_data=EdCb(action="ocorrect", quiz=quiz.id, q=q.id, o=o))
    b.button(text=S.BTN_ED_ODEL, callback_data=EdCb(action="odel", quiz=quiz.id, q=q.id, o=o))
    b.button(text=S.BTN_BACK_QUESTION, callback_data=EdCb(action="qshow", quiz=quiz.id, q=q.id))
    b.adjust(1)
    return b.as_markup()


def setk_kb(quiz: Quiz) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    n = max(quiz.question_count, 1)
    for k in range(1, n + 1):
        mark = "✅ " if k == quiz.min_correct else ""
        b.button(text=mark + fa(k), callback_data=EdCb(action="setk", quiz=quiz.id, o=k))
    b.adjust(5)
    tail = InlineKeyboardBuilder()
    tail.button(text=S.BTN_BACK_QUIZ, callback_data=EdCb(action="show", quiz=quiz.id))
    b.attach(tail)
    return b.as_markup()


def confirm_kb(yes_text: str, yes: EdCb, no: EdCb) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=yes_text, callback_data=yes)
    b.button(text=S.BTN_CANCEL, callback_data=no)
    return b.as_markup()


def back_kb(cb: EdCb, text: str = S.BTN_CANCEL) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=text, callback_data=cb)
    return b.as_markup()


def options_progress_kb(count: int, *, fix_q: bool = False) -> InlineKeyboardMarkup:
    """While adding options one by one."""
    b = InlineKeyboardBuilder()
    rows = []
    if fix_q:
        b.button(text=S.BTN_FIX_Q, callback_data=CreateCb(action="fixq"))
        rows.append(1)
    if count >= MIN_CHOICES:
        b.button(text=S.BTN_OPTIONS_DONE, callback_data=CreateCb(action="optdone"))
        rows.append(1)
    if count:
        b.button(text=S.BTN_OPTION_UNDO, callback_data=CreateCb(action="optundo"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    rows.append(2 if count else 1)
    b.adjust(*rows)
    return b.as_markup()


def correct_kb(options: list[str], *, fix_q: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for i, choice in enumerate(options):
        b.button(text=choice_button(i + 1, choice), callback_data=CreateCb(action="correct", value=i))
    if fix_q:
        b.button(text=S.BTN_FIX_Q, callback_data=CreateCb(action="fixq"))
    b.button(text=S.BTN_OPTION_UNDO, callback_data=CreateCb(action="optundo"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(*([1] * len(options)), *((1,) if fix_q else ()), 2)
    return b.as_markup()


def create_answer_kb(*, keep_answer: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if keep_answer:
        b.button(text=S.BTN_KEEP_ANSWER, callback_data=CreateCb(action="keepans"))
    b.button(text=S.BTN_MAKE_MC, callback_data=CreateCb(action="mc"))
    b.button(text=S.BTN_FIX_Q, callback_data=CreateCb(action="fixq"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(*((1,) if keep_answer else ()), 2, 1)
    return b.as_markup()


def create_fix_q_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_KEEP_Q, callback_data=CreateCb(action="keepq"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    return b.as_markup()


def create_question_kb(has_questions: bool, *, last: int = 0) -> InlineKeyboardMarkup:
    """Waiting for the next question's text; `last` = number of the question just saved (fixable)."""
    b = InlineKeyboardBuilder()
    if last:
        b.button(text=S.BTN_FIX_LAST.format(n=fa(last)), callback_data=CreateCb(action="fixlast"))
    if has_questions:
        b.button(text=S.BTN_FINISH, callback_data=CreateCb(action="finish"))
        b.button(text=S.BTN_REVIEW_QUESTIONS, callback_data=CreateCb(action="review"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(1)
    return b.as_markup()


def title_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_NO_TITLE, callback_data=CreateCb(action="notitle"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    return b.as_markup()


def asset_kb(quiz: Quiz, which: int, exists: bool) -> InlineKeyboardMarkup:
    """which: 0 = banner, 1 = prize."""
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_ASSET_SET, callback_data=EdCb(action="aset", quiz=quiz.id, o=which))
    if exists:
        b.button(text=S.BTN_ASSET_VIEW, callback_data=EdCb(action="aview", quiz=quiz.id, o=which))
        b.button(text=S.BTN_ASSET_DEL, callback_data=EdCb(action="adel", quiz=quiz.id, o=which))
    b.button(text=S.BTN_BACK_QUIZ, callback_data=EdCb(action="show", quiz=quiz.id))
    b.adjust(1, 2, 1) if exists else b.adjust(1, 1)
    return b.as_markup()


CAPACITY_PRESETS = (10, 20, 50, 100)


def _capacity_buttons(b: InlineKeyboardBuilder, make: object) -> None:
    b.button(text=S.BTN_UNLIMITED, callback_data=make(0))  # type: ignore[operator]
    for n in CAPACITY_PRESETS:
        b.button(text=S.BTN_CAPACITY_N.format(n=fa(n)), callback_data=make(n))  # type: ignore[operator]


def insights_kb(quiz: Quiz, rows: list[tuple[int, int]], page: int, has_more: bool) -> InlineKeyboardMarkup:
    """rows: (number shown, attempt id). Tapping a number opens that attempt's answers."""
    b = InlineKeyboardBuilder()
    for n, attempt_id in rows:
        b.button(text=fa(n), callback_data=EdCb(action="insa", quiz=quiz.id, q=attempt_id, o=page))
    layout = [4] * (len(rows) // 4) + ([len(rows) % 4] if len(rows) % 4 else [])
    nav = 0
    if page > 0:
        b.button(text=S.BTN_INSIGHTS_NEWER, callback_data=EdCb(action="ins", quiz=quiz.id, o=page - 1))
        nav += 1
    if has_more:
        b.button(text=S.BTN_INSIGHTS_MORE, callback_data=EdCb(action="ins", quiz=quiz.id, o=page + 1))
        nav += 1
    b.button(text=S.BTN_BACK_QUIZ, callback_data=EdCb(action="show", quiz=quiz.id))
    b.adjust(*layout, *([nav] if nav else []), 1)
    return b.as_markup()


def attempt_kb(quiz: Quiz, page: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_BACK_INSIGHTS, callback_data=EdCb(action="ins", quiz=quiz.id, o=page))
    return b.as_markup()


def capacity_kb(quiz: Quiz, *, resume: bool = False) -> InlineKeyboardMarkup:
    """Editor: change the pass limit (0 = unlimited), or pick the next round's limit when resuming
    (action rsm); a typed number works too."""
    b = InlineKeyboardBuilder()
    action = "rsm" if resume else "setcap"
    _capacity_buttons(b, lambda n: EdCb(action=action, quiz=quiz.id, o=n))
    b.button(text=S.BTN_BACK_QUIZ, callback_data=EdCb(action="show", quiz=quiz.id))
    b.adjust(1, 4, 1)
    return b.as_markup()


def create_capacity_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    _capacity_buttons(b, lambda n: CreateCb(action="cap", value=n))
    b.button(text=S.BTN_BACK_STEP, callback_data=CreateCb(action="back", value=2))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(1, 4, 2)
    return b.as_markup()


def create_message_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_NO_MESSAGE, callback_data=CreateCb(action="nomsg"))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(1)
    return b.as_markup()


def message_edit_kb(quiz: Quiz) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if quiz.message:
        b.button(text=S.BTN_MESSAGE_REMOVE, callback_data=EdCb(action="msgdel", quiz=quiz.id))
    b.button(text=S.BTN_BACK_QUIZ, callback_data=EdCb(action="show", quiz=quiz.id))
    b.adjust(1)
    return b.as_markup()


def create_visibility_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_VIS_PUBLIC, callback_data=CreateCb(action="vis", value=1))
    b.button(text=S.BTN_VIS_PRIVATE, callback_data=CreateCb(action="vis", value=0))
    b.button(text=S.BTN_BACK_STEP, callback_data=CreateCb(action="back", value=3))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(1, 1, 2)
    return b.as_markup()


def create_contact_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_CONTACT_YES, callback_data=CreateCb(action="contact", value=1))
    b.button(text=S.BTN_CONTACT_NO, callback_data=CreateCb(action="contact", value=0))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    b.adjust(1)
    return b.as_markup()


def create_prize_kb(count: int, *, required: bool) -> InlineKeyboardMarkup:
    """Prize step of creation: items are sent as messages; at least one if the quiz is anonymous."""
    b = InlineKeyboardBuilder()
    rows: list[int] = []
    if count:
        b.button(text=S.BTN_CONTINUE, callback_data=CreateCb(action="prizedone"))
        b.button(text=S.BTN_PRIZE_UNDO, callback_data=CreateCb(action="prizeundo"))
        rows.append(2)
    elif not required:
        b.button(text=S.BTN_NO_PRIZE, callback_data=CreateCb(action="prizedone"))
        rows.append(1)
    b.button(text=S.BTN_BACK_STEP, callback_data=CreateCb(action="back", value=1))
    b.button(text=S.BTN_CANCEL, callback_data=CreateCb(action="cancel"))
    rows.append(2)
    b.adjust(*rows)
    return b.as_markup()


def prizes_kb(quiz: Quiz, items: list[QuizAsset]) -> InlineKeyboardMarkup:
    """Editor: the quiz's prize items, each viewable/removable, plus «add»."""
    b = InlineKeyboardBuilder()
    rows: list[int] = []
    if len(items) < MAX_PRIZES:
        b.button(text=S.BTN_PRIZE_ADD, callback_data=EdCb(action="aset", quiz=quiz.id, o=1))
        rows.append(1)
    for i, a in enumerate(items, start=1):
        b.button(
            text=S.BTN_PRIZE_VIEW.format(i=fa(i)),
            callback_data=EdCb(action="aview", quiz=quiz.id, o=1, q=a.id),
        )
        b.button(
            text=S.BTN_PRIZE_DEL.format(i=fa(i)), callback_data=EdCb(action="adel", quiz=quiz.id, o=1, q=a.id)
        )
        rows.append(2)
    b.button(text=S.BTN_BACK_QUIZ, callback_data=EdCb(action="show", quiz=quiz.id))
    rows.append(1)
    b.adjust(*rows)
    return b.as_markup()
