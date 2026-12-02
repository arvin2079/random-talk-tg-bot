"""Formatting helpers. Every piece of user-provided text is HTML-escaped here."""

from html import escape

from bot import strings_fa as S
from bot.db.models import User
from bot.services.normalize import to_persian_digits
from bot.services.text import TextError


def contact(user: User) -> str:
    if user.username:
        return f"@{escape(user.username)}"
    name = escape(user.first_name or "کاربر")
    return S.NO_USERNAME_CONTACT.format(id=int(user.id), name=name)


def contact_card(user: User) -> str:
    return S.CONTACT_CARD.format(
        sex=S.SEX_ICON.get(user.sex or "", "❔"),
        name=S.CONTACT_NAME.format(name=escape(user.display_name)) if user.display_name else "",
        contact=contact(user),
        bio=escape(user.bio or "—"),
    )


def short(text: str | None, n: int = 80) -> str:
    t = (text or "").replace("\n", " ")
    return escape(t if len(t) <= n else t[: n - 1] + "…")


def text_error(err: TextError, *, min_len: int = 1, max_len: int = 0) -> str:
    return S.TEXT_ERRORS[err.value].format(min=to_persian_digits(min_len), max=to_persian_digits(max_len))


def fa(n: int) -> str:
    return to_persian_digits(n)


def quiz_title(quiz: object) -> str:
    """The quiz's name for display (escaped), or «کوییز ۱۲» when it has none."""
    title = getattr(quiz, "title", None)
    return escape(title) if title else S.UNTITLED.format(id=fa(int(getattr(quiz, "id", 0))))


def rewards_text(share_contact: bool, prizes: int) -> str:
    """What a passer gets, e.g. «آیدی تلگرام سازنده + ۲ جایزهٔ ویژه»; "" if nothing."""
    items = [S.REWARD_CONTACT] if share_contact else []
    if prizes:
        items.append(S.REWARD_PRIZE.format(n=fa(prizes)))
    text = S.REWARD_JOIN.join(items)
    return f"{S.REWARD_ANON} — {text}" if text and not share_contact else text
