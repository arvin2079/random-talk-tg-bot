"""Sanitizing and validating user-supplied text (names, quiz messages, questions, answers)."""

import re
from enum import StrEnum

# Control chars and invisible/bidi-override characters. Keeps \n and ZWNJ (U+200C, needed for Persian).
_INVISIBLE = re.compile(
    r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u200b\u200d-\u200f\u202a-\u202e\u2060-\u2069\ufeff]"
)
_MANY_NEWLINES = re.compile(r"\n{3,}")
_SPACES = re.compile(r"[ \t\u00a0]+")

_LINK = re.compile(
    r"(?:https?://|www\.|t\.me/|telegram\.(?:me|dog)/|tg://"
    r"|(?<![\w.])@[A-Za-z][A-Za-z0-9_]{3,}"
    r"|\b[A-Za-z0-9-]{2,}\.(?:com|ir|net|org|me|io|co|app|xyz|info|link|site|online|top|dev)\b)",
    re.IGNORECASE,
)


class TextError(StrEnum):
    EMPTY = "empty"
    TOO_SHORT = "too_short"
    TOO_LONG = "too_long"
    HAS_LINK = "has_link"


def clean_text(raw: str) -> str:
    t = raw.replace("\r\n", "\n").replace("\r", "\n")
    t = _INVISIBLE.sub("", t)
    lines = [_SPACES.sub(" ", line).strip() for line in t.split("\n")]
    t = "\n".join(lines)
    t = _MANY_NEWLINES.sub("\n\n", t)
    return t.strip()


def has_link(text: str) -> bool:
    return _LINK.search(text) is not None


def validate_text(
    raw: str | None, *, min_len: int = 1, max_len: int, forbid_links: bool
) -> tuple[str, TextError | None]:
    if not raw:
        return "", TextError.EMPTY
    text = clean_text(raw)
    if not text:
        return "", TextError.EMPTY
    if len(text) < min_len:
        return text, TextError.TOO_SHORT
    if len(text) > max_len:
        return text, TextError.TOO_LONG
    if forbid_links and has_link(text):
        return text, TextError.HAS_LINK
    return text, None


def telegram_name(first_name: str | None, max_len: int) -> str | None:
    """The user's Telegram first name if it is a valid display name (else None: no one-tap button)."""
    name, err = validate_name(first_name, max_len=max_len)
    return None if err else name


def validate_name(raw: str | None, *, max_len: int) -> tuple[str, TextError | None]:
    """An optional display name: one line, no links or @mentions."""
    text, err = validate_text((raw or "").replace("\n", " "), min_len=1, max_len=max_len, forbid_links=True)
    return " ".join(text.split()), err
