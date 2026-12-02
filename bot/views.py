"""Formatting helpers. Every piece of user-provided text is HTML-escaped here."""

from collections.abc import Sequence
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


def prize_kind(media: str, text: str | None = None) -> str:
    """Label of one prize item, e.g. «🎙 ویس»; text items are told apart: «🔗 لینک» or «📝 متن»."""
    if media == "text":
        return S.PRIZE_KIND_LINK if text and ("http" in text or "t.me/" in text) else S.PRIZE_KIND_TEXT
    return S.ASSET_STATE.get(media, media)


def prize_kinds(prizes: Sequence[object]) -> list[str]:
    """Labels of a quiz's prize items in order, repeats counted: [«📄 فایل ×۲», «🎙 ویس»]."""
    counts: dict[str, int] = {}
    for p in prizes:
        label = prize_kind(str(getattr(p, "media", "")), getattr(p, "text", None))
        counts[label] = counts.get(label, 0) + 1
    return [f"{k} ×{fa(n)}" if n > 1 else k for k, n in counts.items()]


def rewards_text(share_contact: bool, kinds: Sequence[str]) -> str:
    """What a passer gets, e.g. «آیدی تلگرام سازنده + جایزه از سازنده: 🎙 ویس، 🔗 لینک»; "" if nothing."""
    items = [S.REWARD_CONTACT] if share_contact else []
    if kinds:
        items.append(S.REWARD_PRIZE.format(kinds=S.REWARD_KIND_SEP.join(kinds)))
    text = S.REWARD_JOIN.join(items)
    return f"{S.REWARD_ANON} — {text}" if text and not share_contact else text
