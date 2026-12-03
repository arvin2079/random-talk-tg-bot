"""Runtime settings stored in the DB and editable from the admin panel."""

import time
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.db.models import Setting


@dataclass(frozen=True)
class Spec:
    key: str
    label: str
    default: int | str
    min: int = 0
    max: int = 1_000_000

    @property
    def is_int(self) -> bool:
        return isinstance(self.default, int)


SPECS: list[Spec] = [
    Spec("daily_attempts", "سهمیهٔ روزانهٔ حل کوییز", 5, 1, 200),
    Spec("referral_bonus_cap", "حداکثر سهمیهٔ اضافه از دعوت", 10, 0, 200),
    Spec("max_bookmarks", "حداکثر کوییز ذخیره‌شده هر کاربر", 20, 1, 200),
    Spec("max_attempts_per_quiz", "حداکثر تلاش هر کاربر برای هر کوییز", 2, 1, 20),
    Spec("daily_skips", "تعداد «بعدی» در روز", 30, 0, 1000),
    Spec("skip_cooldown_days", "کوییزِ ردشده تا چند روز دوباره نیاید", 7, 0, 365),
    Spec("max_questions", "حداکثر سؤال در هر کوییز", 10, 1, 30),
    Spec("max_active_quizzes", "حداکثر کوییز فعال هر کاربر", 3, 1, 50),
    Spec("bio_max_len", "حداکثر طول پیام کوییز", 500, 50, 2000),
    Spec("question_max_len", "حداکثر طول سؤال", 600, 20, 1500),
    Spec("answer_max_len", "حداکثر طول جواب", 400, 10, 1000),
    Spec("report_autohide", "تعداد گزارش برای مخفی‌سازی خودکار", 3, 1, 1000),
    Spec("ai_daily_cap", "سقف درخواست روزانه به هوش مصنوعی", 3000, 10, 1_000_000),
    Spec("ai_model", "مدل هوش مصنوعی (OpenRouter)", ""),
]
SPEC_BY_KEY = {s.key: s for s in SPECS}
# Limits the admin can change for one user only (users.limit_overrides). For daily_attempts the
# override is the whole daily quota (the referral bonus is not added on top).
USER_LIMIT_KEYS = (
    "daily_attempts",
    "max_attempts_per_quiz",
    "daily_skips",
    "max_bookmarks",
    "max_active_quizzes",
    "max_questions",
)


def user_override(user: object, key: str) -> int | None:
    overrides = getattr(user, "limit_overrides", None) or {}
    value = overrides.get(key)
    return int(value) if isinstance(value, int) and not isinstance(value, bool) else None


class SettingError(ValueError):
    pass


def parse_value(spec: Spec, raw: str) -> int | str:
    raw = raw.strip()
    if spec.is_int:
        digits = raw.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
        if not digits.isdigit():
            raise SettingError("not a number")
        value = int(digits)
        if not spec.min <= value <= spec.max:
            raise SettingError(f"must be between {spec.min} and {spec.max}")
        return value
    if not raw or len(raw) > 128 or any(c.isspace() for c in raw):
        raise SettingError("invalid text value")
    return raw


class RuntimeSettings:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], ai_model_default: str) -> None:
        self._sm = sessionmaker
        self._defaults: dict[str, int | str] = {s.key: s.default for s in SPECS}
        self._defaults["ai_model"] = ai_model_default
        self._cache: dict[str, int | str] = {}
        self._loaded_at = 0.0

    async def _refresh(self, force: bool = False) -> None:
        if not force and time.monotonic() - self._loaded_at < 60:
            return
        async with self._sm() as s:
            rows = (await s.execute(select(Setting))).scalars().all()
        values = dict(self._defaults)
        for row in rows:
            spec = SPEC_BY_KEY.get(row.key)
            if spec is None:
                continue
            if spec.is_int and isinstance(row.value, int) or not spec.is_int and isinstance(row.value, str):
                values[row.key] = row.value
        self._cache = values
        self._loaded_at = time.monotonic()

    async def get_int(self, key: str) -> int:
        await self._refresh()
        v = self._cache.get(key, self._defaults[key])
        return int(v)

    async def user_int(self, user: object, key: str) -> int:
        """The setting for this user: their admin-set override if any, else the global value."""
        own = user_override(user, key)
        return own if own is not None else await self.get_int(key)

    async def get_str(self, key: str) -> str:
        await self._refresh()
        return str(self._cache.get(key, self._defaults[key]))

    async def all(self) -> dict[str, int | str]:
        await self._refresh()
        return dict(self._cache)

    async def set(self, key: str, raw: str) -> int | str:
        spec = SPEC_BY_KEY.get(key)
        if spec is None:
            raise SettingError("unknown setting")
        value = parse_value(spec, raw)
        async with self._sm() as s, s.begin():
            row = await s.get(Setting, key)
            if row is None:
                s.add(Setting(key=key, value=value))
            else:
                row.value = value
        await self._refresh(force=True)
        return value
