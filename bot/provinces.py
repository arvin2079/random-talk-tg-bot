"""Iran's 31 provinces (استان‌ها). Codes are stable identifiers stored in the DB; never renumber them."""

PROVINCES: dict[str, str] = {
    "azs": "آذربایجان شرقی",
    "azg": "آذربایجان غربی",
    "ard": "اردبیل",
    "isf": "اصفهان",
    "alb": "البرز",
    "ila": "ایلام",
    "bus": "بوشهر",
    "thr": "تهران",
    "chb": "چهارمحال و بختیاری",
    "khj": "خراسان جنوبی",
    "khr": "خراسان رضوی",
    "khs": "خراسان شمالی",
    "khz": "خوزستان",
    "znj": "زنجان",
    "smn": "سمنان",
    "sib": "سیستان و بلوچستان",
    "frs": "فارس",
    "qzv": "قزوین",
    "qom": "قم",
    "kdn": "کردستان",
    "krm": "کرمان",
    "ksh": "کرمانشاه",
    "kbr": "کهگیلویه و بویراحمد",
    "gls": "گلستان",
    "gil": "گیلان",
    "lor": "لرستان",
    "mzn": "مازندران",
    "mrk": "مرکزی",
    "hrm": "هرمزگان",
    "hmd": "همدان",
    "yzd": "یزد",
}
assert len(PROVINCES) == 31


def name(code: str | None) -> str | None:
    return PROVINCES.get(code or "")


def clean_selection(codes: object) -> list[str]:
    """Validate a stored/submitted list of province codes (empty list = all provinces)."""
    if not isinstance(codes, list):
        return []
    return sorted({c for c in codes if isinstance(c, str) and c in PROVINCES})
