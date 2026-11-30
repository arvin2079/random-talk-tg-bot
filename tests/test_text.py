import pytest

from bot.db.models import User
from bot.repo.settings import SPEC_BY_KEY, SettingError, parse_value
from bot.services.gamification import Difficulty, difficulty, level_for, points_for_level
from bot.services.normalize import normalize_answer
from bot.services.text import TextError, clean_text, has_link, validate_text
from bot.views import contact, contact_card


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("كتاب", "کتاب"),  # Arabic kaf
        ("علي", "علی"),  # Arabic yeh
        ("۱۲۳", "123"),  # Persian digits
        ("٤٥", "45"),  # Arabic-Indic digits
        ("می‌روم", "می روم"),  # ZWNJ
        ("  Tehran!! ", "tehran"),
        ("آب", "اب"),
        ("سلامـــ", "سلام"),  # tatweel
    ],
)
def test_normalize_equivalences(a: str, b: str) -> None:
    assert normalize_answer(a) == normalize_answer(b)


def test_normalize_keeps_different_words_different() -> None:
    assert normalize_answer("تهران") != normalize_answer("شیراز")


def test_clean_text_strips_invisible_and_bidi() -> None:
    raw = "سلام‮​ دنیا\x00\r\n\n\n\nخط"
    assert clean_text(raw) == "سلام دنیا\n\nخط"


def test_clean_text_keeps_zwnj() -> None:
    assert "‌" in clean_text("می‌روم")


@pytest.mark.parametrize(
    "text",
    [
        "join https://x.com",
        "t.me/channel",
        "@someuser here",
        "visit site.ir",
        "www.example.org",
        "tg://resolve",
    ],
)
def test_links_detected(text: str) -> None:
    assert has_link(text)


@pytest.mark.parametrize("text", ["من عاشق کتابم", "email me? no", "سن: 25", "a@b"])
def test_no_false_link(text: str) -> None:
    assert not has_link(text)


def test_validate_text_errors() -> None:
    assert validate_text("", max_len=10, forbid_links=False)[1] == TextError.EMPTY
    assert validate_text("   ​ ", max_len=10, forbid_links=False)[1] == TextError.EMPTY
    assert validate_text("ab", min_len=3, max_len=10, forbid_links=False)[1] == TextError.TOO_SHORT
    assert validate_text("a" * 11, max_len=10, forbid_links=False)[1] == TextError.TOO_LONG
    assert validate_text("t.me/x yo", max_len=50, forbid_links=True)[1] == TextError.HAS_LINK
    assert validate_text("t.me/x yo", max_len=50, forbid_links=False)[1] is None


def test_html_is_escaped_in_cards() -> None:
    u = User(id=42, username=None, first_name="<b>x</b>", sex="male", bio="<script>&", points=0)
    card = contact_card(u)
    assert "<script>" not in card and "&lt;script&gt;&amp;" in card
    assert "&lt;b&gt;x&lt;/b&gt;" in contact(u)
    assert 'tg://user?id=42"' in contact(u)


def test_levels() -> None:
    assert level_for(0) == 1
    assert level_for(24) == 1
    assert level_for(25) == 2
    assert level_for(100) == 3
    assert points_for_level(level_for(300)) <= 300 < points_for_level(level_for(300) + 1)


def test_difficulty() -> None:
    assert difficulty(2, 0) == Difficulty.NEW
    assert difficulty(10, 7) == Difficulty.EASY
    assert difficulty(10, 4) == Difficulty.MEDIUM
    assert difficulty(10, 1) == Difficulty.HARD
    assert difficulty(20, 1) == Difficulty.LEGENDARY


def test_setting_parse() -> None:
    spec = SPEC_BY_KEY["daily_attempts"]
    assert parse_value(spec, "۱۰") == 10
    with pytest.raises(SettingError):
        parse_value(spec, "0")
    with pytest.raises(SettingError):
        parse_value(spec, "abc")
    model = SPEC_BY_KEY["ai_model"]
    assert parse_value(model, " openai/gpt ") == "openai/gpt"
    with pytest.raises(SettingError):
        parse_value(model, "two words")
