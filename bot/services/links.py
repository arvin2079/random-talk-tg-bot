"""Recognize share / invite links that users paste as text (instead of tapping them)."""

import re

# Matches ".../<bot>?start=q_<code>" (or qi_ = sent with inline mode) or "...?start=ref_<id>" anywhere
# in the text, or a bare "q_<code>".
_PAYLOAD = re.compile(r"(?:start=|^\s*)(qi?_[A-Za-z0-9_-]{4,16}|ref_\d{1,20})(?![A-Za-z0-9_-])")
_CAMPAIGN = re.compile(r"^src_([A-Za-z0-9_-]{1,32})$")


def find_payload(text: str | None) -> str | None:
    """The quiz/invite payload in a pasted text; `qi_<code>` is returned as `q_<code>`."""
    if not text or len(text) > 1000:
        return None
    m = _PAYLOAD.search(text)
    if not m:
        return None
    payload = m.group(1)
    return "q_" + payload[3:] if payload.startswith("qi_") else payload


def source_for(payload: str) -> str:
    """Acquisition source of a new user from their first /start payload.

    Campaign links are `t.me/<bot>?start=src_<name>` (name: letters, digits, _ and -, ≤32 chars).
    """
    if not payload:
        return "direct"
    if payload.startswith("qi_") or payload == "inline":
        return "inline"
    if payload.startswith("q_"):
        return "quiz_link"
    if payload.startswith("ref_"):
        return "invite"
    m = _CAMPAIGN.match(payload)
    return f"src:{m.group(1).lower()}" if m else "other"


def has_payload(text: str | None) -> bool:
    return find_payload(text) is not None
