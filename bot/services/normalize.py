"""Persian-aware text normalization used for cheap exact-match answer checking."""

import re
import unicodedata

_CHAR_MAP = str.maketrans(
    {
        "ي": "ی",
        "ى": "ی",
        "ئ": "ی",
        "ك": "ک",
        "ة": "ه",
        "ۀ": "ه",
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ؤ": "و",
    }
)
_DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_DIACRITICS = re.compile(r"[ً-ٰٟـ]")  # harakat + tatweel
_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)


def normalize_answer(text: str) -> str:
    t = unicodedata.normalize("NFKC", text)
    t = t.translate(_CHAR_MAP).translate(_DIGIT_MAP)
    t = _DIACRITICS.sub("", t)
    t = t.replace("‌", " ")  # ZWNJ (half-space) → space
    t = _NON_WORD.sub(" ", t)
    t = t.casefold()
    return " ".join(t.split())


def to_persian_digits(value: int | str) -> str:
    return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
