"""Recognize share / invite links that users paste as text (instead of tapping them)."""

import re

# Matches ".../<bot>?start=q_<code>" or "...?start=ref_<id>" anywhere in the text, or a bare "q_<code>".
_PAYLOAD = re.compile(r"(?:start=|^\s*)(q_[A-Za-z0-9_-]{4,16}|ref_\d{1,20})(?![A-Za-z0-9_-])")


def find_payload(text: str | None) -> str | None:
    if not text or len(text) > 1000:
        return None
    m = _PAYLOAD.search(text)
    return m.group(1) if m else None


def has_payload(text: str | None) -> bool:
    return find_payload(text) is not None
