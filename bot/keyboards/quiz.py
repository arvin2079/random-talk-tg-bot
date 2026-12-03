from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot import strings_fa as S
from bot.keyboards.callbacks import PlayCb
from bot.services.normalize import to_persian_digits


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


def play_question_kb(
    i: int, n: int, answered: int, options: list[str] | None, current: str | None
) -> InlineKeyboardMarkup:
    """Options (creator's order) + «⬅️ قبلی» / «➡️ بعدی» (only once this question is answered) /
    «📝 مرور» (when all are answered) + «❌ انصراف»."""
    b = InlineKeyboardBuilder()
    rows: list[int] = []
    for idx, choice in enumerate(options or []):
        mark = "☑️ " if current is not None and choice == current else ""
        b.button(
            text=mark + choice_button(idx + 1, choice),
            callback_data=PlayCb(action="pick", quiz_id=i, src=str(idx)),
        )
        rows.append(1)
    nav = 0
    if i > 0:
        b.button(text=S.BTN_Q_PREV, callback_data=PlayCb(action="qnav", quiz_id=i - 1))
        nav += 1
    if i < answered and i + 1 < n:
        b.button(text=S.BTN_Q_NEXT, callback_data=PlayCb(action="qnav", quiz_id=i + 1))
        nav += 1
    if nav:
        rows.append(nav)
    if answered >= n:
        b.button(text=S.BTN_REVIEW, callback_data=PlayCb(action="review"))
        rows.append(1)
    b.button(text=S.BTN_CANCEL, callback_data=PlayCb(action="cancel"))
    rows.append(1)
    b.adjust(*rows)
    return b.as_markup()


def play_review_kb(n: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for i in range(n):
        b.button(
            text=S.BTN_REVIEW_EDIT.format(i=to_persian_digits(i + 1)),
            callback_data=PlayCb(action="qnav", quiz_id=i),
        )
    rows = [5] * (n // 5) + ([n % 5] if n % 5 else [])
    b.button(text=S.BTN_SUBMIT, callback_data=PlayCb(action="submit"))
    b.button(text=S.BTN_CANCEL, callback_data=PlayCb(action="cancel"))
    b.adjust(*rows, 1, 1)
    return b.as_markup()


def identity_kb(quiz_id: int) -> InlineKeyboardMarkup:
    """Before starting: show the taker's identity to the owner in the insights, or stay anonymous."""
    b = InlineKeyboardBuilder()
    b.button(text=S.BTN_SHOW_ME, callback_data=PlayCb(action="go", quiz_id=quiz_id, src="1"))
    b.button(text=S.BTN_HIDE_ME, callback_data=PlayCb(action="go", quiz_id=quiz_id, src="0"))
    b.adjust(2)
    return b.as_markup()
